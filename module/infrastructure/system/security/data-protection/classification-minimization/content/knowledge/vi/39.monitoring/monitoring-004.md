# Excess collection: Giám sát và phát hiện thu thập dữ liệu vượt nhu cầu

> **Chương:** Monitoring  
> **Chủ đề:** Excess collection  
> **Phạm vi mô-đun:** SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION — Thiết kế chính sách phân loại và tối thiểu hóa dữ liệu từ kiểm kê, gắn nhãn nhạy cảm đến xác định mục đích sử dụng và phạm vi chia sẻ. Người học áp dụng masking, hạn chế thu thập, retention, xóa dữ liệu và bảo vệ log, bản sao, dữ liệu kiểm thử trong toàn bộ vòng đời.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích **excess collection** và phân biệt với over-sharing, over-retention, over-processing, data breach và lượng request tăng hợp lệ.
2. Xác định **điểm thu thập** ở form, SDK, API, ingestion, event, ETL, logging, AI/OCR, SaaS và hệ thống kiểm thử; đối chiếu từng điểm với mục đích và data contract đã được duyệt.
3. Thiết kế baseline **purpose × actor/recipient × field category × record scope × precision × frequency × duration**, không chỉ dùng ngưỡng kích thước payload.
4. Nhận diện dữ liệu thừa ở **request body, query string, URL, header, cookies, trace baggage, attachment, free text, DB row, Kafka key/header, log và backup**.
5. Tạo quan sát **privacy-preserving**: field-presence flags, schema fingerprints, categorical counters, size bands, violation codes và refs; hạn chế lưu raw payload/PII trong chính hệ thống giám sát.
6. Thiết kế cảnh báo, xử lý false positives/false negatives, confidence/coverage, suppression, baseline version và escalation theo mức rủi ro.
7. Phối hợp **prevention (schema allowlist/validation/least privilege)** với **detection (metrics, DLP, audits, reconciliation)** để giảm phụ thuộc scanner đơn lẻ.
8. Thực hành **JSON Schema, SQL inventory/probes, Java/Spring Boot boundary guard, YAML policy-as-code, dashboard spec và bộ kiểm thử** dùng dữ liệu hoàn toàn hư cấu.
9. Xử lý khi phát hiện excess collection bằng **containment, đánh giá đã thu thập/lưu/chia sẻ bao nhiêu, per-target disposal, correction, retention/hold, replay/restore**.
10. Đánh giá các đường có độ trễ/khó nhìn như **mobile offline SDK queue, analytics SaaS, message retry/DLQ, OCR text layer, APM logs và AI prompt/embedding**.
11. Xây dựng kế hoạch rollout đo lường có owner/evidence, không coi số cảnh báo thấp hoặc sự kiện ingest thành công là bảo đảm dữ liệu đã tối thiểu.
12. Liên kết monitoring với vòng đời **classification → purpose → minimization → authorization → retention → deletion → verification** của toàn mô-đun.

## 1. Excess collection là gì?

**Excess collection** xảy ra khi một hệ thống **thu nhận, quan sát, ghi lại hoặc sao chép dữ liệu vượt mức cần thiết và đã được cho phép** cho một mục đích cụ thể. Sự vượt mức có thể là **trường dữ liệu**, **số đối tượng**, **độ chính xác**, **tần suất đo**, **khoảng thời gian lịch sử**, **loại dữ liệu**, **kênh thu nhận** hoặc **người nhận/đích lưu trữ**.

Ví dụ, trang tra cứu trạng thái đơn hàng chỉ cần mã đơn, trạng thái và thời điểm cập nhật. Nếu SDK analytics tự ghi **số điện thoại, địa chỉ đầy đủ, nội dung ô ghi chú và session token** mỗi khi người dùng mở trang, đây là dấu hiệu thu thập vượt mục đích, dù chức năng tra cứu vẫn hoạt động bình thường.

~~~text
Purpose được phê duyệt: Tra cứu trạng thái giao vận
Cần: authenticated actor + opaque order reference + current status
Không cần: full address, recipient phone, delivery notes, image evidence

Quan sát runtime:
  GET /orders/status -> status response tối thiểu
  analytics.track("screen_view", { formState: entireOrderForm })
  APM.capture(request.body)
  browser SDK saves location coordinates at high frequency

Kết luận:
  API response có thể đúng
  nhưng analytics/APM/mobile SDK đã tạo extra collection paths
~~~

### 1.1. Excess collection không cần có ý đồ xấu

Nguồn gốc thường là **SDK mặc định ghi nhiều, DTO dùng chung, lỗi serializer, debug logging, tính năng thử nghiệm, overfetch, database export, sự thay đổi schema không qua review**. Không nên đánh đồng mọi trường hợp với tấn công hoặc cố ý đánh cắp dữ liệu; cần kiểm tra chứng cứ, phạm vi và nguyên nhân.

### 1.2. Không phải mọi dữ liệu lớn đều thừa

Một service khôi phục cơ sở dữ liệu có thể cần nhiều dữ liệu hơn API status, hoặc OCR phải tạm xử lý tài liệu gốc theo nhiệm vụ được duyệt. Quyết định phải dựa vào **purpose và task thực**, không chỉ byte count hay số trường. Một event 100 byte chứa token xác thực có thể nguy hiểm hơn 1 MB dữ liệu thống kê tổng hợp.

### 1.3. Giám sát không tự chặn thu thập

Một dashboard phát hiện request quá rộng là **detection**; nếu API vẫn tiếp nhận payload và APM ghi raw value, dữ liệu thừa đã đi vào hệ thống. Cần thêm **producer-side allowlist, input rejection/projection, network/identity control và retention** để phòng ngừa và khắc phục.

## 2. Phân biệt excess collection với những vấn đề gần nghĩa

| Hiện tượng | Câu hỏi cốt lõi | Ví dụ |
| --- | --- | --- |
| **Excess collection** | Có thu nhận quá trường/dòng/tần suất/phạm vi cần thiết không? | Checkout form lấy ngày sinh dù không dùng |
| Over-sharing | Có gửi cho người nhận không cần dữ liệu không? | Status webhook chứa địa chỉ |
| Over-retention | Có giữ dữ liệu lâu hơn purpose/retention policy không? | Raw request logs tồn tại ngoài thời hạn |
| Over-processing | Có dùng dữ liệu cho purpose không được duyệt không? | Contact data dùng để train model |
| Over-permission | Principal có quyền truy cập rộng hơn nhu cầu không? | BI service SELECT toàn Customer table |
| Inference/reidentification | Derived result có lộ thuộc tính người không? | Exact zone/time bands kết hợp để nhận diện |
| Exfiltration | Dữ liệu bị chuyển ra ngoài trái phép không? | Credential bị lợi dụng để export |
| Data quality issue | Dữ liệu đúng/sai, duplicate hoặc stale? | Sai tenantRef làm liên kết nhầm |
| Data breach/incident | Có mất tính bảo mật/toàn vẹn/sẵn sàng theo ngữ cảnh? | Quyền sai cho phép truy cập dữ liệu nhạy cảm |
| Legitimate capacity increase | Tải tăng nhưng vẫn đúng phạm vi đã duyệt? | 10 lần số đơn trong dịp khuyến mãi |

Một sự kiện có thể thuộc **nhiều nhóm**. Ví dụ collector ghi full browser form vào log vừa là excess collection, vừa tạo over-retention nếu giữ lâu, và có thể là over-sharing nếu xuất log tới nhà cung cấp APM. Nhưng cần ghi **nguyên nhân, các target thực sự đã nhận và mức độ kiểm chứng** riêng.

### 2.1. Quan sát dữ liệu ở bước nào?

- **Collection boundary:** Khi data được đọc từ thiết bị/người dùng/đối tác/bảng nguồn.
- **Ingestion boundary:** Khi API/broker/ETL chấp nhận payload.
- **Processing boundary:** Khi service parse, enrich, ghi tạm hoặc index.
- **Storage boundary:** Khi DB/object/log/topic giữ dữ liệu.
- **Egress boundary:** Khi chia sẻ sang consumer/vendor khác.

Thu hẹp ở egress không làm mất việc dữ liệu đã bị thu thập và lưu raw ở ingestion. Theo dõi theo **điểm phát sinh và đường đi**.

## 3. Bối cảnh của data classification và minimization

Trong mô-đun SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION, giám sát excess collection là lớp phát hiện khi **chính sách thu thập/tối thiểu hóa** không còn khớp với hành vi runtime.

~~~mermaid
flowchart TD
    A[Inventory data assets and fields] --> B[Classify sensitivity and purpose]
    B --> C[Define approved collection contract]
    C --> D[Enforce limits at collection boundary]
    D --> E[Observe privacy-safe telemetry]
    E --> F{Contract violation or drift?}
    F -->|No| G[Continue with periodic review]
    F -->|Yes| H[Triage cause and scope]
    H --> I[Contain and minimize future collection]
    I --> J[Reconcile existing copies and permissions]
    J --> K[Verify remediation and update baseline]
    K --> B
~~~

### 3.1. Vai trò của monitoring

Monitoring phải trả lời:

1. **Đang thu thập gì** ở từng điểm nguồn, SDK, API, producer và log?
2. **Được phép thu gì** theo mục đích và phân loại?
3. **Ai đang thu** (workload, third-party SDK, service, feature)?
4. **Dữ liệu đi đâu** (DB, queue, cache, vendor, backup)?
5. **Hành vi có thay đổi** so với deployment/policy version trước không?
6. **Sai phạm đã phát sinh bao nhiêu lần** và ảnh hưởng tới các tài sản nào?
7. **Đã chặn ở đâu**, dữ liệu raw đã chạm nơi nào, có lưu/copy tiếp không?
8. **Bằng chứng** nào chứng minh đã khắc phục cho từng target?

### 3.2. Phân loại là input, không là toàn bộ policy

Một field có nhãn Internal vẫn có thể thừa cho purpose status lookup. Một field label Restricted càng cần review, nhưng người có clearance cao **không tự được thu vô hạn dữ liệu Restricted**. Policy dựa **field need, actor, tenant, purpose, retention và recipient**.

### 3.3. Mặc định xử lý field không rõ

Một field **customAttributes, metadata, freeText, debugContext hoặc optionalPayload** thiếu category không tự có nhãn Public. Chọn **restrict, quarantine hoặc require review** cho đường có nguy cơ; cần xác minh business impact khi block.

## 4. Threat model và nguyên nhân thu thập quá mức

| Nguồn/actor | Rủi ro | Dấu hiệu quan sát | Kiểm soát |
| --- | --- | --- | --- |
| Frontend form | Field không cần được thu | New form field/request key | Form schema và product purpose review |
| Analytics SDK | Autocapture form DOM/PII | Unknown event properties, high cardinality | Autocapture opt-out/allowlist |
| Mobile SDK | GPS/device IDs tần suất cao | Sampling frequency/precision drift | Purpose-bound sensors/permissions |
| Backend endpoint | Deserialize full entity | Unexpected JSON fields | Strict input DTO/schema |
| ORM/SQL | SELECT * hoặc JOIN quá rộng | Read-column/row volume changes | Explicit projection/DB privileges |
| CDC/ETL | Full before/after row | Raw fields in downstream topic | Field projection/restricted pipeline |
| Logging/APM | Request/response body capture | Forbidden field marker in telemetry | Sanitization and SDK config |
| Error handler | Dump raw data khi exception | Sensitive text in stack/error event | Metadata-only errors |
| Document OCR | Extract toàn PDF khi chỉ cần flag | Unexpected text/embedded assets | Scoped page/field extraction |
| AI/RAG | Full prompt/user profile | Prompt/trace feature drift | Minimal context and provider controls |
| SaaS CRM | Auto-sync all contacts | New fields/rows in export | Connector scopes/field mapping |
| Test/QA | Copy production snapshot | Raw source refs in nonprod | Synthetic fixtures/source guards |
| Broker retry/DLQ | Copy full payload nhiều lần | DLQ bytes/fields unexpected | Minimal event/retry schema |
| Backup/restore | Old snapshot được phục hồi | Stale field/permission replay | Current ledger reconciliation |
| Malicious actor | Cố lấy nhiều dữ liệu qua broad query | Bulk reads, high-impact scope | Authorization, quota, audit |
| Developer change | Schema/feature flag mới | Baseline mismatch | CI schema/purpose gate |

### 4.1. Phân biệt mối đe dọa với chứng cứ

Một biểu đồ thấy **payload size tăng** chỉ là tín hiệu; chưa đủ khẳng định PII bị thu thập. Cần đối chiếu schema/field fingerprints, source version, consumer scope và kiểm chứng trong môi trường có quyền. Ngược lại, **không tăng byte** không chứng minh không có PII mới (một token nhỏ có thể thay field cũ).

### 4.2. Nguồn thu thập có thể không do ứng dụng trực tiếp viết

Browser extension, SDK, gateway, service mesh, middleware, third-party analytics, CDN, APM hoặc connector có thể tạo bản sao mà **main application code không thấy**. Inventory phải bao phủ những processors thực sự nhận bytes, không chỉ controllers.

## 5. Bắt đầu từ data inventory và approved collection contract

Mỗi collection point nên có **owner, purpose, allowed fields, row scope, frequency, precision, retention và destination**. Không thể phát hiện “excess” nếu không có **baseline được phê duyệt**.

| Thuộc tính | Vai trò |
| --- | --- |
| collectionPointRef | Form/endpoint/SDK/topic/ETL job cụ thể |
| sourceAssetRef | Nguồn dữ liệu và data owner |
| recipient/processorRef | Workload/đích xử lý |
| purposeRef | Mục đích đã phê duyệt |
| allowedFieldSetRef | Danh sách fields và nested paths |
| fieldCategoryRefs | Identity/contact/location/financial/free text... |
| allowedRecordScope | Tenants, case, assignment, time window |
| precisionPolicy | Exact, coarsened, band, enum, boolean |
| collectionFrequency | On-change, per visit, interval, bounded batch |
| volumeBudgetRef | Row/byte/request quota phù hợp nghiệp vụ |
| retentionPolicyRef | Vòng đời ở source/target |
| onwardTransferRef | Bên nhận tiếp/subprocessors |
| lifecycleDecisionRef | Current deletion/correction/hold rules |
| policyVersion | Version của phép so |
| evidenceRef | Bằng chứng actual enforcement/verification |

### 5.1. Nêu rõ mục đích và câu hỏi thử nghiệm

Một consumer cần **status thay đổi** không nhất thiết cần toàn bộ **CustomerEntity**. Nếu mục đích là **phát hiện đơn trễ**, có thể cần khu vực, ETA band và status; không tự cần tên/số điện thoại. Mỗi field phải gắn với **business output hoặc điều kiện kiểm thử**.

### 5.2. Baseline khác hiện trạng lịch sử

Hệ thống đã thu nhiều data trong 3 năm **không có nghĩa đó là chuẩn được phép**. Baseline phải là **approved contract**; số liệu lịch sử chỉ giúp detect drift và định lượng backlog. Không cập nhật baseline tự động để hợp thức hóa collection thừa.

### 5.3. Bảo vệ chính inventory

Field names, source paths, partner/account identifiers và decision refs có thể tiết lộ cấu trúc nhạy cảm. Inventory cần RBAC/retention, không ghi raw sample customer data vào catalog nếu không cần.

## 6. Xây dựng field-purpose matrix để giám sát

Ví dụ use case **tra cứu trạng thái giao hàng**:

| Field | Cần cho status API? | Cần cho audit? | Cần cho BI? | Quy tắc quan sát |
| --- | --- | --- | --- | --- |
| orderRef | Opaque ref theo actor | ResourceRef nếu đã duyệt | Thường không nếu aggregate | Không dùng raw ref làm metrics label |
| status | Có | Event type/outcome | Có | Enum allowlist |
| statusUpdatedAt | Có thể | Event time | Time bucket | Hạn độ chính xác |
| tenantRef | Nội bộ cho authorization | Scope metadata | Aggregate theo policy | Không tin client-supplied tenant |
| recipientName | Không | Không | Không | Reject/omit tại status collector |
| recipientPhone | Không | Không | Không | High-risk unexpected field |
| recipientEmail | Không | Không | Không | Không auto-capture form |
| deliveryAddress | Không | Không | Không | Không thu trong status SDK |
| deliveryNote | Không | Không | Không | Free-text/unclassified review |
| GPS exact | Không | Không | Coarse region nếu có purpose | Detect frequency/precision drift |
| paymentToken | Không | Không | Không | Critical forbidden credential |
| proofDocumentBytes | Không | Không | Không | Block blob/attachment |
| proofAvailable | Có thể cần | Có thể | Có thể | Chỉ khi task thật sự cần |
| HTTP Authorization | Cần cho authentication path, không phải analytics payload | Không copy token | Không | Reject emission vào telemetry |
| traceId | Technical correlation | Có thể | Có thể metadata tổng hợp | Không dùng làm auth/source identity |

### 6.1. Một field có thể hợp lệ ở một điểm và thừa ở điểm khác

RecipientPhone có thể cần cho **courier đang giao hàng được phân công**, nhưng không cần trong status analytics SDK hoặc search index. Đừng dùng một **global allowedFields** cho mọi mục đích.

### 6.2. Row scope có vai trò ngang field scope

Một API chỉ lưu ba fields nhưng tải **toàn bộ đơn mọi tenant** để lọc tại client vẫn là over-collection tại client. Đo **record count, tenant boundary, server-side filter effective state và bulk exports**, không chỉ số columns.

### 6.3. Điều kiện bắt buộc theo lifecycle

Một trường được thu đúng lúc giao hàng có thể không còn hợp lệ **sau khi assignment kết thúc**. Contract nên thể hiện **timebound purpose và deletion/correction state**, không chỉ schema tĩnh.

## 7. Baseline nhiều chiều: Không dùng một con số tổng

Một baseline hữu ích có thể đặt:

~~~text
contractRef: ORDER-STATUS-OBSERVABILITY-V2
point: mobile.status.analytics
purpose: status_navigation_analytics
fields: eventType, screenRef, coarseLatencyBand
forbidden: phone, address, notes, GPS, accessToken, rawOrderRef
recordScope: per authenticated app session, no cross-tenant data
frequency: one event per relevant screen action
retention: approved telemetry policy (not assumed numeric here)
destination: approved analytics project
reviewTrigger: SDK upgrade, new field, new provider, purpose change
~~~

### 7.1. Các chiều drift độc lập

| Loại drift | Ví dụ | Tín hiệu |
| --- | --- | --- |
| Field drift | Thêm recipientPhone | Schema/path diff |
| Type drift | locationZone thành exact GPS | Classification/precision change |
| Row drift | Query status đọc 10.000 records | Query count/tenant probes |
| Frequency drift | SDK location 1 Hz thay vì on-demand | Events per device/session bucket |
| Purpose drift | Status data dùng quảng cáo | Consumer/data-use registry |
| Recipient drift | SDK thêm cloud subprocessor | Destination/app ID/egress changes |
| Time drift | Collector gửi lịch sử 24 tháng | Oldest record age window |
| Retention drift | Logs không expire | Store TTL/age inventory |
| Cardinality drift | Metric label thành unique customer ID | Distinct key count, label allowlist |
| Content drift | Free-text field bắt đầu có PII | Risk-scoped DLP/sample review |
| Transport drift | Authorization header vào traces | Header allowlist scan |
| Copy drift | Mới có S3 export/BI index | Lineage/runtime sink discovery |
| Permission drift | BI principal đọc base table | IAM/DB grant probes |

### 7.2. Baseline phải có version và approval

Khi rollout có feature mới, so **policyVersion, SDK/app release, schemaId, consumer/endpoint**. Một thay đổi hợp lệ có thể tăng vài fields; yêu cầu **data owner/purpose approval** trước khi đổi baseline, không tự “learn” lại từ data production và bỏ qua cảnh báo.

### 7.3. Tránh giám sát sai bằng cách đo tất cả raw

Để biết một collector có thu phone hay không, không nên copy **raw phone** sang metrics. Có thể đo **field path presence, exact schema fingerprint, label category violation**, và chỉ inspect raw trong restricted incident workflow khi cần. Một privacy scanner tự tạo data lake từ request bodies có thể làm tăng excess collection.

## 8. Collection boundary và các đường khó nhận biết

~~~mermaid
flowchart LR
    A[Browser / mobile form] --> B[API gateway]
    A --> C[Analytics SDK]
    B --> D[Backend service]
    D --> E[(Primary DB)]
    D --> F[Events/outbox]
    D --> G[APM logs/traces]
    E --> H[CDC/ETL]
    F --> I[Consumers and DLQ]
    H --> J[Warehouse and AI]
    C --> K[Analytics SaaS]
    D --> L[Files / OCR / storage]
    M[Purpose-field contract] --> A
    M --> B
    M --> D
    N[Privacy-safe monitoring probes] --> B
    N --> D
    N --> F
    N --> H
    N --> G
    N --> K
~~~

### 8.1. Phân biệt thu từ user và tự suy diễn

Dữ liệu có thể đến từ **form field**, **SDK tự đo vị trí**, **server tự gắn IP**, **model suy inferred preference**, **OCR trích từ ảnh**, **data enrichment từ vendor**. Data inventory phải ghi **source/derivation**, không chỉ fields cuối cùng.

### 8.2. Tracking script có thể chạy ngoài kỳ vọng

Một tag manager script hoặc analytics plugin có thể thay đổi thu thập mà backend deployment không đổi. Giám sát nên theo **runtime SDK/plugin version, event schema và destination**, với governance để hạn script/vendor mới.

### 8.3. Agentic tools và AI traces là collection points

AI agent có thể gọi search/database tool, pull full document, gửi nhiều chunks vào prompt và ghi output trong trace. Mục đích “tóm tắt trạng thái” không cần toàn hồ sơ. Theo dõi **tool access scope, fields retrieved, prompt/context size categories, provider và retention**, không in prompt raw vào dashboard.

## 9. Thu thập qua UI, frontend và mobile SDK

Một frontend có thể thu nhiều data trước khi bấm Submit nếu SDK tự chụp DOM, đọc form state hoặc lưu session replay.

### 9.1. Nguồn rủi ro

- Autocapture toàn bộ input/textarea, cả fields ẩn.
- Session replay ghi password hoặc free-text nếu masking lỗi.
- Trình thu thập click events kèm **full query string** chứa orderRef.
- GPS/device permission bật liên tục thay vì on-demand.
- Crash reporter đính kèm request body, clipboard hoặc screenshot.
- SDK add-on thu advertising ID không liên quan purpose.
- Browser local storage giữ raw form values quá lâu.
- Tag manager thêm third-party pixel ngoài inventory.
- Offline queue giữ events trước khi policy version đổi.
- Debug mode bật qua remote configuration trong production.

### 9.2. Baseline instrumentation theo sự kiện

~~~json
{
  "event": "status_page_view",
  "properties": {
    "screenRef": "STATUS_PAGE",
    "latencyBand": "FAST",
    "sdkSchemaVersion": 2
  }
}
~~~

**Không** đưa recipientName, email, phone, deliveryAddress, raw orderRef hoặc access token vào event nếu mục đích chỉ đo điều hướng/trễ. Trong runtime, metadata kỹ thuật như device/session refs cũng có thể linkable; đánh giá scope và TTL.

### 9.3. Kiểm tra bằng synthetic canary

Trong test sandbox, điền **marker hư cấu** vào form fields và xác minh analytics requests/session replay không chứa marker, kể cả URL, headers, HTML snapshot, buffered offline events và crash reports. Không điền dữ liệu người dùng thật để kiểm tra.

### 9.4. Mobile privacy và quyền hệ điều hành

Có quyền hệ điều hành **location** không đồng nghĩa mọi collection/location frequency đều cần thiết. Thiết kế purpose-specific triggers, precision và app-state behavior; giám sát **collection counts/precision category** chứ không gửi raw coordinates vào telemetry kiểm tra.

## 10. API ingestion: Phát hiện request body/field vượt hợp đồng

API là một điểm thu thập rõ ràng nhưng thường bị bỏ qua khi controller deserializes **OrderEntity** hoặc nhận Map không giới hạn.

### 10.1. Một contract chỉ cần status

~~~json
{
  "orderRef": "SYN-ORDER-041",
  "status": "DELIVERED"
}
~~~

Một request có thể bị xem là excess:

~~~json
{
  "orderRef": "SYN-ORDER-041",
  "status": "DELIVERED",
  "recipientPhone": "SYNTHETIC-NOT-CALLABLE",
  "deliveryAddress": "FICTIONAL-LOCATION",
  "fullCustomerProfile": {"debug": "UNNECESSARY"},
  "authorizationTokenCopy": "DO-NOT-SEND"
}
~~~

Các values đều giả. Nếu endpoint chỉ có quyền cập nhật status, additional properties phải được **reject/quarantine hoặc bỏ qua theo contract đã xác định**; không tự log raw toàn request. Cần xem tác động tương thích/legacy clients trước khi chọn reject nhưng **không bao giờ tự persist/forward unknown fields**.

### 10.2. Những nơi API có thể thu thêm

- URL path/query chứa PII: /status?email=...
- Request headers gồm Cookie, Authorization, X-Customer-Id hoặc baggage.
- Multipart upload đính kèm PDF/image ngoài task.
- Form-encoded body có field thừa.
- GraphQL selection/query cho phép deep overfetch.
- HTTP access logs ở load balancer/API gateway.
- Error/sentry capture ghi request body.
- API auto-generated schemas giữ object graph rộng.
- Data binding vào entity hỗ trợ mass assignment.
- Request caches/retries giữ bản raw lâu hơn cần.

### 10.3. Phân biệt over-posting với injection và mass assignment

Một client gửi field thừa có thể chỉ là bug, nhưng nếu server bind vào entity, nó còn có nguy cơ **mass assignment**. Dùng **typed input DTO, explicit validation, assignment allowlist và auth**, không cho request tự set tenantRef/role/classification.

### 10.4. Monitoring ở API ingress không cần raw storage

Có thể ghi **endpointRef, schemaVersion, fieldSetFingerprint, unexpectedFieldCount, categoryViolationCode, payloadSizeBand, decision**, và trong protected audit giữ requestRef. Không lấy **phone value** làm metric label hoặc đưa entire body vào DLQ để phân tích.

## 11. Backend và database: Overfetch cũng là excess collection

Không phải chỉ dữ liệu do user gửi mới tính là collection. Một service chỉ cần status nhưng query full CustomerEntity từ database rồi ghi vào cache/heap/trace là **thu thập nội bộ quá rộng**, có thể kéo theo chia sẻ hoặc lưu trữ thừa.

### 11.1. Điển hình

~~~sql
-- Không nên cho use case chỉ cần status:
SELECT *
FROM delivery_orders
WHERE order_ref = :order_ref;

-- Tốt hơn: chọn đúng fields và scope có thẩm quyền.
SELECT order_ref, status, updated_at
FROM delivery_orders
WHERE tenant_ref = :trusted_tenant_ref
  AND order_ref = :order_ref;
~~~

**trusted_tenant_ref** chỉ là placeholder minh họa, cần resolve từ authenticated actor và resource ownership, không nhận bừa từ client. SQL là ví dụ, chưa là authorization implementation hoàn chỉnh.

### 11.2. ORM có thể tải nhiều hơn DTO

Hibernate/JPA entity mapping có thể SELECT toàn cột, JOIN FETCH vào Customer/Payment, lazy load khi serialize hoặc query count sai scope. Response DTO không có phone **không chứng minh service chưa đọc phone**. Theo dõi **query shape, column access, row counts, entity graphs và cache contents** với quyền phù hợp.

### 11.3. Monitoring mức database

- Role nào có SELECT trên base tables hoặc views?
- Truy vấn nào đọc bảng nhạy cảm không có use case tương ứng?
- Có SELECT * hoặc projection quá rộng không?
- Hệ thống có bulk export/cursor đọc hàng triệu rows không?
- BI jobs thay đổi partition/time scope?
- Read replica/warehouse role có quyền rộng bất ngờ?
- Có bảng debug/temp/mirror chứa copied PII?
- Snapshot/restore jobs có phát sinh raw copies ngoài scope?

Không giả định database audit luôn có **per-column query result visibility**; tùy DBMS, logs/extension, query plans và statement fingerprints. Không bật full query/bind logging cho production chỉ để “đo PII”.

### 11.4. Phân biệt service có quyền với service có nhu cầu

Một admin/DBA có thể có đặc quyền theo nhiệm vụ; điều đó không chứng minh analytics service cần SELECT raw phone. Theo dõi **role-purpose alignment và privileged access** tách khỏi việc test một view chỉ trả cột cần.

## 12. Event, queue, CDC và stream ingestion

Trong pipeline message, một thay đổi nhỏ ở producer có thể phát toàn bộ **before/after database row** qua CDC, hoặc producer dùng JSON serializer để đưa nested CustomerEntity vào event. Đây là excess collection ở **broker và mọi subscriber**, dù API ban đầu chỉ yêu cầu status.

### 12.1. Khác biệt giữa business event và CDC record

| Nguồn | Payload | Rủi ro giám sát |
| --- | --- | --- |
| Domain event | Fact bên trong bounded context | Không nhất thiết được phép chia sẻ ngoài domain |
| Integration status event | Fields phục vụ consumer cụ thể | Contract drift/nested fields |
| CDC before/after | Row images/transaction metadata tùy connector | PII raw, các trường không liên quan |
| Event-carried state | State đủ cập nhật read model | Cần kiểm soát projection/retention |
| Retry/DLQ | Message failed + metadata | Nhân bản raw body/error text |
| Compact topic | Last value per key theo cơ chế broker | Không đồng nghĩa xóa vật lý ngay |
| Outbox | Bản ghi pending event trong DB | Full entity JSON tồn tại thêm |
| Snapshot/backfill | Bulk initial sync | Có thể đọc lịch sử rộng hơn purpose |

### 12.2. Field change monitoring

Quan sát theo từng **eventType, schemaId, producerRef và topicRef**:

- Allowed/unknown/forbidden fields và nested paths.
- Schema/producer version mới.
- Message key/header field classification.
- Payload-size distribution và attachment/objectRef.
- Trường **before, after, source metadata** mới xuất hiện.
- Topic retention/compaction và downstream subscribers.
- Events per aggregate/tenant class và historical backfill scope.
- Retry/DLQ copy amplification.
- Unexpected raw CDC topic subscriptions bởi BI/AI consumers.

### 12.3. Không đưa raw message vào monitoring topic mới

Một event vi phạm có thể được đánh dấu **contractViolationCode, fieldPathRef, schemaFingerprint, eventRef**. Nếu cần xem nội dung thật để điều tra, chỉ người có quyền mở trong restricted environment. Không giải quyết excess collection bằng cách **tạo một data lake giám sát chứa toàn bộ request/event raw**.

### 12.4. Replay phải chịu policy hiện hành

Nếu bản V1 chứa phone đã bị cấm ở V2, một replay cũ có thể phát phone trở lại. Quan sát **replay job, source schema version, current classification/deletion decisions và target fields**; chặn hoặc re-project dữ liệu stale theo purpose trước khi phát lại.

## 13. Logs, APM và security telemetry: Giám sát chính hệ thống giám sát

Logging là một trong các nguồn **collection ngoài ý muốn** phổ biến nhất: developer in request body để debug, APM bắt exception với locals, hoặc trace SDK propagate toàn bộ baggage.

### 13.1. Danh sách kiểm tra

| Dạng telemetry | Không nên thu mặc định | Thay thế |
| --- | --- | --- |
| HTTP access logs | Raw query strings có email/token | Route template, response code, size band |
| Application logs | Full CustomerEntity, DTO, SQL binds | EventRef, operation, category, outcome |
| Exception monitoring | Full request/response, secrets, raw local variables | Error code, sanitized stack metadata |
| Trace attributes | phone, address, exact orderRef, raw headers | Non-identifying service/span attributes |
| Baggage/tracestate | Client profile, JWT, tenant authority | Opaque technical correlation |
| Metrics | email/customerId/orderRef labels | Service, field category, policy version |
| DLP alerts | Raw matched substrings | Field category/path, rule ID, evidenceRef |
| Security audit | Full record/attachment | ActorRef, objectRef, decision, event/outcome |
| Session replay | Form values/cookies | Masked UI state or disabled capture |

### 13.2. Tự đánh giá APM/log pipeline

- Có logging middleware bật request/response capture không?
- SDK version mới có thay default instrumentation không?
- Route/query strings được sanitize trước export chưa?
- SQL instrumentation có log bind values không?
- Error reporting có gửi stack locals hoặc attached objects không?
- Browser session replay có redaction phù hợp và không có fields mới bỏ sót?
- Trace sampling có làm mất audit events cần thiết không?
- Telemetry SaaS và subprocessors có access, region, retention nào?
- Có copy logs sang data lake/CI artifacts/debug support không?
- Logging schema/collector có enforce field allowlist không?

### 13.3. Tránh vòng lặp rò rỉ

Một detector thấy PII trong log rồi mở một alert chứa **nguyên phone** có thể tạo rò rỉ thứ hai. Alert nên ghi **dataCategory, policyViolation, serviceRef, traceRef, evidenceRef**, không giá trị raw. Nếu cần raw evidence phục vụ forensic, dùng vault/access riêng, chính sách retention và audit.

### 13.4. Metrics cardinality là dấu hiệu, không là định danh

Đột nhiên metrics tăng hàng triệu label values có thể do customerId bị đưa vào tags. Detector có thể cảnh báo **distinct cardinality vượt budget**, nhưng không cần giữ toàn bộ label values để báo. Có thể dùng **đếm xấp xỉ trong bộ nhớ giới hạn** nếu phù hợp, với cẩn trọng về privacy và không dùng raw IDs làm exported labels.

## 14. Documents, OCR, media và dữ liệu ẩn

Một hệ thống chỉ cần xác nhận chứng từ có tồn tại nhưng service OCR lại đọc toàn bộ PDF, lưu text và gửi tới AI vendor là ví dụ excess collection về **scope và loại dữ liệu**.

### 14.1. Tầng nội dung cần xét

- Visible text trong PDF/Word/Spreadsheet.
- Hidden text layer, annotations, comments, track changes.
- Metadata như EXIF/GPS, tác giả, thiết bị, thời điểm.
- Embedded files, forms, QR/barcodes, thumbnails.
- OCR extracted text, language model chunks và vectors.
- File versions, backups và cached previews.
- Captions/transcripts, voice biometrics hoặc face images nếu phát sinh.
- Object keys, pre-signed URLs và storage tags có thể linkable.

### 14.2. Một bộ kiểm tra nhỏ

~~~text
Purpose: Xác minh bằng chứng giao hàng đã được đính kèm
Approved output: evidenceAvailable boolean

Observed:
  OCR all pages into raw text
  upload OCR content into search index
  include signer name and full address in metrics

Decision:
  Excess collection likely
  Need verify whether OCR/search were separately approved
  Contain new ingestion, inventory stored derivatives
~~~

### 14.3. Không coi một documentRef là không nhạy cảm

Nếu documentRef trỏ tới signed URL tải full PDF hoặc endpoint thiếu authorization, việc thu reference có thể mở quyền truy cập lớn. Giám sát **fetch operations, object ACL và token distribution**, không chỉ kích thước event.

### 14.4. Content scanner cũng là recipient

Một OCR/DLP scanner có thể cần đọc bytes để đánh giá dữ liệu; bản thân nó là một processor với purpose, ACL, region, retention và derived copies. Tránh copy raw media sang scanner bên ngoài khi có thể dùng **trusted local/bounded extraction**. Nếu phải dùng external service, áp review riêng.

## 15. AI/ML, RAG và agent tool collection

Các hệ thống AI dễ đọc quá nhiều dữ liệu vì mô hình/chains nhận context rộng, tool trả full documents hoặc orchestrator lưu complete prompts/completions.

### 15.1. Các điểm thu thập

| Điểm | Excess collection điển hình | Kiểm soát |
| --- | --- | --- |
| RAG retriever | Lấy 100 full documents thay vì vài chunks liên quan | Purpose-scoped retrieval/top-k/authorization |
| Tool connector | Search trả raw CRM CustomerEntity | Server-side field projection |
| Prompt builder | Đính kèm full user profile và history | Minimal context template |
| Vector index | Index free text nhạy cảm không cần | Field/document selection |
| AI observability | Log full prompts/completions/files | Metadata-only/sanitized traces |
| Evaluation pipeline | Dùng production tickets làm test data | Synthetic/approved data workflows |
| Batch fine-tuning | Thu raw contact data vượt purpose | Source classification and training approval |
| Multimodal vision | OCR/face/location không cần | Bounded authorized extraction |
| Agent delegated action | Đọc/copy qua nhiều tools ngoài scope | Tool-level permissions/allowlist |
| Provider caching | Logs/retention ngoài kiểm soát | Provider contract/config and copy inventory |

### 15.2. Token count không phản ánh privacy

Prompt dài có thể do technical docs không nhạy cảm; prompt ngắn có thể chứa một access token. Monitor **tool source, category, field set, authorized retrieval scope và providerRef**, không chỉ token cost. Nếu cần đo prompt length, dùng **size band** thay raw text.

### 15.3. Cần quan sát dataflow thực

Một assistant “chỉ tóm tắt trạng thái đơn” không nên có tool trả **full patient/customer records** hoặc nhiều tenants. Áp **minimum tool scope, current actor/tenant authorization và content selection trước khi model nhận context**. Model instruction “đừng nhắc phone” không thay việc phone đã được gửi vào prompt.

### 15.4. Embeddings không tự ẩn danh

Vector/embedding có thể giữ thông tin hoặc cho phép inference/linkage; cần data classification và lifecycle riêng. Xóa nguồn không tự xóa search/vector stores, caching prompts hoặc provider copies.

## 16. Third-party SaaS, analytics connectors và shadow ingestion

Một connector CRM/analytics có thể có mặc định “sync all contacts”; ở cấp ứng dụng, UI có thể chỉ hiển thị một vài trường, nhưng vendor đã nhận toàn bộ dataset.

### 16.1. Các dấu hiệu thực tế

- OAuth scope tăng từ read status thành read contacts/all files.
- Connector schema mapping tự thêm column mới.
- Scheduled CSV export đổi SELECT explicit sang SELECT *.
- SaaS admin bật session replay hoặc AI assistant trên toàn workspace.
- Marketing pixel nhận email trong URL/query.
- Vendor endpoint/region/subprocessor mới xuất hiện.
- Shared account/guest có quyền download toàn dataset.
- BI dashboard cache extract chứa raw fields.
- ETL job chuyển toàn bộ source history thay vì incremental bounded scope.
- Export logs hoặc support attachment được chia sẻ ngoài hợp đồng.

### 16.2. Monitor destination graph

Không chỉ biết **vendor brand name**; cần xác minh **application/account/project, endpoint host, OAuth scope, data categories, region, tenant, subprocessor và retention policy**. Một vendor có thể cung cấp nhiều dịch vụ với quyền khác nhau.

### 16.3. ACK không phải privacy verification

HTTP 200/202, broker ACK hoặc success status của SaaS chỉ chứng minh một mức giao nhận/xử lý, không chứng minh **không có extra fields, không có onward sharing hay copies đã được xóa**. Giữ state khác nhau: **SENT, DELIVERED, APPLIED, ACCESS_REVOKED, DISPOSITION_VERIFIED**.

### 16.4. Không tự động quét mọi vendor bằng raw payload

Nếu monitor giao thức bằng packet capture raw ở production, có thể tạo bản sao PII mới với quyền rộng. Ưu tiên **policy-projected test traffic, ingress/egress schema counters và vendor contract review**, chỉ inspect raw trong investigation có giới hạn.

## 17. Development/testing, seed và production-derived snapshots

Excess collection có thể xuất hiện khi developer/QA copy production snapshot vào local/staging để chạy một test nhỏ.

### 17.1. Các tín hiệu

- New database dump/snapshot file tại CI artifacts.
- Nonprod DB đột nhiên có số rows giống production.
- Kết nối từ test runner tới production DB.
- File seed chứa raw phone/email/address hoặc customer notes.
- Browser screenshot/log từ production session được đưa vào ticket.
- Test PDF chứa hidden text/EXIF thật.
- Real external provider bị gọi vì seed contact có định dạng hợp lệ.
- Synthetic generator học từ raw source không được phê duyệt.
- Backup/volume giữ fixture cũ sau job.

### 17.2. Không phát hiện bằng cách import thêm production

Nếu muốn kiểm tra test environment có chứa data thật, không nên chuyển **toàn bộ test DB** sang một scanner cloud thiếu review. Sử dụng **provenance/source logs, expected synthetic namespace, bounded field-level checks và restricted local scanning**, sau đó reconcile copies.

### 17.3. Test data monitoring phải phân biệt dữ liệu hư cấu và thật

Một synthetic marker có dạng email giả có thể kích hoạt regex scanner. Đó là signal có false positive. Phân biệt **known synthetic test namespace, source lineage, destination và approval**, nhưng không tắt hoàn toàn detection chỉ vì môi trường tên staging.

### 17.4. Đừng bỏ qua live side effects

Một test không thu nhiều rows nhưng gửi notification cho số thật vẫn có nguy cơ. Monitoring nên phát hiện **external network egress, provider credentials, non-sandbox domain và unapproved recipient**, bên cạnh field/row counts.

## 18. Kiến trúc monitoring: Enforcement trước, evidence sau

Một thiết kế hiệu quả kết hợp **collection-point enforcement**, telemetry ít dữ liệu, anomaly/categorical detection và remediation.

~~~mermaid
flowchart TD
    A[Approved purpose/field contracts] --> B[Policy registry/version]
    B --> C[SDK and API allowlist]
    B --> D[Backend/DB projection]
    B --> E[Event and export contracts]
    C --> F[Privacy-safe observation events]
    D --> F
    E --> F
    F --> G[Metrics + rule-based drift detector]
    G --> H{Unexpected collection?}
    H -->|No| I[Trend/coverage dashboard]
    H -->|Yes| J[Alert metadata, risk and evidence refs]
    J --> K[Triage owner/security/data team]
    K --> L[Contain and correct producer]
    L --> M[Inventory and dispose existing copies]
    M --> N[Verify boundary and downstream state]
    N --> B
~~~

### 18.1. Các loại detector

1. **Static design-time:** schema diff, field classification, SDK config, code analysis, IAM diff.
2. **Runtime contract:** reject unknown properties, new PII category, unexpected destination.
3. **Statistical drift:** payload length band, request frequency, bulk row count, unique labels.
4. **Content DLP:** detect patterns trong free text/media với coverage giới hạn.
5. **Lineage/access drift:** mới có table export, topic subscribers, vendor/API scopes.
6. **Lifecycle drift:** raw data còn ở cache/backup sau purpose expiry.
7. **Synthetic canary:** marker giả đi qua paths không được phép.
8. **Manual/periodic review:** purpose/vendor field matrix và acceptance tests.

### 18.2. Nơi quan sát dữ liệu phải là trust boundary đáng tin

Collector cần **per-workload IAM, minimal metadata, bounded retention, encryption, audit và purpose riêng**, không có quyền read-all production mặc định. Khi phát hiện excess, guardrail có thể **block ingress hoặc egress**, nhưng nên phân biệt policy deterministic với heuristic để tránh ngừng chức năng hợp lệ vô cớ.

### 18.3. Giám sát không phải một nguồn lưu dữ liệu thay thế

Không thiết kế telemetry như:

~~~text
full_request_body
full_customer_entity
full_AI_prompt
full_PDF_OCR_text
full_event_payload
full_authorization_header
~~~

cho mọi request rồi “lọc sau”. Thay bằng **schema field set, category flags, purposeRef, sourceRef, policyId, outcome và per-target evidenceRef**.

## 19. Design-time detection: CI schema diff, code review và release gates

Nhiều lỗi thu thập quá mức có thể bị phát hiện **trước deployment**.

### 19.1. Các thay đổi phải tạo review

| Change | Điều phải hỏi |
| --- | --- |
| Add new API request field | Field phục vụ task nào? |
| Change DTO to entity | Có tự mở nested fields không? |
| Enable session replay SDK | Có thu form contents/cookies không? |
| Add GPS to mobile events | Có cần precision/frequency này? |
| Add message property | Consumer nào thực sự cần? |
| Add new ORM fetch relation | Có overfetch contacts/payments không? |
| Add CDC source table | Before/after có PII không? |
| Enable request body logging | Ai đọc logs, retention bao lâu? |
| Add AI tool connector | Tool có scope nào? |
| Upgrade analytics SDK | Defaults, destinations và telemetry thay đổi? |
| Add vendor region/subprocessor | Purpose/contract/location có còn đúng? |
| Change retention in broker | Có giữ raw lâu hơn không? |
| Publish a new dataset/export | Có row/field scope được duyệt? |

### 19.2. CI không chỉ chạy schema compatibility

Một schema V2 thêm optional recipientPhone có thể backward compatible với V1 nhưng **không hợp lý cho status analytics**. CI nên đối chiếu **declared field paths → fieldCategory → approvedPurpose → recipient → runtime DTO/schema**, yêu cầu owner review khi mở rộng.

### 19.3. Code scan có giới hạn

Static scan tìm **SELECT *, serialize(entity), logger.info(request), sessionReplayEnabled, analytics.captureAll** giúp bắt một số anti-pattern, nhưng có false positives và không bảo đảm runtime. Kết hợp **integration test kiểm tra emitted bytes** với đúng SDK/serializer/version.

### 19.4. Không đổi baseline chỉ để CI xanh

Nếu change hợp lệ, cập nhật contract/purpose và approval trước rồi deploy. Nếu field mới không có purpose, nên **omit/reject hoặc quarantine** thay vì lặng lẽ sửa allowedFieldSet.

## 20. Runtime contract enforcement ở ingress và SDK

Một strict schema giúp phân biệt allowed field với unknown field nhưng vẫn cần **authorization, purpose và lifecycle**.

### 20.1. JSON Schema minh họa

~~~json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "StatusAnalyticsEventV2",
  "type": "object",
  "additionalProperties": false,
  "required": ["eventType", "screenRef", "latencyBand"],
  "properties": {
    "eventType": {"const": "status_page_view"},
    "screenRef": {"const": "STATUS_PAGE"},
    "latencyBand": {"enum": ["FAST", "NORMAL", "SLOW"]},
    "schemaVersion": {"const": 2}
  }
}
~~~

Đây là schema hư cấu cho analytics event không chứa raw customer data. JSON Schema kiểm tra **shape**, không tự xác minh purpose/actor/tenant. **format** hoặc custom keywords có semantics phụ thuộc validator khi sử dụng schema rộng hơn.

### 20.2. Unknown field và hành vi tương thích

Khi API nhận field ngoài contract, có thể **reject request**, **accept but project only allowed fields** hoặc **quarantine** theo use case và safety. Không tự ghi unknown fields vào raw request logs trong bất kỳ phương án nào. Dữ liệu đã nằm trong incoming HTTP payload nhưng cần ngăn **persistence/forwarding**; nguồn client/SDK vẫn cần sửa.

### 20.3. Phát hiện tại SDK trước khi network

Một client-side event builder nên chỉ tạo fields được duyệt thay vì tự crawl DOM rồi phụ thuộc server drop. Cần test **offline queue, background flush, session replay config, third-party pixel egress** để chứng minh không có data thừa đi ra khỏi thiết bị.

### 20.4. API authentication và collection limits

User đã đăng nhập vẫn không được gửi/đọc vô hạn data. Giới hạn **resource scope, accepted fields, request size, bulk windows, body part types và side-effect functions** theo app policy; không coi mere schema validity là permission.

## 21. Privacy-preserving telemetry: Đo trường mà không ghi giá trị

Một event quan sát có thể chỉ cần:

~~~json
{
  "monitorEventRef": "MON-SYN-041",
  "collectionPointRef": "STATUS-API-V2",
  "purposeRef": "delivery_status_lookup",
  "policyVersion": "COLLECT-MIN-V5",
  "schemaFingerprintRef": "SCHEMA-FP-SYN-V2",
  "unexpectedFieldCount": 2,
  "unexpectedCategoryRefs": [
    "personal.contact",
    "personal.location"
  ],
  "payloadSizeBand": "MEDIUM",
  "rowCountBand": "ONE",
  "decision": "REJECTED",
  "evidenceRef": "EV-MON-SYN-041"
}
~~~

Giá trị là hư cấu. **SchemaFingerprintRef** không nên được tạo bằng cách hash raw payload chứa giá trị người dùng rồi sử dụng toàn cục; thường chỉ cần canonicalized **field names/types/version** có governance, vì hashes giá trị thấp entropy vẫn có thể là identifiers.

### 21.1. Thiết kế dimension cho metrics

| Dimension có thể phù hợp | Ví dụ | Hạn chế |
| --- | --- | --- |
| serviceRef | order-api | Không chứa customer ID |
| routeTemplateRef | GET_/orders/status | Không raw URL path/query |
| schemaVersion | 2 | Không tùy ý đưa full content |
| fieldCategory | personal.contact | Không raw phone |
| policyId | collection-min-v5 | Quyền truy cập config theo vai trò |
| decision | ALLOW/REJECT/REVIEW | Metadata-only |
| recipientClass | internal/vendor | Không hiển thị secret endpoint |
| latency/size band | small/medium/large | Không per-user label |
| environmentRef | ci/staging/prod | Không production credential |
| collectorVersion | sdk-2 | Giúp thấy drift |
| observedCount | 500 events | Không gắn mỗi record ID |

### 21.2. Cardinality và reidentification

Ngay cả **traceRef, eventRef hoặc tenantRef** có thể trở thành identifier khi dùng làm label. Hạn số dimensions, dùng **bounded categories, aggregation/windowing và role-restricted drill-down**, không xuất raw identifiers ra mọi dashboards.

### 21.3. Sampling có thể bỏ sót vi phạm hiếm

Sampled traces có thể không thấy một request chứa token. Với **deterministic field policy**, nên kiểm tra mọi event tại boundary theo khả năng và phân tích metrics aggregate; content scans có thể sampled/bounded theo risk. Ghi rõ **sampling rate, coverage và blind spots**, không báo ZERO nếu chưa đo.

### 21.4. Metadata vẫn là dữ liệu

CollectionPointRef, purposeRef, policyVersion và incident count có thể tiết lộ workflow nhạy cảm. Quan sát phải có **purpose, access, retention, audit và deletion/hold policy** như một dataset thông thường.

## 22. DLP, heuristic và synthetic canary: Lớp bổ sung

DLP có thể dò **PII patterns, sensitive free text, file contents hoặc leaked secrets**, nhưng không thể thay **business purpose/field allowlist**.

### 22.1. Khi nào dùng DLP?

- Free-text field không thể bỏ nhưng có rủi ro người dùng nhập thêm thông tin nhạy cảm.
- PDF/OCR/image nơi schema field names không phản ánh actual content.
- Third-party SDK không có schema đầy đủ và cần test egress.
- Legacy logs/archives có thể còn field cũ.
- Cần kiểm tra **new data category** không xuất hiện trong parser đơn giản.
- Data export định dạng CSV/XLSX/PDF với hidden metadata.

### 22.2. Rủi ro của DLP

| Giới hạn | Hệ quả |
| --- | --- |
| False positive | Có thể block business event hợp lệ |
| False negative | Không thấy encoding, ngôn ngữ hoặc format lạ |
| Context dependence | Chuỗi số giống phone nhưng là order code |
| OCR limitations | Ảnh mờ, hidden layers, unsupported file type |
| Encrypted/binary payload | Scanner không xem được plaintext |
| Matching excerpt | Alert log có thể tạo PII copy |
| External scanner | Thêm một recipient/processing boundary |
| Content sampling | Có blind spot với events ít gặp |
| Model drift | Nền tảng ML classifier thay output semantics |

### 22.3. Synthetic canary có mục đích rõ

Trong sandbox, dùng marker không có ý nghĩa cá nhân, ví dụ **SYN-DO-NOT-EXPORT-MARKER**, đặt vào trường giả định không được thu. Quan sát marker **không xuất hiện** ở SDK payload, HTTP body, broker, APM, vendor test sink và DLQ. Không sử dụng real credentials/contacts làm canary.

### 22.4. Không quá tin vào zero alerts

Không có DLP alert có thể do **scanner chưa có coverage, traffic chưa đi qua đúng collector, sampling, format không hỗ trợ hoặc label chưa được cập nhật**. Dashboard phải công khai **coverage and unknowns** bên cạnh alert count.

## 23. Chỉ số giám sát excess collection

Một hệ đo tốt cần biết **policy có hiệu lực ở đâu**, **đã phát hiện thu thập vượt phạm vi chưa** và **đã xử lý copies đến đâu**. Không nên chỉ đếm requests hoặc bytes.

| Metric / tín hiệu | Mục tiêu | Giới hạn |
| --- | --- | --- |
| Unexpected fields per contract | Theo dõi field drift | Field hợp lệ vẫn có thể chứa nội dung không phù hợp |
| Forbidden category emission | Bắt phone/token/document ở sai point | Cần classification đúng |
| Unclassified field count | Biết blind spot do schema/metadata mới | Không đồng nghĩa field đó nguy hiểm chắc chắn |
| Contract validation reject rate | Xem clients/SDK gửi thừa | Có thể tăng vì client version lệch |
| Field-path count and fingerprint | Detect DTO/nested changes | Không cần giữ raw values |
| Payload size P50/P95/P99 | Detect blob/projection expansion | Kích thước không cho biết sensitivity |
| Row count by approved scope | Detect bulk/tenant overfetch | Legitimate workload cũng có thể lớn |
| Distinct metric label cardinality | Phát hiện identifier làm label | Chỉ là dấu hiệu, không phân loại trực tiếp |
| Location precision/frequency | Detect over-tracking | Phải hiểu business task |
| Added SDK collectors/destinations | Shadow ingestion | Inventory cần được cập nhật |
| Direct table reads by reader roles | Detect overfetch/bypass | Audit coverage theo DBMS |
| CDC before/after sensitive fields | Phát hiện raw stream không cần | Some replication tasks hợp lệ |
| Log request-body capture hits | Phát hiện raw telemetry | Scanner có false negatives |
| Raw OCR text ingestion counts | Detect unnecessary extraction | Không tự kết luận OCR không được duyệt |
| AI tool data category requests | Quan sát context overfetch | Có thể không thấy actual model usage |
| DLQ/backfill oversized events | Copy amplification | Replay volume không nói sensitivity |
| Historical record age in new export | Detect time-window drift | Purpose/retention phải rõ |
| Data retained beyond purpose | Theo dõi lifecycle | Hệ thống backup cần policy riêng |
| Unverified downstream copies | Closure coverage | Inventory có thể thiếu |
| Rule action latency | Phát hiện containment trễ | SLA theo rủi ro |
| False positives/negatives | Chất lượng detection | Ground truth bị giới hạn |
| Owner review latency | Chậm xử lý contract drift | Không tự đánh giá severity |
| Synthetic negative test pass rate | Regression của collection guard | Test không bao phủ mọi path |

### 23.1. Không lấy trung bình che tail behavior

Nếu 99% requests chứa ba fields và 1% chứa full customer profile, **average size** có thể gần bình thường. Theo dõi **P95/P99, maximum size band, forbidden category emission và event counts theo code path/version**, nhưng không tạo per-user dimension.

### 23.2. Denominator phải rõ

**Violation rate = số observation vượt contract / số observation đã kiểm tra**. Nếu chỉ scan 10% traffic, không gọi đó là tỷ lệ toàn hệ thống mà không nêu sampling/coverage. Có thể đo count **pre-enforcement vs post-enforcement** để phân biệt client gửi thừa và dữ liệu đã được persist.

### 23.3. Cần có metrics kiểm tra chính monitoring

- Collector có đang hoạt động và nhận events?
- Contract registry version có đúng?
- SDK/logging config đã áp đúng build không?
- Có pipeline nào không gửi telemetry?
- Có target nào không có field classification?
- Có blind spot vì encrypted data hoặc file type không hỗ trợ?
- Alert routing/owner có reachable và được acknowledge?
- Diagnostic event có vô tình chứa PII không?

**Monitoring coverage** thấp có thể khiến zero alerts thành tín hiệu sai.

## 24. Cảnh báo theo mức độ nghiêm trọng và confidence

Không dùng cùng một threshold cho tất cả collection points. Một **access token** xuất hiện ở log một lần có thể cần containment gấp hơn payload lớn nhưng hoàn toàn synthetic.

### 24.1. Bảng ưu tiên minh họa

| Signal | Severity ví dụ | Hành động đầu tiên |
| --- | --- | --- |
| Credential/private key trong telemetry hoặc vendor egress | Critical/High theo evidence | Chặn phát tiếp, xử lý key và scope |
| PII contact mới vào public analytics event | High | Block/quarantine contract path, điều tra downstream |
| Wrong-tenant raw records được ingest | High | Contain tenant boundary, per-target reconciliation |
| Free-text/document không được duyệt ở AI provider | High theo category/recipient | Stop provider call, review copies và obligations |
| Field unknown thuộc metadata nội bộ | Review | Xác minh type/purpose trước release |
| Payload size tăng 30% không đổi schema | Warning/Investigate | Kiểm tra release và distribution |
| Load tăng vì business peak nhưng fields vẫn đúng | Informational | Capacity observation, không tự coi violation |
| One synthetic canary xuất hiện ở wrong destination | High regression finding | Xác minh route và sửa collector |
| Retention job trễ trong backup có hold | Review theo policy | Check hold/retention, không tự xóa |
| Vendor adds a new subprocessor | Governance review | Đối chiếu hợp đồng và actual data path |

**Severity là ví dụ**, phải cấu hình theo classification, scope, data subject impact, recipient, khả năng đã delivered và chính sách tổ chức. Không dùng bảng này thay incident classification hoặc nghĩa vụ pháp lý.

### 24.2. Tách rule deterministic và anomaly

- **Deterministic violation:** Field bị explicit deny, token trong header analytics, sai tenant, unapproved recipient, default-deny schema. Có thể reject trước persistence/egress.
- **Statistical anomaly:** Count/bytes tăng hoặc tần suất tracking bất thường. Cần triage context; không tự block tất cả operations nếu không có policy rõ.
- **Content heuristic:** DLP nghi có PII trong free text. Có uncertainty, false positives/negatives; có thể quarantine hoặc review theo rủi ro.
- **Coverage failure:** Scanner/collector tắt hoặc policy registry unreachable. Cần fail behavior được định nghĩa, tránh tự coi ALLOW.

### 24.3. Cảnh báo có ích phải hành động được

Một alert nên có **pointRef, purposeRef, policyVersion, ruleCode, observed category, count band, first/last observed, producerRelease, action taken, owner, evidenceRef**, không raw phone/email/prompt. Cần link tới runbook và state machine rõ.

### 24.4. Không mở rộng data collection để tăng confidence

Nếu alert chưa chắc chắn, có thể chạy **sandbox reproduction, schema probes, restricted inspection dưới quyền**, không bật raw request capture toàn production trong nhiều tuần. Root cause investigation vẫn phải tuân mục đích và retention.

## 25. False positives, false negatives và drift có chủ đích

Monitoring quá nhạy có thể làm đội vận hành bỏ qua cảnh báo hoặc tắt toàn bộ detection. Monitoring quá lỏng bỏ sót thay đổi nguy hiểm.

### 25.1. Những nguyên nhân false positive

- Một chuỗi orderRef có dạng số giống phone.
- Synthetic test fixture có marker “PII_PATTERN”.
- Feature mới thêm **approved enum** nhưng contract registry chưa rollout cùng lúc.
- Batch backfill được owner approve làm row count tăng tạm.
- Truy cập break-glass có thời hạn cho xử lý sự cố.
- Database migration chạy projection rộng trong isolated/restricted environment.
- Download file cho case có quyền, khác status analytics path.

### 25.2. Những nguyên nhân false negative

- PDF ảnh không scan/OCR được, hidden text layer.
- Phone được encoded/base64 hoặc trong free text.
- Scanner chỉ nhìn JSON body, không nhìn URL/header.
- Analyzer không biết nested customFields.
- Telemetry sampling bỏ sót sự kiện hiếm.
- Source collection point không có instrumentation.
- Thay đổi category nhưng không đổi field name.
- Dữ liệu copy ở vendor không có visibility.
- Dashboard labels chứa hashed identifiers không bị regex phát hiện.

### 25.3. Suppression phải có hạn

Khi tạm bỏ qua alert hợp lệ, ghi **ruleRef, purpose, owner, scope, reason, expiry, approval và evidence**; không tạo global suppressions vì một synthetic test. Hết thời hạn phải re-evaluate. Không biến “noise” thành nguyên nhân mặc định tắt detection.

### 25.4. Baseline phải chịu review, không chỉ auto-learn

Nếu học từ traffic có sẵn, một collector vốn thu thừa phone sẽ được xem là “normal”. Phân biệt **statistical baseline để thấy drift** với **approved policy baseline để biết đúng/sai**; không tự nâng allowed fields dựa vào observed prevalence.

## 26. Phân quyền, tenant và actor context trong quan sát

Một request có đúng fields vẫn có thể là excess collection nếu lấy **data của tenant khác, user không có case hoặc quá nhiều records**.

### 26.1. Trust boundary

~~~text
Authenticated actor/workload
  -> server-side entitlement and purpose decision
  -> tenant/resource mapping from trusted source
  -> allowed field/row/time projection
  -> collection and storage boundary
  -> privacy-safe observation metadata
~~~

Không dùng **client-provided tenantId** hoặc tracing baggage làm authority. Một user web authenticated nhưng dùng service DB account chung không tự khiến database biết end-user identity; cần app policy hoặc trusted DB context được thiết kế đúng.

### 26.2. Cách kiểm tra wrong-tenant bằng synthetic data

~~~text
Tenant SYN-A: local orderRef = 041
Tenant SYN-B: local orderRef = 041

Actor SYN-A requests status:
  Expected: only row belonging to SYN-A

Negative:
  Actor SYN-A sends tenant=SYN-B
  Expected: DENY before data is returned/ingested elsewhere

Monitoring:
  aggregate auth result by rule/route/tenant class
  not raw customer or order reference labels
~~~

### 26.3. Kiểm tra session/caches

Một shared cache keyed only by orderRef có thể trả row sai tenant; một connection pool có thể leak session variable, một batch worker có thể dùng credentials rộng. Monitor **effective result scope, cache partitioning, pooled session reset and permission drift**, không chỉ schema validation.

### 26.4. Identity của third-party SDK

Nếu cùng SDK chạy dưới nhiều purposes, metrics phải phân biệt **which service/project/destination** thực sự nhận dữ liệu, nhưng không dùng API key/secret nguyên văn làm label. Dùng approved **integrationRef hoặc hashed static project reference** theo governance.

## 27. Spring Boot: Chặn extra JSON fields trước khi persist

Một ví dụ Java/Spring Boot giúp thực hiện input contract. Mục tiêu là **không lưu và không forward fields ngoài allowlist**; không sử dụng full request-body logging làm biện pháp kiểm tra.

### 27.1. DTO chỉ chứa fields cần

~~~java
public record StatusUpdateRequest(
        String orderRef,
        String status
) {}
~~~

Với Jackson, **một DTO ít fields không bảo đảm unknown properties bị reject** nếu configuration bỏ qua unknown. Kiểm tra cấu hình, serializer version và integration path. Trong API external, có thể chọn strict reject hoặc controlled projection tùy tương thích, nhưng không copy extras vào logs/cache.

### 27.2. Guard kiểm tra chính xác field set

Ví dụ Java 17 với Jackson 2.x dùng tại một **trusted boundary**:

~~~java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.io.IOException;
import java.util.HashSet;
import java.util.Set;

public final class StatusPayloadGuard {
    private static final Set<String> ALLOWED =
        Set.of("orderRef", "status");

    private static final Set<String> STATUSES =
        Set.of("CREATED", "ASSIGNED", "DELIVERED", "CANCELLED");

    private final ObjectMapper mapper;

    public StatusPayloadGuard(ObjectMapper mapper) {
        this.mapper = mapper;
    }

    public StatusUpdateRequest parse(byte[] raw)
            throws IOException {
        if (raw == null || raw.length > 4096) {
            throw new IllegalArgumentException(
                "Unexpected payload size");
        }

        JsonNode root = mapper.readTree(raw);
        if (root == null || !root.isObject()) {
            throw new IllegalArgumentException(
                "Invalid payload shape");
        }

        Set<String> actual = new HashSet<>();
        root.fieldNames().forEachRemaining(actual::add);

        if (!actual.equals(ALLOWED)) {
            // No raw values or field names in a broad log.
            throw new IllegalArgumentException(
                "Collection contract violation");
        }

        JsonNode orderRef = root.get("orderRef");
        JsonNode status = root.get("status");
        if (!orderRef.isTextual() || !status.isTextual()
                || orderRef.asText().isBlank()
                || !STATUSES.contains(status.asText())) {
            throw new IllegalArgumentException(
                "Invalid status request");
        }

        return new StatusUpdateRequest(
            orderRef.asText(), status.asText());
    }
}
~~~

Đây là **code minh họa**; không tự tạo REST Controller, giới hạn multipart, network, auth, idempotency, schema registry hoặc tenant policy. Trong production cần kiểm tra **body-size limit từ proxy/container trước khi cấp phát memory**, JSON nesting/depth và content type, request metadata, plus authorization/resource ownership.

### 27.3. Controller không nên lấy exception raw làm log

~~~java
// Pseudocode flow, not a complete controller:
// authenticate caller
// require purpose and resource/tenant permission
// StatusUpdateRequest dto = guard.parse(bodyBytes);
// apply validated status update
// emit {routeRef, policyVersion, resultCode} to safe telemetry
// never logger.info("body=" + new String(bodyBytes))
~~~

### 27.4. Giới hạn của guard

- Phát hiện extra fields theo **tên**, không phát hiện PII ẩn trong trường status hoặc orderRef.
- Nếu dữ liệu đã đi qua reverse proxy/APM capture raw body thì server reject chưa xóa copy đó.
- Không tự giới hạn row scope hoặc kiểm tra auth.
- Không kiểm tra free-text/multipart/PDF/URL/headers.
- Nếu endpoint hợp pháp cho optional fields, phải thiết kế contract riêng.
- Nếu service dùng streaming parser, cách kiểm tra nên tương thích với payload large/streaming.
- Không coi lỗi hợp đồng là proof mọi consumer/vendor chưa nhận bytes.

### 27.5. Quan sát violation an toàn

Một handler có thể ghi **contractRef, action=REJECT, unexpectedFieldCount, routeTemplate, policyVersion** sau khi kiểm tra actual field paths. Không log raw body hoặc field values; nếu tên field nhạy cảm, có thể dùng category/ref thay tên thô.

## 28. Java/JUnit: Negative regression test với dữ liệu giả

Test nhỏ sau minh họa guard **không nhận unexpected phone** mà không cần dùng số thật.

~~~java
import static org.junit.jupiter.api.Assertions.*;

import com.fasterxml.jackson.databind.ObjectMapper;
import java.nio.charset.StandardCharsets;
import org.junit.jupiter.api.Test;

class StatusPayloadGuardTest {
    private final StatusPayloadGuard guard =
        new StatusPayloadGuard(new ObjectMapper());

    @Test
    void allowsOnlyTwoApprovedFields() throws Exception {
        byte[] raw = """
            {"orderRef":"SYN-ORDER-041",
             "status":"DELIVERED"}
            """.getBytes(StandardCharsets.UTF_8);

        StatusUpdateRequest result = guard.parse(raw);
        assertEquals("SYN-ORDER-041", result.orderRef());
        assertEquals("DELIVERED", result.status());
    }

    @Test
    void rejectsAdditionalContactField() {
        byte[] raw = """
            {"orderRef":"SYN-ORDER-041",
             "status":"DELIVERED",
             "recipientPhone":"SYN-NOT-REAL"}
            """.getBytes(StandardCharsets.UTF_8);

        assertThrows(IllegalArgumentException.class,
            () -> guard.parse(raw));
    }

    @Test
    void rejectsUnboundedInput() {
        byte[] raw = new byte[4097];
        assertThrows(IllegalArgumentException.class,
            () -> guard.parse(raw));
    }
}
~~~

### 28.1. Điều gì chưa được test?

Test unit chưa chứng minh **HTTP gateway không ghi body, APM không thu query/header, API authorization đúng, client SDK không gửi phone, broker không giữ raw**. Cần integration tests capture actual bytes ở **browser→network→proxy→service→event/log/vendor test sink** trong sandbox.

### 28.2. Kiểm tra version drift

Tạo test cho field mới, nested customer object, unknown header, query string chứa fake email, multipart attachment không được duyệt và schema update. Khi baseline đổi phải có review; không đổi test cho PASS bằng cách thêm mọi field vào ALLOWED.

### 28.3. Không dùng dữ liệu người dùng thật

Dùng **SYN-ORDER**, placeholder không liên hệ được, fake tokens và isolated test endpoints. Test với raw token/phone thật sẽ tạo thêm bản sao trong CI artifacts và logs, trái chính mục tiêu giám sát excess collection.

## 29. SQL: Quan sát query scope bằng metadata thay vì đọc raw PII

Ví dụ dưới dựa PostgreSQL và schema **giả định**. Mục tiêu là minh họa nguyên tắc SQL probes **không tự dump customer rows**. Chỉ chạy trong sandbox/đúng quyền; DBMS khác có catalog/privilege semantics khác nhau.

### 29.1. Inventory schema columns

~~~sql
-- Metadata review: không trả giá trị thực của người dùng.
SELECT table_schema, table_name, column_name, data_type
FROM information_schema.columns
WHERE table_schema IN ('app_private', 'data_contract')
ORDER BY table_schema, table_name, ordinal_position;
~~~

So với **classification catalog/approved field set**. Một cột được đặt tên status có thể đổi semantics, do đó metadata scan không đủ để đánh giá nội dung.

### 29.2. Kiểm tra effective privileges

~~~sql
-- Giả định các đối tượng/roles tồn tại trong sandbox.
SELECT
    has_table_privilege(
        'status_reader',
        'app_private.delivery_orders',
        'SELECT'
    ) AS can_read_base_table,
    has_table_privilege(
        'status_reader',
        'data_contract.order_status_v1',
        'SELECT'
    ) AS can_read_status_view;
~~~

Đối với reader chỉ cần view, kỳ vọng **baseTable=false, statusView=true**. Cần kiểm tra thêm **role inheritance/PUBLIC, security-definer functions, ownership, row-level security/owner bypass và external copies**. Một query quyền không chứng minh toàn bộ effective access.

### 29.3. Bảng chỉ lưu metadata collection observations

~~~sql
CREATE TABLE monitoring_collection_observation (
    observation_ref       TEXT PRIMARY KEY,
    collection_point_ref  TEXT NOT NULL,
    purpose_ref           TEXT NOT NULL,
    policy_version        TEXT NOT NULL,
    schema_fingerprint    TEXT NOT NULL,
    unexpected_field_cnt  INTEGER NOT NULL
                          CHECK (unexpected_field_cnt >= 0),
    payload_size_band     TEXT NOT NULL,
    decision_code         TEXT NOT NULL,
    observed_at           TIMESTAMPTZ NOT NULL
);
~~~

**Không có cột raw_payload, customer_phone, delivery_address hoặc auth_token**. Dù là metadata, bảng này vẫn cần owner, access, retention, protected audit và limits.

### 29.4. Phát hiện drift theo đường và policy

~~~sql
SELECT
    collection_point_ref,
    policy_version,
    decision_code,
    COUNT(*) AS observations,
    SUM(unexpected_field_cnt) AS unexpected_fields
FROM monitoring_collection_observation
WHERE observed_at >= TIMESTAMPTZ '2026-11-29T00:00:00Z'
  AND observed_at <  TIMESTAMPTZ '2026-11-30T00:00:00Z'
GROUP BY collection_point_ref, policy_version, decision_code
ORDER BY unexpected_fields DESC;
~~~

Đây là truy vấn báo cáo metadata; **không biết nội dung field**, không phân biệt false positive, và có thể có sampling bias. Dùng cùng **owner-approved contract version và source telemetry coverage** khi kết luận.

### 29.5. Không cho scanner dùng tài khoản DB owner

Scanner chỉ cần catalog/approved view có thể dùng **read-only role ít quyền**. Không bật SELECT toàn base tables hoặc raw SQL bind logs chỉ để làm dashboard. Nếu cần privileged inspection trong incident, dùng **timeboxed break-glass, audit và restricted analysis**.

## 30. Policy-as-code cho giám sát Excess collection

Pseudo YAML bên dưới mô tả các rules cần được triển khai ở **CI, SDK, API, egress gateway, logging và lifecycle workers**; nó **không phải cấu hình runnable** của một sản phẩm cụ thể.

~~~yaml
policy_id: excess_collection_monitoring
version: 5
module_ref: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION

defaults:
  unknown_collection_point: deny_or_review
  unknown_purpose: deny
  unclassified_field: restrict_and_review
  raw_entity_serialization: forbidden
  request_body_logging: forbidden
  raw_credentials_in_telemetry: forbidden
  unapproved_third_party_autocapture: forbidden
  dynamic_expand_all_fields: forbidden
  missing_retention_policy: review
  missing_owner_or_coverage: surface_unknown

collection_contracts:
  - point_ref: STATUS-ANALYTICS-SDK
    purpose_ref: status_navigation_analytics
    approved_fields:
      - eventType
      - screenRef
      - latencyBand
      - schemaVersion
    denied_categories:
      - personal.contact
      - personal.exact_location
      - authentication.secret
      - personal.free_text
    allowed_destinations:
      - APPROVED-ANALYTICS-PROJECT
    time_and_frequency_ref: ON_NAVIGATION_BOUNDED
    retention_policy_ref: ANALYTICS-LIFECYCLE
    require_sdk_config_and_network_tests: true

  - point_ref: STATUS-API-V2
    purpose_ref: delivery_status_update
    approved_fields:
      - orderRef
      - status
    approved_actor_scope_ref: AUTHORIZED_ORDER_OWNER
    reject_unknown_json_fields: true
    require_trusted_tenant_binding: true
    max_payload_bytes: 4096
    retained_raw_request_body: false
    collection_observation_ref: SAFE-METADATA-V2

detectors:
  - rule_ref: UNAPPROVED_FIELD
    kind: deterministic
    action: reject_and_alert
  - rule_ref: CREDENTIAL_IN_TELEMETRY
    kind: high_risk_content
    action: quarantine_and_escalate
  - rule_ref: UNEXPECTED_NEW_SDK_DESTINATION
    kind: destination_change
    action: review_before_release
  - rule_ref: PAYLOAD_SIZE_DRIFT
    kind: statistical
    action: investigate
  - rule_ref: RETENTION_EXCEEDED
    kind: lifecycle
    action: verify_target_and_disposition

privacy_safe_telemetry:
  allow_dimensions:
    - collectionPointRef
    - purposeRef
    - policyVersion
    - violationCategory
    - decisionCode
    - payloadSizeBand
  forbid_values:
    - rawRequestBody
    - recipientPhone
    - deliveryAddress
    - accessToken
    - signedUrl
    - aiPrompt
    - documentBytes
  sampling_and_coverage_report_required: true
  evidence_access_policy_ref: RESTRICTED-INVESTIGATION
  retention_policy_ref: MONITORING-METADATA-LIFECYCLE

governance:
  data_owner_approval_for_new_fields: true
  verify_actual_emitted_bytes_in_sandbox: true
  verify_downstream_copies_after_incident: true
  review_on_sdk_schema_purpose_vendor_change: true
  use_per_target_outcome_states: true
~~~

### 30.1. Điểm thực thi policy

| Rule | Nơi áp |
| --- | --- |
| Allowed form/SDK properties | Client event builder, tag manager policy |
| API request fields and max body | Gateway/controller/serializer |
| Trusted tenant/record | Application policy/DB RLS as appropriate |
| SQL projection | Repository/DB view and grants |
| CDC fields | Source connector transformation/restricted topic |
| No raw logs | Logging SDK/collector config and tests |
| AI tool field scope | Tool proxy/PDP/RAG retriever |
| Vendor destination allowlist | Egress proxy/network/IAM |
| Storage retention | DB/topic/object/log lifecycle |
| Schema drift review | CI/CD contracts and owner approval |
| Incident copy cleanup | Per-target disposal workflow |

### 30.2. Config không phải bằng chứng runtime

Một YAML rule có thể đúng nhưng **SDK không nạp config, một endpoint bypass gateway hoặc APM auto-capture có bản mặc định riêng**. Cần capture actual bytes/destinations trong sandbox và sampling/monitoring rõ coverage ở production.

### 30.3. Chính sách có thể xung đột

Một purpose contract cho courier được lấy address, trong khi global analytics contract cấm. Nếu một event cùng lúc đi vào analytics SDK, nó **không tự hợp lệ vì courier có quyền address**. Conflict giải quyết theo **recipient/collection point/purpose**, không dùng “highest privilege wins”.

## 31. Evidence, các trạng thái phát hiện và xác minh

Một finding cần theo dõi **điểm phát hiện, hệ thống đã làm gì, data raw đã đi đến đâu và remediation tới đâu**, không chỉ một trạng thái resolved.

### 31.1. Mẫu finding metadata-only

~~~json
{
  "findingRef": "EXCESS-COLLECTION-SYN-041",
  "collectionPointRef": "STATUS-ANALYTICS-SDK",
  "purposeRef": "status_navigation_analytics",
  "policyVersion": "COLLECT-MIN-V5",
  "findingCode": "UNAPPROVED_CONTACT_FIELD",
  "fieldCategoryRef": "personal.contact",
  "schemaFingerprintRef": "SCHEMA-FP-SYN-V3",
  "firstObservedAt": "2026-11-30T09:00:00Z",
  "observedCount": 18,
  "detector": "FIELD_CONTRACT",
  "collectionDecision": "BLOCKED_AT_SDK",
  "riskState": "REVIEW_REQUIRED",
  "evidenceRef": "EVID-SYN-041",
  "copyTargets": [
    {"targetRef": "SDK_OFFLINE_BUFFER", "state": "VERIFIED_CLEAN"},
    {"targetRef": "APP_APM", "state": "PENDING_REVIEW"},
    {"targetRef": "ANALYTICS_VENDOR", "state": "UNKNOWN"}
  ],
  "overallState": "PARTIAL"
}
~~~

Ví dụ hoàn toàn hư cấu. **BLOCKED_AT_SDK** có thể là bằng chứng đã chặn **một boundary**, không chứng minh không có bản trong offline buffer, APM hoặc vendor; per-target states phải độc lập.

### 31.2. State machine nên tách

| State | Ý nghĩa | Không được suy |
| --- | --- | --- |
| OBSERVED | Một tín hiệu được ghi nhận | Chắc chắn là vi phạm |
| CLASSIFIED | Đánh giá category/impact | Scope đã đầy đủ |
| POLICY_VIOLATION_CONFIRMED | So với approved contract thấy sai | Dữ liệu đã delivered |
| CONTAINMENT_REQUESTED | Gửi lệnh dừng/ngăn | Lệnh đã áp |
| ENFORCEMENT_APPLIED | Một system báo đã chặn | Không có bypass path |
| EFFECTIVE_PREVENTION_VERIFIED | Test cho thấy đường cụ thể không còn collect | Downstream copies đã xóa |
| COPY_INVENTORY_PENDING | Chưa biết đủ data sinks | Không có copies |
| DISPOSITION_REQUESTED | Đã yêu cầu xóa/restrict | Đã xử lý |
| DISPOSITION_APPLIED | Target báo áp | Bản backup/subprocessor đã sạch |
| DISPOSITION_VERIFIED | Có evidence cho target/scope | Mọi target chưa biết đã sạch |
| PARTIAL | Một hoặc nhiều target chưa hoàn tất | Có thể đóng toàn bộ |
| UNKNOWN | Thiếu coverage/chứng cứ | Có hoặc không có sự cố chắc chắn |
| CLOSED_WITH_LIMITATIONS | Quyết định đóng với caveats rõ | Mọi residual risk bằng zero |

### 31.3. Metadata cũng cần retention

FindingRef, sourceAssetRef, policyVersion, count band và event timestamps có thể liên kết tới một chủ thể/sự kiện. Hạn quyền dashboard, thời gian lưu và export theo mục đích giám sát. Không đưa raw customer identifiers vào incident summary rộng.

### 31.4. Điều gì là bằng chứng PASS?

**CI schema PASS** chứng minh contract trước deploy; **SDK network capture PASS** chứng minh test environment; **production metrics** cho thấy một khoảng quan sát; **effective ACL probes** xác minh quyền; **vendor attestation** có phạm vi/giới hạn. Không gộp thành “mọi data đã an toàn” khi thiếu đường, thiếu thời gian hoặc unknown copies.

## 32. Retention, correction và deletion sau khi đã thu thập thừa

Một lỗi excess collection có thể được sửa ở source nhưng các bytes trước đó đã nằm trong **DB, log, analytics SaaS, mobile offline buffer, search index, vector store, broker, DLQ, exports và backups**. Việc ngăn phát thêm không đủ để xử lý **hậu quả lịch sử**.

### 32.1. Phân biệt các thao tác

| Operation | Tác dụng | Giới hạn |
| --- | --- | --- |
| Stop new collection | Chặn event/field mới | Copies cũ chưa được xử lý |
| Reject API unknown fields | Ngăn persistence trong service đó | Proxy/APM có thể đã nhận raw |
| Revoke SDK/vendor access | Ngăn recipient truy cập qua một đường | Dữ liệu vendor đã tải/lưu còn |
| Mask output | Giảm dữ liệu người xem nhìn thấy | Source raw vẫn có thể tồn tại |
| Correct source value | Cập nhật dữ liệu sai | Cached/derived copies có thể stale |
| Delete DB row | Xử lý một source target | Broker/backups/search/index vẫn còn |
| Expire log/topic retention | Xử lý theo lịch storage | Không đảm bảo immediate physical erasure |
| Publish tombstone | Yêu cầu stream state xóa theo key | Segments/backups/subscribers còn bản |
| Destroy encryption key | Hạn decrypt qua key path | Plaintext đã export không biến mất |
| Disposition downstream | Xử lý/restrict per target | Cần evidence và hold review |
| Restore with current policy | Ngăn stale data xuất hiện lại | Phải reconcile current deletion/correction |

### 32.2. Không tự áp một thời hạn chung

Retention có thể phụ thuộc **purpose, policy, hợp đồng, data category, preservation hold và yêu cầu áp dụng**. Không có một con số ngày đúng cho mọi logs, SDK buffers, backups hay audit evidence. Monitoring nên so **retentionPolicyRef và observedAge/target state**.

### 32.3. Một hold không phải quyền tiếp tục sử dụng

Có thể cần giữ chứng cứ trong vault vì nghĩa vụ bảo toàn, nhưng không tự cho phép SDK analytics tiếp tục **sử dụng hoặc chia sẻ phone**. Tách **preserve restricted evidence** khỏi **serve/process for normal purpose**.

### 32.4. Source corrected, event stale

~~~text
T0: SDK V1 captures full contact + status
T1: Policy changes; SDK V2 should collect only navigation metrics
T2: Source approves deletion of some contact data
T3: Offline queue or DLQ replays V1 full contact

Unsafe:
  Replay V1 -> analytics vendor -> contact reappears

Required:
  Check current purpose/schema/retention/deletion ledger
  Reject or re-project old event before egress
  Verify existing V1 copies separately
~~~

Không so trực tiếp sequence version của SDK với decision version của deletion ledger như chúng thuộc cùng một thứ tự; phải dùng **domain precedence và authoritative current state**.

### 32.5. Evidence per target

Một action cleanup chỉ có thể báo **DB=VERIFIED, SDK_OFFLINE_QUEUE=PENDING, APM=PARTIAL, VENDOR_BACKUP=UNKNOWN**. Overall phải giữ **PARTIAL**; source cleanup hoàn tất không chứng minh mọi nơi đã xử lý.

## 33. Playbook ứng phó khi phát hiện excess collection

Khi hệ thống phát hiện field nhạy cảm ngoài purpose, cần phản ứng theo rủi ro và **không biến quá trình điều tra thành một luồng sao chép raw data lớn hơn**.

### 33.1. Các bước incident/issue handling

1. **Tiếp nhận:** Từ deterministic policy, DLP, report của người dùng, vendor, QA hoặc anomaly.
2. **Phân loại tín hiệu:** Confirm field/category, purpose, severity, confidence, coverage.
3. **Xác định source và đường:** SDK, form, API, database, broker, log, AI tool, export hay third-party.
4. **Xác minh phạm vi:** Các phiên bản app/SDK, tenants/records, thời gian, count/size band, recipients và data destinations.
5. **Containment mới:** Disable autocapture, reject unknown fields, chặn egress/vendor route, revoke unapproved grants hoặc isolate job.
6. **Ưu tiên bảo vệ evidence:** Metadata-only audit; raw chỉ khi thật cần và với quyền/trách nhiệm riêng.
7. **Đánh giá đã nhận thực tế:** Có raw request vượt boundary chưa? Broker/vendor/SaaS có ACK/ingestion không? Lưu trữ chưa?
8. **Kiểm tra bản sao:** APM, error logs, offline queue, retries/DLQ, snapshots, exports, search, AI prompts, vendor caches và backups.
9. **Xử lý credentials:** Nếu session token/API key bị thu, đánh giá revoke/rotation, scope và attack exposure.
10. **Sửa gốc:** Explicit DTO/schema, SDK settings, DB projection, row policy, IAM, contract approval và retention rule.
11. **Regression tests:** Synthetic marker, wrong-tenant, new field, hidden metadata, stale replay và logging behavior.
12. **Correction/disposition:** Áp các quyết định xóa/restrict/correct theo per-target copy policy/hold.
13. **Đánh giá nghĩa vụ thông báo:** Theo policy/hợp đồng/pháp luật áp dụng; không tự bịa ngưỡng hay deadline.
14. **Verify containment:** Actual emitted bytes, network destinations, denied permissions và source pipeline.
15. **Báo cáo minh bạch:** Confirmed impact, unknowns, residual risk, copy targets chưa khắc phục và next owner.
16. **Phòng tái diễn:** Thêm CI schema guard, SDK version monitor, purpose/data owner review và alert coverage check.

### 33.2. Không gọi một anomaly là breach trước khi có bằng chứng

Payload size tăng có thể do approved feature. Mặt khác, một field credential xuất hiện trong logs có thể cần xử lý ngay mà không chờ thống kê hoàn hảo. Phân biệt **candidate signal → confirmed policy violation → confirmed downstream exposure → remediated**, với severity và uncertainty.

### 33.3. Không đưa raw data vào ticket

Một nhân viên thấy phone trong analytics event có thể muốn chụp màn hình và dán vào incident channel. Điều này **tạo bản sao mới và thêm recipients**. Sử dụng **restricted evidenceRef, field path/category và hashes của artifacts khi phù hợp**; không dùng hash raw phone làm identifier phổ biến vì dictionary attacks.

### 33.4. Xử lý quyền vendor và subprocessors

Nếu raw đã đi tới vendor, cần xác định **endpoint/account/project, logs, storage, backups, support access và onward processors** trong hợp đồng/thiết kế thực. Chỉ một email “đã xóa” hoặc API 200 không chứng minh tất cả copies đã disposed; ghi mức evidence và giới hạn.

## 34. Dashboard và quy trình vận hành monitoring

Một dashboard tốt giúp owner thấy **coverage, policy violations, trend, residual copies và các reviews đến hạn**. Không biến dashboard thành bảng data khách.

### 34.1. Các nhóm thông tin gợi ý

~~~text
Collection governance:
  - approved / unknown collection points
  - contracts with missing owner or purpose
  - field classification coverage
  - unreviewed SDK/vendor/schema changes

Enforcement:
  - contract allows / rejects / quarantines
  - category-based violations by service/route
  - unexpected field count bands
  - direct DB or event schema bypass findings

Runtime:
  - request count and payload size distribution
  - tracking frequency by approved event class
  - logs/APM body capture configuration drift
  - new CDC/AI/tool/vendor destinations

Lifecycle:
  - raw copy targets by status
  - retention and review overdue
  - deletion/correction/restore reconciliation
  - unverified vendors and subprocessors

Assurance:
  - negative test coverage
  - synthetic canary findings
  - detector sampling/uptime
  - evidence freshness
~~~

### 34.2. Dashboard không cần raw drill-down mặc định

Operator thường cần **serviceRef, category, policyVersion, count, status, owner và safe evidenceRef**. Nếu case investigation cần raw, mở **separate restricted workflow** có justification, audit và retention; không mở theo một nút showAllPayloads cho mọi engineer.

### 34.3. Review cadence theo rủi ro

- **Trong mỗi deployment:** schema diff, SDK config, new destination/field.
- **Liên tục hoặc theo streaming window:** deterministic violations, unusual payload/row rates và coverage gaps.
- **Theo kỳ vận hành:** data owner review, stale policy contracts, vendor/subprocessor/retention changes.
- **Sau incident/replay/restore:** xác minh old raw data không được phát lại, effective permissions đúng.
- **Khi purpose thay đổi:** cập nhật hợp đồng trước thay đổi collection.

Không có một cadence mặc định phù hợp mọi hệ thống; chọn theo severity và volume, tránh tạo alert fatigue.

### 34.4. Ownership và escalation

| Vai trò | Trách nhiệm chính |
| --- | --- |
| Product/business owner | Chứng minh purpose và utility của fields |
| Data owner | Duyệt data categories, fields, record scope |
| SDK/mobile/web owner | Hạn autocapture, telemetry settings |
| Backend/API team | Validate payload, row/field projection, logs |
| Data platform/DB team | Grants, ETL/CDC/export, retention |
| Security/privacy | Risk, incident triage, monitoring guardrails |
| SRE/observability | Collector uptime, safe alert routing, capacity |
| Vendor management | Scope, subprocessor, contract, external copies |
| QA/verification | Synthetic positive/negative tests, evidence |

Một finding cần **accountable owner và response state**, không được chuyển liên tục giữa các team mà không ai chịu trách nhiệm.

## 35. Lộ trình triển khai monitoring excess collection

Thiết kế nên bắt đầu từ **các boundary rủi ro cao và có khả năng chặn trực tiếp**, không cố thu full production traffic để lập baseline.

### 35.1. Giai đoạn A — Kiểm kê

- Inventory endpoints/forms/SDKs, DB roles/queries, topics, logs/APM, AI tools, vendors, test exports.
- Map source owners, data categories và purposes.
- Ghi danh sách **collectors và processors** kể cả default tooling.
- Xác định các trường nguy cơ cao: credentials, direct identifiers, location, free text, health/financial data, raw documents.
- Đối chiếu retention/backup/third-party destinations.
- Nêu rõ unknowns nếu không có instrumentation hoặc vendor visibility.

### 35.2. Giai đoạn B — Xác định approved baseline

- Tạo **field/purpose/recipient/row/precision/frequency matrix**.
- Tách approved operational collection khỏi analytics, debug và AI.
- Thiết kế schema/DTOs, nested allowlists, strict request handling.
- Chọn safe metrics dimensions và sampling coverage.
- Duyệt alert severity và fail behavior theo nghiệp vụ.
- Đặt owner, contract version, review triggers và retention.

### 35.3. Giai đoạn C — Thử nghiệm có kiểm soát

- Dùng synthetic tenants A/B và các field hư cấu nhạy cảm.
- Bắt exact bytes **trước và sau** API/SDK/serializer, đúng test trust boundary.
- Thử SDK auto-capture, mobile offline queue, error path, retries/DLQ và log forwarding.
- Thử schema field mới, nested metadata và signed URL.
- Test wrong tenant, bulk read và direct DB access.
- Test scanner blind spots/unsupported file type.
- Đo operational load và memory overhead của field checks.
- Kiểm tra collector/evidence không tự giữ raw value.

### 35.4. Giai đoạn D — Progressive rollout

- Bật **CI checks và preventable boundary validation** trước.
- Instrument safe counters cho các high-risk collection points.
- Theo dõi rollout theo app/SDK/collector version.
- Alert owner trên unapproved added fields, auth/tenant violations, vendor destination changes.
- Tránh block hàng loạt chỉ bằng payload size anomaly; triage confidence.
- Giữ **sampling/coverage report** và rollback plan không mở full capture.
- Thu hồi configs/credentials giúp full raw logs nếu không còn cần.

### 35.5. Giai đoạn E — Lifecycle và kiểm chứng

- Reconcile old logs, SDK offline buffers, event history, exports, OCR/AI derived stores.
- Đánh giá retention/hold/correction/deletion per target.
- Test backup/replay/restore với current classification/purpose.
- Thực hiện vendor/processor review và recipient-specific field tests.
- Xuất evidence states có giới hạn thay vì status GREEN chung.
- Review baseline khi product feature, data category hoặc platform changes.

### 35.6. Rollback an toàn

Nếu field validator chặn workflow hợp lệ, có thể **chuyển sang approved prior contract, queue review hoặc disable feature tạm** theo decision. Không rollback về **log full request body, accept all fields hoặc SELECT * bằng admin account** vì đây là mở lại excess collection.

## 36. Case study: Analytics SDK thu thập thừa thông tin giao hàng

### 36.1. Bối cảnh

Một nền tảng giao vận Spring Boot có các thành phần:

~~~text
Customer mobile app
  -> Status API
  -> Order / Shipment DB
  -> Event broker
  -> Notification Service
  -> BI warehouse

Parallel observability/data flows:
  Mobile analytics SDK
  Session replay SDK
  API gateway access logs
  APM error collection
  CDC connector
  OCR evidence pipeline
  AI support assistant
  Third-party analytics service
~~~

Mục đích **status screen analytics** chỉ cần biết trang được mở và latency bucket. Nhưng một SDK upgrade bật **auto-capture form fields** và một error handler in serialized full OrderEntity.

### 36.2. Quan sát đầu tiên

~~~text
Approved status analytics fields:
  eventType
  screenRef
  latencyBand
  schemaVersion

Runtime observation:
  SDK V3 event includes recipientPhone, deliveryAddress
  APM exception contains request.body including deliveryNote
  CDC topic carries raw before/after Order row
  AI support tool can read all tenant documents

What monitoring detects:
  schema field fingerprint changed
  unexpected categories: contact, location, free text
  sdk version and vendor destination changed
  error logs show high-risk field category markers
  CDC/access review flags overbroad reader scope
~~~

Ở đây **không phải mọi đường chắc chắn là sự cố cùng nguyên nhân**: SDK autocapture, logging và CDC có owners/purposes khác nhau. Cần đánh giá **đã được duyệt hay không** theo từng contract, không gộp chỉ vì cùng business domain.

### 36.3. Ma trận before/after

| Boundary | Before (rủi ro) | After (mục tiêu) |
| --- | --- | --- |
| Mobile analytics | Entire form state | Explicit navigation event fields |
| Session replay | Auto capture text inputs | Disable/mask fields theo purpose |
| Status API | OrderEntity input/output | Narrow DTO + trusted row scope |
| APM | Full request/exception object | ErrorCode, routeRef, traceRef; no values |
| CDC | Raw before/after to many consumers | Restricted raw lane + approved projection |
| BI | Per-order contacts in table | Coarse metrics theo approved purpose |
| AI support | Full tenant documents | Case-bound minimal retrieval |
| Vendor | Receives customer contact | Only approved analytics properties |
| Retry/DLQ | Raw event copies | Minimal envelope and controlled retention |
| Backup/restore | Old settings and data revived | Current policy/decision reconciliation |

### 36.4. Thiết kế canary và contract test

Tạo **synthetic user và hai tenants A/B**, cùng local orderRef nhưng owner khác. Điền **SYN-NO-CAPTURE-PHONE-MARKER** vào field contact giả trong sandbox, mở status screen, trigger error, offline queue flush, webhook retry, rồi kiểm tra:

1. Network analytics SDK không có marker trong body, header hoặc URL.
2. Session replay không giữ text value hoặc ảnh chụp chứa field.
3. API/status DTO không fetch/serialize raw contact khi không cần.
4. APM logs chỉ chứa error metadata, không raw payload.
5. Broker status topic chỉ có approved fields.
6. CDC raw lane không cấp subscribe cho status/BI consumer.
7. AI tool chỉ fetch case resources đã được authorize.
8. Wrong-tenant queries/SDK metadata bị deny.
9. Old SDK offline buffers và historical analytics copies được đánh giá riêng.
10. Test monitor captures **violation code**, không copy chính marker vào production dashboard.

### 36.5. Remediation plan

1. Disable third-party SDK autocapture tại đúng project/environment.
2. Implement allowlisted event builder và SDK version contract gate.
3. Fix error handler để chỉ log safe metadata.
4. Change backend status repository thành explicit projection, keep row authorization.
5. Tách raw CDC dành cho use case có quyền khỏi minimal status stream.
6. Restrict AI tool access và no raw prompt logging.
7. Triage thời gian/phạm vi SDK V3 đã chạy và bên nhận/vendor copies.
8. Review APM logs/exports/search/BI/backup theo retention/hold policy.
9. Revoke/rotate exposed tokens nếu có bằng chứng token được thu.
10. Run integration tests trên mobile→SDK→API→broker→APM/vendor sandbox.
11. Reconcile correction/deletion/replay/restore paths theo current ledger.
12. Report target-by-target VERIFIED/PARTIAL/UNKNOWN và residual risk.

### 36.6. Kết quả nghiệm thu mẫu

~~~json
{
  "caseRef": "COLLECTION-DEMO-041",
  "policyVersion": "COLLECT-MIN-V5",
  "sourceIssue": "ANALYTICS_SDK_AUTOCAPTURE",
  "targets": [
    {
      "targetRef": "MOBILE_SDK_V4",
      "collectionState": "PREVENTION_VERIFIED",
      "evidenceRef": "EV-SDK-SYN"
    },
    {
      "targetRef": "STATUS_API_V2",
      "collectionState": "PREVENTION_VERIFIED",
      "evidenceRef": "EV-API-SYN"
    },
    {
      "targetRef": "APM_LEGACY_LOGS",
      "dispositionState": "PARTIAL",
      "evidenceRef": "EV-APM-SYN"
    },
    {
      "targetRef": "ANALYTICS_VENDOR_HISTORICAL_COPIES",
      "dispositionState": "UNKNOWN",
      "evidenceRef": null
    },
    {
      "targetRef": "BACKUP_RESTORE_GATE",
      "verificationState": "PENDING",
      "evidenceRef": null
    }
  ],
  "overallState": "PARTIAL"
}
~~~

Đây là **case và bằng chứng hư cấu**. Không được kết luận toàn hệ thống đã an toàn chỉ vì SDK mới phát ít fields: dữ liệu historical ở vendor, APM và backups vẫn cần xử lý đúng phạm vi.

### 36.7. Câu hỏi thực hành

1. Vì sao SDK thu full form state là excess collection khi analytics chỉ cần screenRef?
2. Giảm API response có ngăn APM nhận request body không?
3. Byte count tăng là bằng chứng chắc chắn PII đã được thu không?
4. Điều gì khiến zero DLP alerts có thể là false confidence?
5. Tại sao policy baseline không nên học tự động từ traffic cũ?
6. Một opaque orderRef có thể vẫn là dữ liệu linkable vì sao?
7. Vì sao cần cùng local orderRef giữa tenants A/B trong negative tests?
8. Content DLP có thay strict field allowlist không?
9. Khi nào một field location/phone được phép ở courier app nhưng không được ở analytics SDK?
10. Điều gì khác giữa prevention verified và downstream disposition verified?
11. Tại sao mobile offline queues cần kiểm tra sau SDK upgrade?
12. Khi nào cần kiểm soát prompt/RAG tool data categories?
13. Vì sao scanner có thể tự tạo bản sao nhạy cảm mới?
14. Làm sao phát hiện raw PII trong metrics labels mà không export label values?
15. SDK vendor ACK có chứng minh đã xóa backups không?
16. Nếu một false positive khiến UI ngừng hoạt động, nên điều chỉnh gì mà không bật lại full capture?

## 37. Bộ kiểm thử end-to-end: Excess collection monitoring

Để xác minh một hệ thống giảm và giám sát thu thập thừa, phải kiểm tra cả **behavior ở collection boundary**, dữ liệu **thực được emit/ghi** và khả năng **phát hiện–xử lý–đối soát**. Dùng synthetic fixtures; không lấy production PII làm vật thử nghiệm.

| Tình huống | Kết quả kỳ vọng |
| --- | --- |
| SDK status event đúng fields | ACCEPT, không raw contact |
| SDK tự thêm recipientPhone | REJECT/quarantine và alert contract violation |
| SDK thêm address dưới nested customFields | Detect unknown nested path |
| SDK version mới bật auto form capture | CI/config probe hoặc runtime drift |
| Mobile offline event V1 còn raw contact | Reconcile/re-project trước flush |
| Session replay ghi text input | Test marker không xuất hiện |
| Browser URL chứa token/query email | Route/query telemetry sanitization |
| Browser crash reporter gửi full form | No raw capture |
| Analytics event dùng customerId làm label | Metric cardinality/field policy FAIL |
| Header baggage chứa phone | Remove/deny unapproved propagation |
| Traceparent được coi là auth source | Negative trust check FAIL |
| Gateway request body auto log | Telemetry guardrail FAIL |
| API request có unknown contact field | Schema guard REJECT hoặc controlled omission |
| API accepts Map unknown keys | Contract tests FAIL |
| Valid schema nhưng wrong tenant | Authorization DENY |
| A/B có cùng local orderRef | Không cross-tenant read |
| Client tự đặt tenantRef=B | Không dùng làm authority |
| API response status-only nhưng ORM fetch full entity | Data access/overfetch review |
| Reporting DB role direct SELECT base table | Least-privilege probe FAIL |
| SQL SELECT * sau schema add field | Projection/schema drift test FAIL |
| DB query tăng rows vì lawful peak | Không tự coi là privacy incident |
| Query trả 10k raw records cho single-status task | Row scope/bulk alert |
| CDC before/after chứa phone ngoài approved purpose | Restricted route/projection required |
| Kafka key là email/phone | Contract/key/header monitor FAIL |
| New event schema có optional contact | Approval required, compatibility insufficient |
| Retry/DLQ ghi full raw event | Copy/retention finding |
| Replay V1 gửi lại field đã cấm | Current contract re-projection/deny |
| Outbox chứa full CustomerEntity | Data minimization test FAIL |
| AI tool truy xuất full tenant documents | Tool scope/row policy DENY |
| RAG context chứa unrelated PII | Minimal context test FAIL |
| AI prompt raw được log ở APM | Log policy FAIL |
| OCR chỉ cần flag nhưng lưu full text | Excess extraction finding |
| PDF nhìn bị che nhưng text layer còn | Content/metadata verification FAIL |
| Image EXIF GPS lộ trong export | Metadata scrub/field review |
| File DLP không hỗ trợ format | UNKNOWN/REVIEW, không PASS mặc định |
| SaaS CRM tự đồng bộ toàn contacts | Connector field/row scope review |
| SDK thêm third-party destination | Destination governance alert |
| Subprocessor mới xuất hiện | Contract/transfer review |
| Analytics vendor ACK 200 | Delivery outcome only, not privacy verified |
| DLP zero alerts khi collector off | Coverage alarm, no all-clear |
| Statistical payload size anomaly | Triage before severity conclusion |
| One API token in logs | High-risk containment/rotation review |
| Synthetic canary xuất hiện trong APM | Finding có evidence, không raw data export |
| Test runner đọc production clone | Source/provenance guard DENY |
| Production-like sample trong CI artifact | Data source/retention finding |
| Metrics labels có unique orderRef | Privacy metric design FAIL |
| Monitoring observation stores rawBody | Monitoring system itself FAIL |
| Log scan gửi raw snippets sang vendor khác | Processor/egress review |
| Source field classification chuyển Restricted | Trigger contract/collector review |
| Feature purpose đổi analytics→marketing | Purpose review, not implicit reuse |
| Data retention vượt approved policy | Lifecycle drift alert |
| Legal hold tồn tại | Preserve restricted evidence; không mở use |
| Deletion được duyệt, stale event đến | No data resurrection |
| Restore backup bật old SDK V1 | Reapply current policy before serving |
| Producer hotfix chặn phone, vendor còn copy cũ | Overall PARTIAL/UNKNOWN |
| Alert owner không nhận notification | Monitoring coverage/escalation failure |
| Scanner sampled 10% | Report coverage; no global zero-violation claim |
| Suppression rule hết hạn | Trigger re-review/escalation |
| Root cause fixed nhưng CI test chưa chạy | Not EFFECTIVE_PREVENTION_VERIFIED |
| Incorrect fieldCategory type label | Classification review, not silent allow |
| Valid bulk recovery job có approval | Authorized exception with bounded scope |
| Retry after policy registry outage | Fail behavior theo contract, no accept-all |
| Empty payload with forbidden header | Header contract FAIL |
| Field name hợp lệ nhưng value chứa raw token | DLP/content validation |
| API request bị reject nhưng proxy đã log body | Proxy copy still tracked |
| SDK tracking frequency tăng đột biến | Frequency drift investigation |
| Location precision chuyển zone→GPS | Precision drift review |
| Export chỉ 3 columns nhưng all tenants | Row minimization FAIL |
| CSV hidden sheet/raw value còn | File content validation FAIL |
| Correct schema captured in sandbox | Runtime prod coverage vẫn cần |
| Missing source inventory for new integration | UNKNOWN/REVIEW rather than approved |
| Data owner grant expired | Collection stop/review |
| Delete response ACK từ vendor | Per-copy disposition remains pending |
| Copy target không nằm trong inventory | Finding/coverage UNKNOWN |

### 37.1. Given–When–Then: Field thừa từ SDK

~~~text
Given:
  - Analytics contract chỉ cho eventType, screenRef, latencyBand
  - Synthetic status screen có form field chứa SYN-NO-CAPTURE-MARKER
When:
  - SDK phát navigation event và flush offline buffer
Then:
  - không có marker trong network payload, headers, query
  - server/vendor test sink không nhận field thừa
  - giám sát ghi event type/policy and outcome only
~~~

### 37.2. Given–When–Then: API đúng schema nhưng sai tenant

~~~text
Given:
  - Actor tenant SYN-A chỉ có quyền order SYN-A/041
  - Tenant SYN-B cũng có local orderRef 041
When:
  - Caller SYN-A gửi request với tenantRef=SYN-B
Then:
  - server kiểm tra trusted ownership và DENY
  - không fetch/cache/serialize row SYN-B theo context của caller A
  - audit chỉ ghi metadata quyết định, không raw row
~~~

### 37.3. Given–When–Then: Dữ liệu đã bị thu trước khi sửa

~~~text
Given:
  - SDK V1 từng ghi recipientPhone
  - SDK V2 đã chặn phone
  - APM logs và vendor archives của V1 còn tồn tại
When:
  - remediation verification chạy
Then:
  - V2 prevention có evidence PASS
  - old APM/vendor copies có disposition statuses riêng
  - overall không VERIFIED nếu còn PARTIAL/UNKNOWN
~~~

### 37.4. Given–When–Then: Scanner không có coverage

~~~text
Given:
  - DLP rule chỉ scan JSON body
  - Một OCR file được đưa vào PDF attachment
When:
  - dashboard thấy zero alerts
Then:
  - coverage report cho biết attachments chưa được kiểm tra
  - finding vẫn UNKNOWN/REVIEW theo policy
  - không dùng zero để tuyên bố an toàn
~~~

### 37.5. Bộ fixture thử nghiệm đề xuất

Dùng **hai tenant SYN-A/SYN-B**, một đơn trùng local orderRef, một event status-only, một event thừa contact, một signed URL giả không khả dụng, một payload có unexpected nested metadata, một PDF synthetic có hidden text marker, một SDK offline event cũ và một deletion decision giả. Đủ để test nhiều đường mà **không cần production data hoặc external live contact**.

### 37.6. Xác minh qua các chặng, không chỉ một unit test

Chạy ở sandbox: **form/SDK → HTTP network → gateway → Spring Boot/controller → DB/cache → event broker/DLQ → APM/log collector → vendor test sink**. Xác minh actual body/headers/URL, policy outcomes, downstream writes và cleanup; sau đó triển khai **privacy-safe production coverage** với limits rõ.

## 38. Những sai lầm thường gặp

**Sai lầm 1 — “Không có data breach nghĩa là không thu thừa.”** Excess collection có thể tồn tại dù chưa có truy cập trái phép được ghi nhận.

**Sai lầm 2 — “Càng nhiều logs càng dễ bảo mật.”** Raw logs có thể nhân bản phone, token, tài liệu và tạo privacy risk mới.

**Sai lầm 3 — “API trả ít fields nên app không thu thừa.”** ORM/SDK/APM có thể đọc hoặc ghi full entity trước khi trả DTO.

**Sai lầm 4 — “Payload nhỏ nghĩa là an toàn.”** Một key/token/identifier có thể nhạy cảm dù chỉ vài byte.

**Sai lầm 5 — “Field names không có phone là đã sạch.”** Free text, document bytes, hashes và hidden metadata vẫn chứa dữ liệu.

**Sai lầm 6 — “Đo số lượng alerts đủ.”** Cần detector coverage, sampling rate, false negatives và thời gian quan sát.

**Sai lầm 7 — “Zero DLP alerts chứng minh không có PII.”** Scanner có thể offline, unsupported hoặc sampling thiếu.

**Sai lầm 8 — “Thiết lập SDK hiện tại có thể thay monitoring runtime.”** Version/default settings và remote config có thể drift.

**Sai lầm 9 — “Baseline = dữ liệu hệ thống vẫn thu từ trước tới nay.”** Lịch sử có thể chứa collection vượt purpose.

**Sai lầm 10 — “Auto-learn baseline là đủ.”** Có nguy cơ bình thường hóa trường thừa.

**Sai lầm 11 — “Người có clearance cao được thu mọi field.”** Cần permission và purpose từng task.

**Sai lầm 12 — “Schema valid đồng nghĩa đúng tenant.”** Row-level authorization phải được kiểm tra riêng.

**Sai lầm 13 — “Có mask UI là APM không nhìn thấy raw.”** Backend logging và telemetry cần control độc lập.

**Sai lầm 14 — “Đã reject API là raw chưa chạm hệ thống.”** Proxy, SDK và request logs có thể đã thu trước.

**Sai lầm 15 — “Một DLP alert nên kèm nguyên raw match.”** Alert đó tạo bản sao nhạy cảm mới.

**Sai lầm 16 — “Raw CDC topic dùng chung vì internal.”** Recipients/purposes khác nhau, before/after có thể chứa PII.

**Sai lầm 17 — “Chỉ monitor JSON body.”** Header, URL, query, key, attachment, OCR và logs có thể chứa sensitive values.

**Sai lầm 18 — “Tombstone hoặc TTL chứng minh xóa sạch.”** Backup, replicas, archives và vendor copies tồn tại khác nhau.

**Sai lầm 19 — “Một model/tool không xuất PII thì input không nhạy cảm.”** Dữ liệu đã đi vào prompt/context.

**Sai lầm 20 — “SDK permission location là purpose approval.”** Quyền hệ điều hành không cho phép mọi precision/frequency/use.

**Sai lầm 21 — “Tokenization luôn làm dữ liệu anonymous.”** Token/mapping và cross-dataset linkage có rủi ro riêng.

**Sai lầm 22 — “Dữ liệu synthetic không cần monitoring.”** Test có thể dùng secrets thật hoặc SDK gửi ra live vendor.

**Sai lầm 23 — “Một scan dashboard với per-user label giúp triage.”** Monitoring có thể trở thành kho identifiers mới.

**Sai lầm 24 — “Tự động cập nhật allowlist để giảm cảnh báo.”** Field mới cần owner/purpose review.

**Sai lầm 25 — “Rollback code cũ luôn an toàn.”** Old SDK/schema có thể bật lại full capture.

**Sai lầm 26 — “Vendor HTTP 200 là đã xử lý đủ obligations.”** Không chứng minh retention/subprocessor/deletion.

**Sai lầm 27 — “Thấy payload bytes tăng là incident severity High.”** Cần xem content/purpose/classification/recipient.

**Sai lầm 28 — “Chỉ cần kiểm tra production current data.”** Replay/restore/offline queues có thể hồi sinh raw values cũ.

**Sai lầm 29 — “Dùng admin DB để giám sát sẽ nhìn rõ hơn.”** Scanner có thể trở thành superuser data collector không cần thiết.

**Sai lầm 30 — “Khi source đã ngừng thu, mọi bản sao đã sạch.”** Cần per-target lifecycle evidence.

## 39. Checklist triển khai và vận hành

- **Owner:** Mỗi collection point có data owner, team vận hành và reviewer.
- **Purpose:** Có business task cụ thể, không thu “để tiện nghiên cứu sau”.
- **Inventory:** Form, SDK, API, DB, broker, logs, OCR, AI, SaaS, nonprod và backups.
- **Classification:** Field categories có owner/version và unknown default-restrict.
- **Field contract:** Allowlist rõ, nested properties bị kiểm soát.
- **Row scope:** Tenant/case/assignment từ trusted identity/resource mapping.
- **Precision:** Location/time/value ở mức đủ cho purpose.
- **Frequency:** Cùng một metric không bị thu hàng trăm lần vô lý.
- **History:** Chỉ fetch/import khoảng thời gian được duyệt.
- **Destinations:** Vendors/accounts/projects/regions và onward transfers đã review.
- **SDK:** Autocapture/session replay/remote config và offline queue được kiểm tra.
- **API:** Typed DTO, schema validator, body limits và safe error behavior.
- **Backend:** Không overfetch CustomerEntity, hạn ORM joins.
- **Database:** Role/grants, RLS, views và SELECT * được review.
- **Messaging:** Event schema, key/header, CDC before/after, retry/DLQ.
- **Logging:** Không raw body, SQL bind, token, cookie hoặc PII trong metrics labels.
- **AI:** Tool/context retrieval theo authorization, no raw prompt logging.
- **Files:** PDF/OCR/EXIF/text layer/attachments và object versions được review.
- **Monitoring telemetry:** Field-presence/category/count/bands, không raw values.
- **Coverage:** Nêu rõ collector uptime, sampling và unsupported formats.
- **Detector:** Deterministic, anomaly và heuristic có behavior khác nhau.
- **Alerts:** Có severity theo risk, owner, evidenceRef và runbook.
- **False positives:** Có suppression scope/expiry, không tắt detection toàn cục.
- **CI:** Schema diff/new SDK/new vendor/retention changes phải được review.
- **Runtime:** Kiểm tra actual emitted bytes/destinations trong sandbox.
- **Security:** Least-privilege collector, credential management và external egress.
- **DLP:** Supplementary scan, không thay allowlist hoặc purpose.
- **Synthetic tests:** Canary không dùng real tokens/contacts.
- **Tenant tests:** Cùng local IDs cho A/B, deny cross-tenant.
- **Lifecycle:** Retention/hold/correction/deletion riêng cho source và copies.
- **Replay:** Không phát lại schema V1 dữ liệu đã bị cấm.
- **Restore:** Reapply current policies trước mở traffic/serving.
- **Incident:** Triage scope/copies, containment, secret rotation nếu cần.
- **Vendor:** ACK khác disposition verified; subprocessors/copies cần review.
- **Metrics:** Đo enforcement, exposure, coverage và remediation, không chỉ bytes.
- **Evidence:** Method/version/targetRef/outcome; unknowns minh bạch.
- **Report:** Không tuyên bố VERIFIED khi chưa đủ scope/paths.
- **Review trigger:** Purpose/field/classification/recipient/SDK/schema/region thay đổi.

## 40. Tổng kết

**Excess collection** là tình trạng hệ thống **thu thập hoặc tạo bản sao dữ liệu nhiều hơn mức cần và được phê duyệt** cho một mục đích. Nó có thể xảy ra ở **frontend SDK, API, backend overfetch, SQL, CDC, broker, APM/logging, OCR, AI tools, SaaS, test environments hoặc backup**, ngay cả khi giao diện và response cuối chỉ cho thấy các trường tối thiểu.

Giám sát hiệu quả bắt đầu từ **data inventory và classification → purpose-specific field/row/precision/frequency contract → producer/input enforcement → privacy-safe telemetry → deterministic/schema/behavioral/content signals → triage và containment → inventory downstream copies → retention, correction/deletion và restore reconciliation → evidence per target và review baseline**. Một hệ thống tốt phải đo **những trường được thu, lý do, nơi nhận, phạm vi và tuổi của dữ liệu** mà không cần tạo thêm một kho raw PII để “giám sát”.

Kết quả mong muốn là **chỉ những gì thực sự cần mới được thu**, phát hiện nhanh khi behavior/schema/SDK/vendor thay đổi và xử lý cả dữ liệu đã lọt vào những bản sao trước khi sửa. Một strict schema PASS, zero alerts, source hotfix hoặc vendor ACK **không tự chứng minh mọi data path đã an toàn**; những điểm chưa quan sát hoặc bản sao chưa xác minh phải giữ trạng thái **PENDING, PARTIAL hoặc UNKNOWN**, thay vì tuyên bố đã hoàn tất tuyệt đối.






# Đã có data map

## 1. “Đã có data map” nghĩa là gì khi chuẩn bị production?

**Data map** (bản đồ dữ liệu) là tập thông tin có cấu trúc mô tả **dữ liệu nào đang tồn tại, được thu ở đâu, xử lý vì mục đích gì, đi qua những hệ thống và bên nhận nào, được lưu thành những bản sao nào, ai có quyền truy cập, chịu chính sách lưu giữ/xóa nào và có thể xác minh các thông tin ấy bằng cách nào**.

Trong module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, người học thiết kế phân loại và tối thiểu hóa dữ liệu từ **kiểm kê, gắn nhãn nhạy cảm, xác định mục đích sử dụng và phạm vi chia sẻ** đến **masking, hạn chế thu thập, retention, xóa dữ liệu, bảo vệ logs, bản sao và dữ liệu kiểm thử trong toàn vòng đời**. “Đã có data map” thuộc chương **Checklist production**, là **điều kiện trước khi triển khai và duy trì hệ thống**, không phải tên một bản vẽ để làm đẹp tài liệu kiến trúc.

Một bản vẽ “Web → API → Database” có thể đúng topology mạng nhưng **chưa đủ** để trả lời: số điện thoại của khách hàng còn nằm ở **HTTP traces, Kafka DLQ, CRM export, AI tool request, test database, noncurrent object versions và backup** hay không? Data map production-ready phải liên kết **tài sản dữ liệu → luồng xử lý → bản sao → mục đích/recipient → policy/owner → bằng chứng**.

**Câu hỏi đạt chuẩn:** “Từ một nhóm dữ liệu nhạy cảm xác định, đội ngũ có truy được mọi đường xử lý quan trọng đã biết, giải thích được vì sao chúng hợp lệ, kiểm soát được các bản sao và chỉ rõ những vùng chưa quan sát hay chưa xác minh không?” Nếu chỉ có danh sách DB table hoặc sơ đồ cũ, câu trả lời chưa đạt.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **data map, data inventory, data-flow diagram, lineage, catalog, processing record và copy registry**.
2. Thiết kế data map có **nguồn, field/record class, category/label, processing purpose, actor, recipient, storage, lifecycle và owner**.
3. Phân biệt **business source of truth, derived store, transient cache, log, snapshot, backup, vendor copy, AI/vector và test data**.
4. Xác định **canonical identifiers, node/edge semantics, tenant/region/trust boundary**, tránh đếm trùng và thiếu luồng.
5. Đặt các tiêu chí **complete enough, current, verified, attributable, actionable** cho production gate.
6. Xây **evidence ledger**, ghi rõ thông tin nào do config khai báo, scan phát hiện, trace quan sát hay owner xác minh.
7. Báo **UNKNOWN, inaccessible, unsupported, stale, shadow data** trung thực.
8. Áp data map vào **purpose limitation, minimization, masking, access control, retention, legal hold, deletion/DSAR và incident response**.
9. Dùng **policy-as-code, SQL/pseudocode, test suite, KPIs và change-trigger reviews**.
10. Đánh giá một case study và lập checklist ký duyệt có thể kiểm toán.

## 2. Data map khác gì với các tài liệu dễ bị nhầm?

| Công cụ/tài liệu | Trả lời tốt nhất | Phần chưa đủ nếu đứng riêng |
| --- | --- | --- |
| **Asset inventory** | Hệ thống, dataset, bucket, table, SaaS nào tồn tại? | Không cho thấy tất cả đường đi/đích đến |
| **Field catalog** | Schema, category, owner, label của field? | Không chứng minh field đã truyền cho ai |
| **Data-flow diagram** | Dữ liệu đi từ node nào sang node nào? | Có thể thiếu purpose, retention và runtime evidence |
| **Lineage graph** | Data/transform/copy nào bắt nguồn từ đâu? | Không tự chứng minh quyền hợp pháp |
| **Record of processing** | Hoạt động/mục đích/chủ thể/recipient nào được quản trị? | Có thể không đối chiếu với deployed pipeline |
| **CMDB/cloud inventory** | Tài nguyên và môi trường hạ tầng | Không nắm contents/sensitive categories |
| **DLP discovery** | Nơi scanner nghi/đã xác minh có dữ liệu nhạy cảm | Chỉ thấy các sources scanner được phép kiểm |
| **API schema registry** | DTO/event contract và phiên bản | Không đủ cho shadow exports/SDK/logs |
| **Copy registry** | Bản sao và vòng đời của snapshot/export/backup | Không đủ cho purpose và business source |
| **Data map tổng hợp** | Kết nối các lớp trên bằng node/edge/evidence/owner | Vẫn giới hạn theo coverage đã biết |

Data map nên là **living model** liên kết các nguồn bằng stable references và được cập nhật khi hệ thống thay đổi. Không nhất thiết phải mua một sản phẩm duy nhất; có thể kết hợp **catalog, IaC, schemas, service ownership, cloud discovery, lineage metadata, DLP scan, runtime telemetry và human review**, nhưng phải có **data model và trách nhiệm thống nhất**.

### 2.1. “Đã có tài liệu” khác “đã có dữ liệu kiểm chứng”

Một trang wiki liệt kê “Customer data ở DB A” có thể có ích, nhưng nếu pipeline thực tế vừa thêm **SaaS marketing export** mà bản đồ chưa ghi, data map chưa phản ánh production. Cần **deployed-source discovery, validation timestamps và drift alerts**.

### 2.2. Không gộp dữ liệu và hạ tầng

Một PostgreSQL instance có thể chứa bảng contact PUBLIC metadata, secret reset tokens và restricted identity evidence trong các schema khác nhau. Gắn duy nhất label INTERNAL lên cả instance làm mất thông tin. Cần **granularity phù hợp theo store, dataset, field/category và context**, cộng effective protection cho mixed data.

### 2.3. Data map không thay quyết định nghiệp vụ

Data map cho biết customer email được đưa vào AI prompt. Nó **không tự xác nhận** việc đó cần thiết hoặc hợp lệ. Cần nối tới **approved purpose, necessity evidence, lawful/contractual authorization, recipient và controls**.

## 3. Đơn vị mô hình: asset, data class, flow và copy

Một map có thể dùng graph với **nodes** và **edges**, cùng trạng thái evidence riêng.

### 3.1. Loại node chính

- **Source/collection node:** form, mobile sensor, client SDK, API ingress, batch import.
- **Business processing node:** Spring Boot service, Kafka consumer, ETL job, AI/RAG tool.
- **Primary storage node:** transactional DB, object store, authoritative identity store.
- **Derived storage node:** search index, feature store, warehouse, vector index, cache.
- **Telemetry storage node:** logs, traces, crash reports, SIEM, metrics series.
- **Transit/retry node:** queue, broker topic, DLQ, CDC stream, temporary worker disk.
- **Backup/restore node:** snapshot, immutable archive, object noncurrent version, DR copy.
- **External recipient node:** carrier, SaaS CRM, cloud observability provider, AI provider.
- **Developer/test node:** staging, local DB, CI artifacts, synthetic fixture store.
- **Governance/control node:** data owner, policy, retention/holds ledger, identity grants.

### 3.2. Loại edge chính

| Edge | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| COLLECTS | Nhận dữ liệu từ subject/client/partner | Mobile app → API |
| READS | Xử lý từ source | Support service → customer DB |
| WRITES | Tạo/sửa bản ghi | API → DB |
| TRANSFORMS | Đổi dữ liệu theo hợp đồng | ETL → masked mart |
| PUBLISHES | Phát event/message | API → Kafka |
| CONSUMES | Nhận event/message | Consumer → status store |
| EXPORTS_TO | Chuyển cho recipient | Billing → vendor |
| LOGS_TO | Tạo telemetry copy | Service → APM |
| CACHES_IN | Tạo cache | API → Redis |
| DERIVES | Tạo embedding/aggregate | RAG pipeline → vector store |
| BACKS_UP_TO | Snapshot/backup | DB → DR archive |
| RESTORES_TO | Khôi phục vào destination | Backup → restore sandbox |
| DELETES_OR_RESTRICTS | Propagate lifecycle actions | Rights ledger → store |

Một edge cần **data category/field scope, purpose, actor/system identity, action, recipient, location, transform, frequency, trigger, policy version, evidence**. Không chỉ vẽ mũi tên “sends data”.

### 3.3. Canonical ID của copy

Một nguồn có thể tạo hàng nghìn backups, CSV và vendor imports. Dùng **copy-safe-ref, source-safe-ref, storage locator đã hạn chế, tenant/region, run/time/version, category, owner, retention/hold và disposition state**. Không dùng nguyên email/phone làm graph ID hoặc public dashboard label.

### 3.4. Khi nào tách node?

Hai data stores có **access policy, retention, processor, region hoặc backup lifecycle khác nhau** nên thường tách, dù cùng một vendor. Một DB primary và read replica có thể cần nodes riêng để đánh giá rights/retention/region, không ghi “DB” duy nhất nếu chính sách khác.

## 4. Trục kiểm tra bắt buộc của một data map production

| Trục | Câu hỏi phải trả lời | Evidence nên có |
| --- | --- | --- |
| **Existence** | Asset/flow/copy có thật không? | Resource inventory, schema, deployment, observed traffic |
| **Identity** | Node/edge có stable canonical ref? | Registry ID, schema version, owner |
| **Classification** | Dữ liệu chứa category/label gì? | Catalog review, scanner result, lineage |
| **Purpose** | Vì sao xử lý? | Approved purpose ID/necessity review |
| **Authority** | Ai có quyền theo actor/tenant/action? | Policy/IAM/contract authorization |
| **Recipient** | Ai nhận và ở region/tenant nào? | Endpoint/vendor/processor register |
| **Minimization** | Đã bỏ field thừa tại source chưa? | DTO/event/ETL projection tests |
| **Security controls** | Mask/token/encrypt/deny ở đâu? | PEP config và boundary tests |
| **Lifecycle** | Retention anchor, due, holds, deletion? | Policy and rights ledger |
| **Copies** | Logs, queues, archives, test, backups? | Copy registry, store observations |
| **Owner** | Ai xác minh và xử lý gap? | Named accountable role/team |
| **Freshness** | Dữ liệu còn đúng ở build hiện tại? | Last scan, last observed, current version |
| **Quality** | Method có thấy được relevant data? | Inspection depth, false-negative tests |
| **Unknowns** | Chỗ nào chưa kiểm được? | Explicit UNKNOWN with reason/owner |

**Production gate không nhất thiết yêu cầu mọi bit trong doanh nghiệp được khám phá 100%**, nhưng phải có **defined scope, critical-path coverage, high-risk unknowns được hạn chế/đánh giá và điều kiện chấp nhận rủi ro có thẩm quyền**. Không biến một map vô hạn phạm vi thành lời hứa không thể kiểm.

## 5. Xác định phạm vi và mục tiêu trước khi map

Một data map cho một tính năng Spring Boot mới có thể tập trung vào **business data flows, external integrations, logs, backups và test environments** có liên quan, không cần mô tả mọi cáp mạng trong doanh nghiệp. Tuy nhiên không được bỏ các paths gây ảnh hưởng chính chỉ vì không thuộc team.

### 5.1. Scope contract

Nêu tối thiểu:
- **Service/module, phiên bản và môi trường**: production region/tenant, staging/dev/test liên quan.
- **In-scope data classes**: contact, payment, identity, secrets, unstructured, derived.
- **Actors/purposes**: khách hàng, support, analytics, carrier, AI tutor.
- **Source/sinks**: API, DB, broker, logs, SIEM, search, cloud/SaaS, backup.
- **Temporal window**: observed traffic, batch schedule, dormant but live paths.
- **Out-of-scope và lý do**: có người phê duyệt, tác động/expiry.
- **Evidence criteria**: mức chứng minh đủ cho high/medium/low risk.
- **Unknown/backlog**: owner và kế hoạch đo hoặc restrict.

### 5.2. Mục tiêu thực tế

Ví dụ “release payment status API v2” phải map **payment reference source, support view, webhook, logs/traces, queue/DLQ, backup, vendor egress**; không thể chỉ map REST controller. Ngược lại không cần vẽ toàn hệ thống HR nếu không có giao cắt/recipient liên quan, trừ khi shared telemetry hoặc identity policies làm nó thành path liên quan.

### 5.3. Time-bounded snapshot

Một **as-of map snapshot** có version, ngày kiểm, source schema/PEP version và evidence IDs để audit. Không so map tuần trước với tuần này mà quên phát sinh new routes, vendor accounts hoặc ingestion schema.

## 6. Kết nối data map với phân loại dữ liệu

Một map không có category/label sẽ không hỗ trợ đánh giá **mức rủi ro khi chia sẻ, masking, access và retention**.

| Category | Ví dụ | Cần map thêm |
| --- | --- | --- |
| Personal contact | Email, phone, address | Actor, purpose, recipient, formatting/partial mask |
| Government identity | ID number, scan | Restricted storage, share/retention, backups |
| Financial | Payment ref, invoice, refund | Payment processor, recordkeeping, exports |
| Authentication secrets | API key, refresh token, cookie | Secret store/log redaction, rotation paths |
| Health/special context | Notes, risk labels | Case-scoped access, reidentification |
| HR/confidential | Salary, employee evaluations | Staff/processor controls |
| Free text/media | Support chat, PDF, screenshots | Content inspection, text layers, metadata |
| Location | GPS, precise address | Purpose precision, history/retention |
| Derived/AI | Embeddings, inferred score, prompt chunks | Source lineage, provider, delete/restrict propagation |
| Operational metadata | Route/latency/error code | Sensitive labels if linkable |
| UNKNOWN | Encrypted ZIP, unowned SaaS asset | Restrict/review, never assumed clean |

### 6.1. Data label và category không hoàn toàn trùng

Category nêu **loại nội dung**; label nêu **mức bảo vệ có hiệu lực trong ngữ cảnh**. Một map có thể ghi *contact info* với label RESTRICTED trong support export, nhưng nguyên một instance chứa mixed classes cần **effective label/controls** theo dữ liệu rủi ro nhất ở boundary cụ thể.

### 6.2. Derived dữ liệu có thể còn nhạy

Hash email, stable token, aggregate của nhóm cực nhỏ và embedding liên kết tới source có thể tái nhận diện. Đừng đánh “ANONYMOUS” chỉ vì output không có chuỗi email rõ; cần **linkability/side-information assessment** và source lineage.

### 6.3. Unknown field/schema drift

Một GraphQL field hoặc JSON path mới chưa gắn label phải hiển thị **UNCLASSIFIED/UNKNOWN**, không tự “PUBLIC” và chuyển tới vendor. Map quality gate nên được nối với **schema registry và DLP discovery changes**.

## 7. Purpose, necessity và người nhận trên từng edge

Data map không chỉ trả lời “dữ liệu đi đâu” mà còn “**vì sao edge này tồn tại, có cần toàn bộ fields không**”.

### 7.1. Ví dụ cùng field phone

| Edge | Purpose | Tối thiểu hóa |
| --- | --- | --- |
| Checkout → DB | Delivery contact active order | Giữ scope đúng task, retention |
| DB → Carrier | Authorized delivery | Chỉ order contact/địa chỉ cần thiết |
| DB → Support UI | Resolve assigned case | Partial mask hoặc scoped reveal |
| DB → APM | Diagnose performance | Omit raw phone, safe event metadata |
| DB → Kafka status | Shipment status update | Không gửi phone nếu consumer không cần |
| DB → BI marketing | “Future insights” chưa duyệt | Block/review edge |
| DB → AI order status | Answer status | Safe status/ref projection |

### 7.2. Căn cứ và purpose tách nhau

Một task có purpose rõ chưa chắc có **lawful/contractual authority** xử lý từng category; ngược lại có authority không có nghĩa mọi field đều cần. Trong data map, **purpose ref, approved necessity evidence và legal/authority conditions** nên là thuộc tính khác nhau, được review theo môi trường và luật áp dụng.

### 7.3. Không tạo mục đích bằng cách viết chú thích sau

Nếu một live API đã gửi KYC image tới partner nhiều tháng và product thêm mô tả “risk analytics”, không thể coi đó là chứng cứ đủ cho historic processing. Phải làm **owner/privacy review, actual transfer inventory, risk handling và remediation**.

### 7.4. Outbound transfer là edge khác với internal read

Được phép đọc trong một nghiệp vụ không tự cho phép **external SaaS, AI provider, BI data lake hay new region** nhận dữ liệu. Mỗi recipient có purpose, field projection, access và retention riêng.

## 8. Bản đồ source → transform → sink với trust boundaries

Sơ đồ sau minh họa một customer service có dữ liệu sensitive. Nó chỉ là **mẫu**, không đại diện hệ thống thật.

~~~mermaid
flowchart TD
    USER[Customer web and mobile] --> API[Spring Boot API ingress]
    API --> AUTH[Task tenant and policy check]
    AUTH --> DB[(Authoritative customer and order DB)]
    DB --> EVENT[Minimal event producer]
    EVENT --> KAFKA[(Kafka and DLQ)]
    DB --> SUPPORT[Support DTO and masking]
    SUPPORT --> UI[Support UI]
    DB --> AI[AI tool scoped projection]
    AI --> PROVIDER[Approved model provider]
    API --> LOG[Structured safe logging]
    LOG --> SIEM[(SIEM and APM)]
    DB --> BACKUP[(Encrypted backup and DR)]
    DB --> EXPORT[Purpose-specific vendor export]
    EXPORT --> CARRIER[Carrier SaaS]
    DB --> SEARCH[(Search and cache)]
    SEARCH --> TEST[Dev or test copy review]
    KAFKA --> MAP[Data map evidence and lineage]
    UI --> MAP
    PROVIDER --> MAP
    SIEM --> MAP
    BACKUP --> MAP
    CARRIER --> MAP
    TEST --> MAP
    MAP --> REVIEW[Owner purpose retention rights and risk review]
~~~

### 8.1. Boundary phải ghi cả chiều đi và sao chép

Một sơ đồ REST API → DB mà thiếu **API → logs → external SIEM** tạo vùng mù. Backup và test copies là các nodes độc lập; chúng có retention/processor/permissions khác transactional DB.

### 8.2. Transport encryption không xác nhận purpose

TLS hoặc encryption at rest bảo vệ một số đường truyền/lưu trữ, không chứng minh **carrier có cần entire CustomerEntity** hay AI tool được dùng ID scan. Map cần ghi **data categories, exact fields, recipient and transformation**.

### 8.3. Ghi bất đồng giữa thiết kế và runtime

Một arrow trong tài liệu có thể là **DECLARED**; observed HTTP traffic/SDK traces có thể phát hiện **new runtime edge** chưa đăng ký. Data map phải lưu **declared vs observed vs reconciled**; không âm thầm ghi đè hiện trạng mà không review.

## 9. Copy graph và giới hạn của “source of truth”

Một data subject có thể có một record chính nhưng **nhiều copies** với mục đích và thời hạn khác nhau.

| Bản sao | Nguồn | Mục đích/bảo vệ cần map | Điểm dễ bỏ sót |
| --- | --- | --- | --- |
| DB read replica | Primary | Availability, scoped reads | Region, grants, lag, backups |
| Redis cache | API response | Short-lived performance | Key chứa PII, stale after revoke |
| Search index | Documents/customer DB | Authorized search | Snippets, raw metadata, reindex |
| Kafka topic | Producer | Event delivery | Headers/keys/DLQ/retry |
| HTTP/APM logs | API/error | Diagnostic purpose | Full request bodies/token |
| Warehouse | ETL | Approved analytics | Raw extract, export, low privilege |
| Vector store | RAG pipeline | Retrieval | Chunks, embeddings, memory |
| SaaS import | CRM/carrier | External approved purpose | Vendor retention/subprocessors |
| CSV/PDF | Exporter | Case/recipient-specific | Hidden text, local downloads |
| CI artifact | Tests | Synthetic validation | Raw production screenshots |
| Snapshot/DR | DB/object | Recovery/retention | Immutable/noncurrent versions |
| Temp stage | Migration/ETL | Limited transformation | Orphaned temp files on failure |
| Browser/mobile | API response | User session | Offline cache, screenshots |

### 9.1. Source deletion không tự xóa copies

Một source row bị xóa có thể vẫn trong log/queue, backup, external export hoặc vector index. Map phải hỗ trợ **rights/deletion propagation**, tracking theo **COPY_PENDING, VERIFIED_IN_SCOPE, HOLD_PRESERVED, UNKNOWN**; không suy mọi bản sao đã xóa khi API không còn trả row.

### 9.2. Backups có tính chất riêng

Backup có thể **immutable, incremental chain, encrypted keys, offsite region và legal hold**. Không nhất thiết phải mask mọi backup theo cùng cách UI, nhưng map phải ghi **retention, restore-time ACL/rights/deletion rechecks, key access và due dates** theo approved policy.

### 9.3. Không tạo graph IDs từ raw data

Node ref \`customer:email@example.com\` làm data map trở thành kho PII mới. Dùng **opaque identifiers, source/tenant scoped keys và metadata minimization**; bản thân map cần quyền, retention và audit.

## 10. AI, analytics và derived data phải xuất hiện trong data map

AI/BI không được xem là “chỉ tính toán”. Chúng có thể tạo **prompt messages, tool results, embeddings, vector metadata, feature values, model traces, evaluation files và provider copies**.

### 10.1. Đường input tới model quan trọng hơn output filter

Một AI tutor hoặc support assistant có thể không hiển thị raw phone trong trả lời cuối nhưng **provider đã nhận full CustomerEntity qua tool call**. Map phải mô tả **DB → tool DTO → model gateway/provider → logging/trace/cache**, không chỉ user → chatbot.

### 10.2. RAG cần source lineage ở mức chunk

Một vector index có **chunk từ support ticket, schema version, owner/ACL, source label và expiry**. Data map không cần lưu raw content trong metadata registry, nhưng phải có **source-safe-ref và cách cập nhật/xóa index khi source đổi**.

### 10.3. Inference và combination risk

Một report aggregate của nhóm một người hoặc pseudonymous feature có thể vẫn suy ra trạng thái nhạy. Map cần category **DERIVED_LINKABLE**, permitted audience và reidentification/aggregation review khi phù hợp.

### 10.4. Provider và feature cụ thể

“Dùng AI cloud” chưa đủ: phải ghi **approved provider/account, region, feature, retention/data-use terms, fallback route, traces/support access và subprocessors** dựa hợp đồng hiện hành. Không tự coi provider no-training đồng nghĩa no-storage.

## 11. Logs và telemetry là sinks chính thức, không phải phụ chú

Một production data map được gọi là hoàn chỉnh nhưng bỏ logs/APM/metrics thì khó kiểm chứng data minimization. Tại lỗi runtime, error handler có thể gửi **đúng bản ghi nhạy** tới SIEM/vendor.

### 11.1. Log edges cần phân loại

- HTTP access: route template hoặc full URL có query?
- Application events: structured event code hoặc request body?
- SQL diagnostics: bind values có bị log?
- APM traces: baggage chứa user tokens/phone?
- Crash reports: memory dump/stack variables có raw data?
- Security audit: actor safe ref hay credential plaintext?
- AI tracing: prompt/tool result có được gửi?
- Metrics: label cardinality thấp hay raw email?

### 11.2. Source-first sanitization

Nếu policy cấm raw phone ra khỏi service, **collector-side redaction sau khi bytes đã rời source** không đạt yêu cầu. Data map phải ghi transform **tại emitter/source, serializer và egress**, rồi kiểm sink actually receives only allowed metadata.

### 11.3. Evidence audit không chứa raw values

Ghi **safe event ref, source node, category, control version, destination, timestamp, observation method, outcome**. Không lưu full raw payload chỉ để sau này “chứng minh chúng đã masked”.

## 12. Retention, deletion, legal hold và restore theo graph

Nếu data map không thể tìm copies theo record class/tenant/purpose/retention, các hành động **xóa, hạn chế xử lý, sửa dữ liệu, bảo tồn theo hold hoặc phục hồi** sẽ khó hoàn tất.

### 12.1. Retention gắn với business anchor

Một record invoice có thể cần lưu theo **approved record class và business event**. Không reset retention khi migrate sang DB mới hay export thành CSV. Map cần **record class, anchor, rule version, hold state, owner** và target copy due.

### 12.2. Legal hold chỉ trong scope

Một dispute invoice có thể buộc bảo tồn **invoice/related evidence**, không tự cho phép toàn bộ customer analytics/AI tiếp tục dùng raw dữ liệu. Trên map, edge **PRESERVES_FOR_HOLD** cần authority, case scope, restricted access, release/review path.

### 12.3. Deletion ledger và anti-resurrection

Tombstone/valid deletion phải đi tới **DB, search, cache, vector, event consumers và restore-time policy** theo nghĩa vụ áp dụng. Nếu CDC replay một old upsert sau delete, data map/lineage giúp tìm pipeline đã hồi sinh dữ liệu.

### 12.4. Không đánh đồng delete API với global erasure

DELETE 204 chỉ phản ánh một API operation; immutable backups, vendor imports, offline cache, object versions có thể còn. Báo **VERIFIED_IN_SCOPE, PENDING_EXTERNAL, PRESERVED_AUTHORIZED, UNKNOWN** với evidence rõ.

### 12.5. Thời hạn xử lý không có một con số chung

Retention, legal hold, data subject rights và permitted preservation phải do **Data Owner, Records, Privacy/Legal** xác nhận cho từng record class/hợp đồng/pháp luật áp dụng. Bài không đề xuất universal retention days.

## 13. Tiêu chuẩn “đã có” theo ba cấp độ bằng chứng

Không nên đặt tên **data map complete** chỉ vì có diagram. Mỗi asset/edge/copy phải có **evidence state** xác định để reviewer biết điều gì được khẳng định và phần nào chưa chứng minh.

| Evidence state | Ý nghĩa | Không được suy |
| --- | --- | --- |
| **DECLARED** | Kiến trúc/IaC/owner nói rằng flow tồn tại | Runtime dùng đúng flow |
| **DISCOVERED** | Resource/field/sink được scanner/catalog thấy | Content và recipients đều xác minh |
| **OBSERVED** | Telemetry/log metadata quan sát traffic/job | Mọi paths dormant đều được quan sát |
| **CLASSIFIED** | Category/effective label có validation | Purpose/access tự hợp lệ |
| **OWNER_VERIFIED** | Owner xác nhận source, task, recipients | Data đã được tối thiểu hóa ở egress |
| **RECONCILED_CURRENT** | Declared + discovered + observed + tests/owner match | Mọi external copy xóa được |
| **OUT_OF_SCOPE_APPROVED** | Có quyết định loại trừ kèm reason/owner/expiry | Mọi dữ liệu ngoài scope đều không rủi ro |
| **PENDING_REVIEW** | Có asset/edge nhưng chưa đủ evidence | Đã đạt production gate |
| **UNKNOWN** | Không biết nội dung, nguồn, recipient, version hoặc bị mất sensor | Không tồn tại/không nhạy cảm |
| **FAILED_VERIFICATION** | Đã xác minh mismatch/leak/false contract | Hệ thống có thể tiếp tục mà không xét severity |

Một evidence state có thể đi kèm **dimensions**: existence verified nhưng content classification unknown; owner verified nhưng runtime recipient unobserved. Không ép mọi kiểm chứng thành duy nhất status “DONE”.

### 13.1. Definition of done không chỉ là bảng status

Một production map đạt cần **governed source-of-truth, graph IDs, owner, critical-flow verification, category+purpose+recipient, lifecycle handling, change process và visible residual gaps**. State RECONCILED_CURRENT phải được **ràng buộc scope, thời điểm và phương pháp đo**, không phải nhãn vĩnh viễn.

### 13.2. Case không thể tự kiểm chứng qua API

Một vendor chỉ cung cấp **contract attestation**, không liệt kê backups. Map ghi **vendor-import/recipient known, retention asserted/attested, copies not independently enumerated**, giữ unknown residuals. Không đưa vendor flow vào “no copies” vì thiếu quyền.

### 13.3. Evidence độ mạnh khác nhau

Một owner nói “chắc không gửi PII” có độ tin cậy khác **captured safe synthetic test egress** hoặc schema-level allowlist. Risk-based acceptance có thể dùng nhiều evidence tiers, nhưng phải **công khai tiêu chí và blind spots**.

## 14. Kiểm kê từ nhiều nguồn để giảm blind spots

Data map chỉ tốt bằng khả năng khám phá các nodes và edges. Nếu chỉ import schema từ một DB, toàn bộ SaaS, Kafka, AI và browser SDK có thể vắng.

| Evidence source | Khả năng tìm thấy | Giới hạn điển hình |
| --- | --- | --- |
| CMDB/IaC/cloud inventory | Accounts, services, buckets, databases, networks | Thiếu contents và shadow vendor |
| Source code/schema registry | API DTO, events, SQL models, topic schemas | Không thấy mọi runtime overrides |
| DB metadata/catalog | Tables, columns, types, owners | JSON/free-text sensitive content khó phân loại |
| Object inventory | Files, versions, region, ACLs | Nội dung encrypted/unsupported |
| DLP discovery | Sensitive candidates/classes | False positives/false negatives, scan scope |
| Application tracing | Observed runtime calls | Sampling, missing SDK/internal background tasks |
| Broker metadata | Topics, producers, consumer groups | Payload/headers có thể không quan sát được |
| ETL/lineage metadata | Sources, transforms, targets, lineage | Manual CSV và ad-hoc exports |
| Vendor contracts/admin | SaaS tenants, processors, settings | Không hoàn toàn chứng minh actual copies |
| Log config/SIEM inventory | Telemetry sinks và settings | Raw pre-collector paths có thể bị bỏ sót |
| IAM/cloud audit | Actors/actions/egress | Không tự giải thích purpose |
| CI/Dev asset discovery | Fixtures, artifacts, runner stores | Laptop cá nhân hoặc unapproved cloud khó thấy |
| Human process review | Manual exports, incident evidence | Phụ thuộc chất lượng owner interview |

### 14.1. Independent discovery thay vì map từ một góc nhìn

Dùng **top-down** (business purpose → process → data flow) và **bottom-up** (resources/observed traffic → source/recipient graph) đối chiếu. Mismatch là điều hữu ích cần xử lý, không chỉ là lỗi báo cáo.

### 14.2. Unknown permissions

Nếu connector mất quyền đọc một bucket, đừng coi kết quả scan 0 như “0 sensitive data”. Ghi **asset exists, scan status FAILED/INACCESSIBLE, content UNKNOWN**, giữ trong denominator phù hợp và ưu tiên triage theo sensitivity/risk.

### 14.3. Không quét không có thẩm quyền

Data discovery không là giấy phép tự ý duyệt **nhân sự, máy cá nhân, thư riêng hoặc SaaS tài khoản khác**. Chỉ kiểm assets theo approved authority, RBAC và employee/privacy boundaries; unsupported sources cần risk owner review hoặc alternative attestation.

### 14.4. New-to-estate khác new-to-catalog

Một bucket chỉ vừa được scanner onboarding có thể tồn tại nhiều năm. Khi map thêm, ghi **first_discovered_at, source_creation/known-age, reason_for_visibility_change**, không kết luận công ty “mới tạo dữ liệu nhạy”.

## 15. Completeness: bao phủ phải có mẫu số rõ

“Đã map 95%” vô nghĩa nếu không biết đếm **hệ thống, flow, field, recipient hay bản sao**. Một data map nên công bố nhiều loại coverage với đơn vị riêng.

### 15.1. Population gợi ý

- **E**: Tất cả **eligible data-flow edges** đã được inventory trong scope snapshot.
- **V**: Số edges trong E **current reconciled** với owner, categories, purpose, recipient và required evidence.
- **U**: Edges trong E chưa đủ thông tin hoặc unobserved.
- **F**: Edges known mismatched/unsafe (ví dụ unapproved recipient hoặc raw field vượt contract).
- **A**: Edges có approved exception/out-of-scope treatment riêng; chúng phải được mô tả, không âm thầm xóa khỏi snapshot.
- **C**: Tổng copies inventory, **D**: copies có owner + retention/hold + verified disposition plan/current state.

**Edge verification coverage** trên eligible E:

\[
\operatorname{VerifiedEdgeCoverage}=\frac{V}{E}\times100\%.
\]

**Copy governance coverage**:

\[
\operatorname{CopyGovernanceCoverage}=\frac{D}{C}\times100\%.
\]

Nếu E hoặc C bằng 0, kết quả tương ứng **N/A**, cần kiểm inventory thật sự trống hay discovery thất bại. Không dùng 0/0 = 100%.

### 15.2. Phân tầng thay vì một tỷ lệ chung

Báo coverage theo **critical transaction flow, sensitive category, environment, region/tenant, external recipient, source team**. Một tỷ lệ 99% có thể che một **raw KYC export** chưa map: critical gap đó cần được hiện riêng.

### 15.3. Không dùng numerator từ declared alone

Một edge được vẽ nhưng chưa check actual SDK payload không được tính V nếu tiêu chí yêu cầu runtime validation. **DECLARED và VERIFIED** là trạng thái khác.

### 15.4. Invisible estate không nằm trong E, cần chỉ số riêng

E là **known in-scope edges**, không chứng minh mọi shadow integrations đã được tìm. Đặt cùng **discovery surface coverage, unowned source count, unsupported formats, scanner health và evidence freshness**.

### 15.5. Freeze snapshot để so sánh theo kỳ

Khi mở thêm AI provider hoặc cloud account, mẫu số tăng có thể làm tỷ lệ giảm dù map cũ không suy giảm. Báo **same-cohort coverage** và **newly onboarded edges** cùng scope/version change note.

## 16. Freshness: data map có thể đúng hôm qua và sai hôm nay

Một sơ đồ có owner đầy đủ nhưng **field/SDK/connector đã thay đổi** không đủ làm gate production cho release hiện tại.

### 16.1. Những thay đổi phải invalidate/review map

- API/GraphQL/gRPC **new field/route/error serializer**.
- Event schema mới, Kafka **header/key/DLQ topic** mới.
- New **SDK, analytics autocapture, crash reporting hoặc browser session replay**.
- New data warehouse/BI export, search index, cache replication.
- AI **tool, model/provider route, RAG corpus, vector index, fallback**.
- SaaS processor, subprocessor, region, tenant/account thay đổi.
- Database schema, CDC projection, snapshot/backup policy đổi.
- Data sensitivity label, owner/purpose/retention/legal hold/rights rule đổi.
- Restore/migration/rollback tạo temporary copies.
- Access grant/vendor support permissions hoặc incident/sensor failure đổi.

### 16.2. Freshness là per-edge/per-asset, không chỉ date của wiki

Một map được sửa hôm nay nhưng chưa kiểm lại scanner output có thể chỉ là **new last_modified timestamp**, không phải freshness. Ghi **last_observed, last_validated, evidence version, deployed build/source schema, sensor success và next review trigger**.

### 16.3. Dormant paths cần tests

Một batch job chạy theo quý hoặc failover route lâu không phát traffic có thể vắng trong runtime traces. Dùng **declared job schedule, IaC, integration/synthetic tests** và label **NOT_RECENTLY_OBSERVED** thay coi edge đã mất.

### 16.4. Owner rotation không được làm map mất trách nhiệm

Nếu team reorganize, owner ref cần được cập nhật và approved. **Unowned critical sink** là blocker/risk escalation, không chỉ lỗi điền thông tin.

## 17. Schema drift, dynamic payload và định dạng khó kiểm

Một map ở mức table/field dễ bỏ sót nội dung trong **JSON, XML, protobuf, Avro unknown fields, free-text, attachments, media, logs và AI prompts**.

### 17.1. Nested fields

Một DTO \`CustomerView\` chỉ có ten keys nhưng \`extraProperties\` có thể nhận **governmentId, coordinates, token**. Contract tests phải kiểm **nested JSON paths, arrays, alias/GraphQL fragments và unknown-property behavior**.

### 17.2. Media và document layers

PDF có hidden text, Excel có hidden sheets, image có EXIF/thumbnail, ZIP có nested files, video/audio có transcript. Map phải ghi **inspection method/depth**, ví dụ METADATA_ONLY, CONTENT_SAMPLED, FULL_SUPPORTED_SCAN, RESTRICTED_REVIEW; không gọi metadata scan là full-content.

### 17.3. Secrets/credentials

Live secret trong logs hoặc CI có thể là dữ liệu rất ngắn nhưng severity cao. Data map phải tìm cả **secret classes và secret-store ownership**, không chỉ đếm PII volume. Khi phát hiện credential exposure, xét **revoke/rotate/incident response** chứ không chỉ thêm label.

### 17.4. Unknown do encryption khác clean

Một encrypted ZIP không inspect được vẫn có asset metadata, owner/recipients và copy lineage. Đánh **UNKNOWN_CONTENT**; có thể restrict và yêu cầu xử lý ở trusted boundary, không giải mã tràn lan.

## 18. Minimum viable data map: template có thể sử dụng được

Một data map thực dụng có thể bắt đầu bằng **asset registry + flow registry + copy registry + evidence ledger**, thay vì một sơ đồ PNG không query được.

### 18.1. Asset registry minh họa

| asset_safe_ref | type | owner | category | environment | region/tenant | retention_ref |
| --- | --- | --- | --- | --- | --- | --- |
| src-customer-main | PostgreSQL domain dataset | customer-owner | contact/restricted mixed | prod | approved-region/a | customer-schedule |
| api-support-v2 | Spring Boot service | support-team | derived contact view | prod | approved-region/a | transient |
| msg-order-status | Kafka topic | integration-team | operational/linkable | prod | approved-region/a | event-schedule |
| logs-service | APM/SIEM sink | sre-owner | operational mixed | prod | vendor-tenant-r | telemetry-schedule |
| ai-tool-context | AI gateway output | ai-owner | minimized customer status | prod | provider-account-p | provider-terms |
| ext-carrier | carrier SaaS tenant | vendor-owner | approved delivery contact | external | contract-region | transfer-schedule |
| backup-customer-01 | DR copy group | db-ops | raw mixed restricted | DR | approved-region/b | backup-schedule |
| ci-fixtures | synthetic test dataset | dev-platform | synthetic verified | test | test-tenant | ci-schedule |

### 18.2. Flow registry minh họa

| flow_safe_ref | source → recipient | Data scope | Purpose | Control/evidence |
| --- | --- | --- | --- | --- |
| flow-01 | customer DB → support API | Masked phone and case status | Assigned support | Serializer negative test |
| flow-02 | status service → Kafka | Order safe ref/status | Event delivery | Event schema allowlist |
| flow-03 | API → APM | Route, latency, safe error code | Observability | Raw collector input check |
| flow-04 | DB → carrier | Order contact/address | Approved delivery | Export contract/tenant verification |
| flow-05 | DB → AI tool | Status-only | Answer scoped query | Tool egress test |
| flow-06 | DB → backup | Restricted raw snapshot | DR recovery | Backup manifest/restore rights test |

### 18.3. Copy registry minh họa

| copy_safe_ref | parent | store | copy type | disposition/current state |
| --- | --- | --- | --- | --- |
| copy-backup-chain-a | src-customer-main | DR region | incremental backup chain | restricted, due by approved rule |
| copy-export-batch-01 | flow-04 | carrier tenant | import file | external attested, residual unknown |
| copy-apm-buffer | flow-03 | APM tenant | telemetry buffer | retention assertion, inspection limited |
| copy-ci-run-117 | ci-fixtures | runner artifact | synthetic test output | verified synthetic |
| copy-dlq-queue-09 | msg-order-status | DLQ | failed messages | owner review/TTL |

### 18.4. Không nhét raw content vào metadata

Registry fields nên là **safe IDs/codes và policy refs**. Một reviewer cần mở hồ sơ gốc để xác minh classification thì dùng **authorized restricted source workflow**, không đưa full scanned ID card vào flow table.

## 19. Checklist cho đường thu thập và quyền dữ liệu

Đầu vào là nơi ngăn data minimization failures từ sớm. Một data map đầy đủ không chỉ có “form” node, mà phải có **fields received at network/API boundary**.

### 19.1. Ingress checks

- [ ] Mỗi form/API/SDK/batch import có owner và approved purpose.
- [ ] Chỉ có fields cần thiết được yêu cầu/nhận; progressive collection khi task phát sinh.
- [ ] Backend dùng **typed request DTO** và không tự map toàn entity.
- [ ] Unknown/extra fields xử lý theo contract, không mặc định persist/log.
- [ ] Actor/tenant/action/record authorization được server xác minh.
- [ ] SDK autocapture, location/mic/camera, session replay có kiểm thực tế.
- [ ] Raw secrets/credentials không bị thu vào support form hoặc logger.
- [ ] Free-text/attachments có guidance/inspection/retention phù hợp.
- [ ] Collection notice/choice/authority có workflow theo quy tắc áp dụng.
- [ ] Có test actual serialized ingress/egress với synthetic fixtures.

### 19.2. Không đồng nhất "optional" với "không thu"

Một HTML input optional vẫn có thể được SDK autocapture hoặc gửi qua hidden fields. Map phải ghi **observed payload properties và background collection**, không chỉ required frontend controls.

### 19.3. Cross-tenant, third-party content

Một người upload file có ảnh ID của người khác không tự cấp quyền sử dụng thông tin đó cho mọi mục đích. Map cần phân loại **subject scope và third-party/unstructured data handling**, không chỉ owner của user account.

## 20. Checklist cho xử lý nội bộ và chia sẻ

### 20.1. Processing checks

- [ ] Mỗi service job/ETL/CDC tool có approved task/purpose.
- [ ] Query/project dữ liệu tối thiểu, không dùng SELECT * vì tiện.
- [ ] Derived fields/AI features giữ source lineage/category.
- [ ] No unknown nested properties copied to generic extra_json.
- [ ] Event producer dùng **minimal event schema** thay full entity.
- [ ] Kafka headers/keys/DLQ/retry có copy mapping/retention.
- [ ] Logs/traces/crash/metrics labels được liệt kê như sinks.
- [ ] Internal access profiles và raw reveals có authorization/expiry.
- [ ] Search/warehouse/cache derivatives có lifecycle + tenant controls.
- [ ] Data owner duyệt **field use for each recipient**, không chỉ source collection.

### 20.2. External transfer checks

- [ ] Exact vendor/processor, tenant/account, region, subprocessors có ghi.
- [ ] Field export contracts/recipient purposes và authorities được approved.
- [ ] Cloud storage/AI features/provider fallback được kiểm vùng đích.
- [ ] Vendor import file, rejected rows, support exports có copy registry.
- [ ] Onward retention/deletion requests và attestations có evidence levels.
- [ ] No raw production data to personal AI, email, cloud drive for debugging.
- [ ] Source boundary validation bảo đảm không gửi dữ liệu thừa dù sink hiển thị đã masked.

### 20.3. Không xem IAM cho phép đọc là purpose approval

Một service identity có quyền SELECT một table là khả năng kỹ thuật, không chứng minh mọi field từ table cần chuyển tới model hoặc CRM. Map nối **business purpose và necessity review** vào edge.

## 21. Checklist cho retention, xóa và khôi phục

Một data map có ích khi trả lời được câu hỏi thực tế: **“Nếu chủ thể yêu cầu xóa hợp lệ hoặc bản ghi hết thời gian giữ, cần kiểm ở đâu?”**

### 21.1. Lifecycle checks

- [ ] Mỗi record/copy class có retention rule/owner.
- [ ] Original business anchor được giữ khi migrate/reindex.
- [ ] Legal hold có scope/authority, review, release và access riêng.
- [ ] Correction/restriction/erasure rights có propagation edges.
- [ ] Source/replicas/cache/search/queues/vector/exports được map.
- [ ] Snapshot/backup/DR có version/key/region/restore-time checks.
- [ ] Deletion evidence theo store/version, không chỉ API ACK.
- [ ] Vendor external copies có trạng thái requested/attested/verified/unknown.
- [ ] Restore/rollback/replay áp current authorization và deletion ledger trước serving.
- [ ] Unowned/unscannable copies được xem xét, không tự coi disposed.

### 21.2. Legal hold không mở quyền dùng lại

Một invoice được giữ cho dispute không tự được dùng vào marketing/AI analytics. Bản đồ nên mô tả **restricted preservation** và access case-specific, không dùng hold như universal bypass của retention.

### 21.3. Deletion không đồng nghĩa purge ngay

Một bản ghi có valid hold hoặc preservation obligation có thể chưa thể xóa; quyết định phải theo **Records/Legal/Privacy and Data Owner**. Map cho phép thấy bản nào **preserved authorized** thay vì giả “DONE”.

## 22. RACI và owner của data map

Nếu không có ownership, một data map sẽ cũ ngay sau release. Mỗi edge/copy quan trọng cần **accountable owner** và vòng review.

| Vai trò | Phần chịu trách nhiệm |
| --- | --- |
| Product/Business Owner | Purpose, field necessity, legitimate workflows |
| Data Owner | Category/effective label, approved recipients, retention implications |
| Data Steward | Inventory canonical IDs, mappings, lineage quality |
| Source Service Owner | Ingress/egress routes, DTOs, actual deployed configs |
| Data/ETL Owner | Transform/warehouse/export provenance, scheduled jobs |
| Platform/SRE | IaC/cloud accounts, logs, broker, scanner freshness/health |
| Security/IAM | Actor access, secrets, DLP findings, high-risk exposures |
| Privacy/Legal/Records | Rights, consent/authority conditions, hold/retention |
| AI Owner | RAG/tool/prompt/provider routes and derived copies |
| Vendor Management | External tenant/contract, processor/subprocessor evidence |
| QA/Independent Reviewer | Negative/positive tests, reconciliation and scoped proofs |
| Incident Response | Exposure scope/copy response, credentials, notification assessment |
| Release Manager | Critical gates, accepted residual risks, go/no-go decision |

### 22.1. Mỗi câu hỏi production phải có người trả lời được

“AI provider nào thấy field X?” — AI owner/platform. “DLQ còn bản sao gì?” — integration owner. “Retention của identity scan?” — Data/Records. “Can this role reveal phone?” — Security/Product. Không có owner cụ thể là **gap**, không chấp nhận “team công ty” chung chung.

### 22.2. Exceptions phải có approval và expiry

Một data path tạm cho incident/debug có thể cần raw scoped access, nhưng phải có **case, actor, purpose, exact sink, timebox, approval, cleanup/readback**. Không giữ general-purpose debug pipeline vĩnh viễn.

### 22.3. Governance cho metadata store

Data map chính nó có thể tiết lộ **mối quan hệ hệ thống, sensitive asset names và processor identities**. Cần RBAC, retention, audit và safe refs; không đưa credentials, personal emails hoặc raw document samples vào map.

## 23. Production go/no-go: phân loại blockers và exceptions

Gate tốt phải cho phép ra quyết định theo rủi ro, nhưng không mở đường **chấp nhận bừa các luồng nhạy cảm chưa rõ**.

### 23.1. Hard blockers minh họa

- Có **sensitive data egress tới recipient unapproved**, hoặc live secrets bị log.
- **Unknown owner/unknown purpose** cho high-risk critical flow mà vẫn cho production transfer.
- Mismatch khiến **cross-tenant data exposure** hoặc unauthorized raw access.
- Không biết xử lý **valid deletion/restriction/hold** trên một critical source-to-copy path.
- Missing critical flow inventory: AI tool, external SaaS import hoặc broker path có raw payload.
- Không có evidence rằng actual deployed **source/recipient boundary** bảo vệ đúng.
- Retention/restore path có khả năng **resurrect deleted subject** và chưa có control.
- Scanner bị lỗi nhưng dashboard báo “100% clean” khiến decision sai.

### 23.2. Có thể chấp nhận có điều kiện khi được phê duyệt

Một low-risk, non-critical path có **metadata-only coverage, known unsupported content, restricted access, owner, remediation date và risk acceptance** có thể được đánh giá riêng theo governance. Không tự gán mức chấp nhận chung cho mọi tổ chức; sensitive legal obligations phải xem tình huống cụ thể.

### 23.3. Gate decision record

Ghi **release ref, scope snapshot/version, critical flow test refs, outstanding UNKNOWN/F, data owners, Security/Privacy sign-off, approvals/exceptions, risk rationale, expiry, next scan plan, rollback response**. Không chỉ tick checkbox “map available”.

### 23.4. Điều kiện “GO” phải đo được

Ví dụ GO khi **all critical category→recipient edges có current owner-approved purpose and verified data contract**, không còn confirmed unapproved raw transfer, quyền/lifecycle critical paths pass; các gaps còn lại có scope và approved mitigation. Một GO có nghĩa **đã đáp ứng điều kiện đã phê duyệt trong scope**, không là chứng nhận hết rủi ro.

## 24. Policy-as-code: hợp đồng data map production

YAML sau là **mẫu policy/data contract minh họa**, không phải cấu hình mặc định của Spring Boot, OpenTelemetry, một cloud provider hoặc công cụ quản trị data lineage. Trong production cần chuyển thành **catalog schema, discovery integrations, validators, CI/CD gates, approvals và runtime checks** có owner.

~~~yaml
policy_id: production-data-map-readiness-v3
policy_version: 3
state: APPROVED_EXAMPLE
service: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
chapter: Checklist production
topic: Đã có data map

scope:
  service_ref: customer-platform
  environments: [production, approved-staging, test-copy-paths]
  include_regions: approved-service-and-dr-regions
  high_risk_categories:
    - government-identity-evidence
    - authentication-secrets
    - personal-contact-and-location
    - financial-and-payment
    - health-or-special-context
    - raw-free-text-and-documents
    - derived-linkable-ai-context
  release_snapshot:
    as_of_utc: REQUIRED
    source_deployment_version: REQUIRED
    mapping_schema_version: REQUIRED
    inventory_and-sensor-version: REQUIRED

trusted_sources:
  owner_register: verified-data-owners-and-stewards
  purpose_register: approved-processing-purpose-and-field-necessity
  classification: category-label-and-provenance-catalog
  cloud_discovery: authorized-accounts-and-resources
  sdk_and_schema: deployed-interfaces-and-event-contracts
  recipients: approved-vendor-tenant-region-subprocessor-register
  rights: current-correction-restriction-and-deletion-ledger
  retention: record-class-business-anchor-schedules
  legal_holds: scoped-authorized-hold-register
  evidence: versioned-scan-test-and-human-review-ledger

identity:
  node_id: opaque-stable-asset-ref
  edge_id: opaque-stable-flow-ref
  copy_id: opaque-stable-copy-ref
  prohibit_personal_identifier_as_graph_key: true
  include_tenant_region_and-source-version: true
  aliases_and_renames_have-lineage: true

node_types:
  - COLLECTION
  - BUSINESS_PROCESS
  - PRIMARY_STORE
  - DERIVED_STORE
  - TELEMETRY_STORE
  - TRANSIT_QUEUE_OR_DLQ
  - BACKUP_AND_DR
  - EXTERNAL_RECIPIENT
  - DEV_AND_TEST
  - RIGHTS_AND_POLICY_CONTROL

edge_types:
  - COLLECTS
  - READS
  - WRITES
  - TRANSFORMS
  - PUBLISHES
  - CONSUMES
  - LOGS_TO
  - EXPORTS_TO
  - DERIVES
  - CACHES_IN
  - BACKS_UP_TO
  - RESTORES_TO
  - RIGHTS_PROPAGATION

each_active_sensitive_edge_requires:
  - canonical-source-and-destination
  - owner_and-accountable-business-function
  - data-class-category-and-effective-label
  - processing-purpose-and-necessity-reference
  - actor-tenant-action-and-authorization-profile
  - exact-recipient-and-location
  - minimal-approved-field-projection
  - transformation-and-protection-point
  - source-and-destination-schema-versions
  - update-frequency-and-processing-trigger
  - source-to-copy-lineage-and-copy-owner
  - applicable-retention-anchor-and-rule
  - correction-restriction-and-deletion-path
  - scoped-hold-or-exception-process
  - current-evidence-level-and-last-verified-time
  - gaps-and-unknown-reasons

coverage_contract:
  edge_unit: canonical-active-in-scope-flow
  numerator: verified-current-edges-with-all-required-evidence
  denominator: all-eligible-in-scope-flow-edges
  zero_denominator: N_A
  unknown-or-inaccessible-stays-in-denominator: true
  separate_discovery_inventory-completeness: true
  separate_critical_and_noncritical-coverage: true
  copy_governance:
    numerator: copies-with-owner-retention-and-current-handling-evidence
    denominator: all-inventoried-in-scope-copies
  no-missing-data-is-zero-risk-claims: true

evidence_states:
  - DECLARED
  - DISCOVERED
  - OBSERVED
  - CLASSIFIED
  - OWNER_VERIFIED
  - RECONCILED_CURRENT
  - PENDING_REVIEW
  - UNKNOWN
  - FAILED_VERIFICATION
  - OUT_OF_SCOPE_APPROVED

inspection_methods:
  - METADATA_ONLY
  - SCHEMA_VALIDATED
  - CONTENT_SAMPLED
  - FULL_SUPPORTED_CONTENT
  - SYNTHETIC_EGRESS_TESTED
  - HUMAN_RESTRICTED_REVIEW
  - EXTERNAL_ATTESTED
  - INACCESSIBLE
  method_mismatch_cannot-pass-as-content-verified: true

critical_gate:
  go_requires:
    - all-critical-edges-have-current-purpose-and-owner
    - critical-classes-have-current-classification
    - exact-external-recipients-and-regions-reviewed
    - no-confirmed-critical-unapproved-sensitive-egress
    - source-to-copy-paths-for-log-ai-saas-backup-covered
    - rights-hold-retention-and-restore-paths-verified-in-scope
    - release-build-contract-and-negative-tests-pass
    - unexplained-critical-unknowns-escalated-and-contained
  no_go_triggers:
    - active-secret-leak-in-telemetry-or-artifact
    - unapproved-recipient-sensitive-raw-transfer
    - confirmed-cross-tenant-disclosure
    - deletion-resurrection-on-critical-serving-path
    - unknown-ownership-of-active-high-risk-transfer
    - critical-sensor-failure-presented-as-clean
  bounded_exception:
    must-have:
      - risk-owner-and-business-owner
      - scope-and-affected-data-classes
      - compensating-restrictions
      - review-and-expiry-time
      - verification-and-closure-plan
    cannot-override-mandatory-lawful-duties: true

change_triggers:
  - new-field-endpoint-schema-or-event
  - new-mobile-web-sdk-or-session-replay-feature
  - new-ai-tool-model-provider-or-vector-corpus
  - new-cloud-account-region-or-processor
  - log-apm-tracing-or-error-payload-change
  - batch-etl-warehouse-export-or-consumer-change
  - backup-restore-or-disaster-recovery-change
  - rights-retention-label-legal-hold-or-purpose-change
  - incident-and-new-sensitive-data-discovery
  - scanner-permissions-or-health-regression

safe_metadata_store:
  allow:
    - safe-node-edge-copy-refs
    - category-and-policy-codes
    - owner-and-recipient-safe-refs
    - declared-observed-verified-status
    - source-and-schema-versions
    - method-freshness-and-evidence-ref
    - aggregate-risk-findings
  deny:
    - raw-phone-email-government-id
    - full-customer-json-or-messages
    - live-credentials-authorization-headers
    - full-signed-urls-and-db-bind-values
    - unrestricted-prompt-and-document-contents

reporting:
  show:
    - scope-version-and-as-of
    - critical-edge-verified-coverage
    - unknown-and-inaccessible-assets
    - high-risk-mismatches
    - external-copy-attestation-gaps
    - copy-governance-and-disposition-due
    - schema-drift-and-sensor-health
    - remediation-owners-and-deadlines
  never_claim: all-data-safe-without-scoped-proof
~~~

### 24.1. Không tin policy file tự thực thi

Có YAML “no raw in APM” không chứng minh middleware của release hiện tại thực sự sanitize. Cần **deployed config, egress contract tests, source logging implementation and recipient verification**. Một state RECONCILED_CURRENT phải có evidence.

### 24.2. Policy vừa hỗ trợ tự động hóa vừa chừa quyền phê duyệt

Các rule xác định **fields bắt buộc và lỗi cấu trúc**; Data Owner/Privacy/Security vẫn cần duyệt **purpose, authority, exceptions, legal holds, unknown risk acceptance**. Không biến ngưỡng số học thành quyết định pháp lý tự động.

### 24.3. Không đặt expiry chung cho mọi loại evidence

Snapshot, backup retention và external attestation có nhịp khác. Chọn **freshness contract theo rủi ro/nguồn**, với triggers khi deploy/schema/processor đổi; không mặc định data map “quá 7 ngày là sai” cho mọi tổ chức.

## 25. JSON mẫu: một edge có thể kiểm toán

Một edge nên có **metadata đủ dùng** để các công cụ query và reviewers đánh giá, nhưng không chứa raw sensitive value. Ví dụ sau là **dữ liệu giả lập**.

~~~json
{
  "flow_safe_ref": "flow-order-status-to-ai-v2",
  "node_source_ref": "src-order-service",
  "node_destination_ref": "dst-approved-ai-tool-gateway",
  "edge_type": "EXPORTS_TO",
  "data_category_codes": [
    "order-status",
    "linkable-pseudonymous-reference"
  ],
  "effective_label": "CONFIDENTIAL",
  "allowed_field_codes": [
    "order_safe_ref",
    "status_code",
    "as_of_time"
  ],
  "forbidden_field_codes": [
    "customer_full_profile",
    "raw_contact",
    "identity_document"
  ],
  "purpose_ref": "answer-authorized-order-status",
  "necessity_review_ref": "review-opaque-72",
  "actor_access_profile_ref": "assigned-support-case",
  "recipient_ref": "approved-ai-provider-tenant",
  "region_code": "approved-region-code",
  "source_schema_version": "order-v6",
  "deployed_pep_version": "tool-gateway-v3",
  "transform_code": "MINIMAL_SOURCE_PROJECTION",
  "retention_rule_ref": "approved-ai-processing-policy",
  "rights_deletion_propagation_ref": "rights-ai-reconcile-v2",
  "owner_ref": "ai-support-data-owner",
  "evidence_state": "RECONCILED_CURRENT",
  "evidence_method": "SYNTHETIC_EGRESS_TESTED",
  "last_verified_at": "2026-11-30T00:00:00Z",
  "evidence_ref": "test-result-opaque-309",
  "known_blind_spots": [
    "external-provider-backup-internals-not-independently-enumerated"
  ],
  "copy_disposition_state": "EXTERNAL_ATTESTED_WITH_RESIDUAL_UNKNOWN"
}
~~~

### 25.1. Một field có thể được giữ ở source nhưng không gửi đi

Purpose-specific projection giúp audit thấy **allowed_field_codes**. Nếu source có 60 columns nhưng tool cần 3 fields, map cần thể hiện **3 outbound fields** và không mặc định CustomerEntity truyền nguyên vì target code chỉ đọc 3.

### 25.2. JSON có cảnh báo residual

Một external provider có thể xác nhận chính sách lưu giữ nhưng không cho kiểm backup nội bộ. Data map **không nên gắn “all copies deleted”** khi evidence chỉ là attestation; giữ trạng thái residual/unknown có nguồn.

### 25.3. Đừng tạo logs từ JSON toàn record

Ví dụ JSON này là **metadata của flow**. Không thay bằng một đoạn \`customer_profile_sample\` chứa dữ liệu thật để giúp reviewer “dễ đọc”. Khi cần inspect raw content phải qua restricted workflow riêng.

## 26. SQL minh họa: tìm edges chưa đủ evidence

Một chương trình data map có thể lưu các node/edge/copy/approval/evidence ở DB riêng. Các câu SQL dưới đây là **mã giả PostgreSQL-style trên schema minh họa**; không chạy trực tiếp trên source customer PII.

### 26.1. Các bảng metadata giả định

- **map_scope_edges**: scope_ref, snapshot_version, flow_safe_ref, in_scope, criticality, owner_ref.
- **map_flow_policy**: flow_safe_ref, purpose_ref, classification_current, approved_recipient, current_policy_version.
- **map_flow_evidence**: flow_safe_ref, policy_version, deployed_version, state, freshness, method, checked_at.
- **map_copy_registry**: copy_safe_ref, parent_flow_ref, owner_ref, retention_rule_ref, hold_state, disposition_state, observed_at.
- **map_observation_health**: source_ref, sensor_version, last_success, inspection_depth, error_code.

Bảng evidence phải có **một effective row trên mỗi (flow_safe_ref, policy_version, snapshot_version)** hoặc chọn latest valid record trước aggregation để tránh duplicate JOIN rows.

### 26.2. Tìm active flows chưa có purpose/recipient/owner

~~~sql
-- Metadata-only; no personal values.
SELECT
    e.flow_safe_ref,
    e.criticality,
    e.owner_ref,
    p.purpose_ref,
    p.approved_recipient
FROM map_scope_edges AS e
LEFT JOIN map_flow_policy AS p
  ON p.flow_safe_ref = e.flow_safe_ref
 AND p.current_policy_version = :approved_policy_version
WHERE e.scope_ref = :scope_ref
  AND e.snapshot_version = :snapshot_version
  AND e.in_scope = TRUE
  AND (
      e.owner_ref IS NULL
      OR p.purpose_ref IS NULL
      OR p.approved_recipient IS DISTINCT FROM TRUE
  )
ORDER BY e.criticality DESC, e.flow_safe_ref;
~~~

Đây là **candidates for owner review**; đừng tự phán “mọi flows có null là vi phạm” nếu importer vừa thiếu metadata. Nhưng nếu luồng raw production egress đang hoạt động mà thiếu owner/recipient approval, phải **restrict/escalate**, không chờ dashboard hoàn hảo.

### 26.3. Tính verified coverage không loại UNKNOWN

~~~sql
WITH eligible AS (
    SELECT DISTINCT
        flow_safe_ref, criticality
    FROM map_scope_edges
    WHERE scope_ref = :scope_ref
      AND snapshot_version = :snapshot_version
      AND in_scope = TRUE
),
effective_evidence AS (
    -- Bảng đã bảo đảm một current evidence state/flow.
    SELECT
        flow_safe_ref, state, freshness, method
    FROM map_flow_evidence
    WHERE scope_ref = :scope_ref
      AND snapshot_version = :snapshot_version
      AND policy_version = :approved_policy_version
)
SELECT
    COUNT(*) AS eligible_edges,
    COUNT(*) FILTER (
        WHERE ev.state = 'RECONCILED_CURRENT'
          AND ev.freshness = 'CURRENT'
          AND ev.method IN (
              'SCHEMA_VALIDATED',
              'SYNTHETIC_EGRESS_TESTED',
              'FULL_SUPPORTED_CONTENT',
              'HUMAN_RESTRICTED_REVIEW'
          )
    ) AS verified_edges,
    COUNT(*) FILTER (
        WHERE ev.flow_safe_ref IS NULL
           OR ev.state = 'UNKNOWN'
           OR ev.freshness <> 'CURRENT'
    ) AS unknown_or_stale_edges,
    CASE
        WHEN COUNT(*) = 0 THEN NULL
        ELSE ROUND(
          100.0 * COUNT(*) FILTER (
            WHERE ev.state = 'RECONCILED_CURRENT'
              AND ev.freshness = 'CURRENT'
              AND ev.method IN (
                  'SCHEMA_VALIDATED',
                  'SYNTHETIC_EGRESS_TESTED',
                  'FULL_SUPPORTED_CONTENT',
                  'HUMAN_RESTRICTED_REVIEW'
              )
          ) / COUNT(*), 2
        )
    END AS verified_edge_coverage_pct
FROM eligible AS e
LEFT JOIN effective_evidence AS ev
  ON ev.flow_safe_ref = e.flow_safe_ref;
~~~

**Điều kiện quan trọng:** tập method được phép tính verified phải theo **edge verification contract**. Ví dụ schema-only test không đủ cho **PDF content, raw AI tool input hoặc legacy encrypted archive**. SQL là ví dụ aggregation và không thay kiểm **method applicability** upstream.

### 26.4. Tìm copies thiếu owner/retention/disposition

~~~sql
SELECT
    copy_safe_ref,
    parent_flow_ref,
    owner_ref,
    retention_rule_ref,
    disposition_state,
    observed_at
FROM map_copy_registry
WHERE scope_ref = :scope_ref
  AND snapshot_version = :snapshot_version
  AND (
      owner_ref IS NULL
      OR retention_rule_ref IS NULL
      OR disposition_state IN ('UNKNOWN', 'PENDING_REVIEW')
  )
ORDER BY observed_at NULLS FIRST, copy_safe_ref;
~~~

Không tự DELETE copies từ query này. Cần **hold/rights/backup dependencies** và owner approval, nhất là immutable versions hoặc restricted evidence.

### 26.5. Zero denominator và stale sensors

Nếu 0 eligible edges do registry loader gặp lỗi, query trả N/A chứ không 100%; dashboard phải kiểm **source health và scope completeness**. Nếu sensor failed nhưng old evidence vẫn RECONCILED_CURRENT thì phải **invalidate evidence freshness** phù hợp, không giữ verified vô hạn.

## 27. Pseudocode: validator cho production gate

Mã giả Python mô tả cách **đánh giá data map từ registry metadata, policy và evidence**. Không phải SDK có sẵn; các service interfaces, authorization, versions và rule thresholds cần hiện thực theo tổ chức. Đặc biệt **không đọc raw PII vào audit logger** để chứng minh mapping.

~~~python
def assess_production_data_map(release_ref, scope_ref, services):
    scope = services.scope.approved_current_snapshot(scope_ref)
    if scope is None:
        return {"decision": "NO_GO", "reason": "missing_approved_scope"}

    release = services.release.current_build(release_ref)
    if not services.scope.matches_deployed_versions(scope, release):
        return {"decision": "NO_GO", "reason": "map_release_version_drift"}

    edges = services.map_registry.unique_in_scope_edges(scope)
    copies = services.copy_registry.unique_copies_for_scope(scope)

    verified = set()
    pending = set()
    unknown = set()
    failed = set()
    critical_blockers = []
    seen = set()

    for edge in edges:
        key = edge.canonical_safe_ref
        if key in seen:
            continue
        seen.add(key)

        policy = services.policy.current_approved_for(edge, scope)
        evidence = services.evidence.current_effective_for(
            edge, scope, release
        )
        owner = services.owners.current_accountable_for(edge)
        recipient = services.recipients.current_approved_for(edge)

        if owner is None or policy is None or recipient is None:
            unknown.add(key)
            if edge.critical:
                critical_blockers.append((key, "missing_owner_purpose_recipient"))
            continue

        if evidence is None or not services.evidence.current_applicable(
            evidence, edge, policy, release
        ):
            unknown.add(key)
            if edge.critical:
                critical_blockers.append((key, "missing_current_evidence"))
            continue

        if evidence.confirms_unapproved_sensitive_egress:
            failed.add(key)
            if edge.critical:
                critical_blockers.append((key, "unapproved_sensitive_egress"))
            continue

        if evidence.state == "RECONCILED_CURRENT":
            if services.evidence.required_boundary_tests_pass(
                evidence, edge, policy
            ):
                verified.add(key)
            else:
                pending.add(key)
        elif evidence.state == "FAILED_VERIFICATION":
            failed.add(key)
            if edge.critical:
                critical_blockers.append((key, "verification_failure"))
        elif evidence.state in ("PENDING_REVIEW", "DECLARED"):
            pending.add(key)
        else:
            unknown.add(key)

    # Copy governance là metric riêng, không tự trộn vào edge V/E.
    governed_copies = 0
    for copy in copies:
        if services.copy_registry.current_owner_retention_and_disposition(
            copy, scope
        ):
            governed_copies += 1

    total_edges = len(seen)
    assert len(verified) + len(pending) + len(unknown) + len(failed) == total_edges

    def percent(a, b):
        return None if b == 0 else round(100.0 * a / b, 2)

    # Có thể có hard blocker ngoài một edge, ví dụ sensor không hoạt động.
    if services.health.critical_discovery_or_rights_sensor_broken(scope):
        critical_blockers.append(("scope", "critical_sensor_unavailable"))
    if not services.rights.current_propagation_tests_pass(scope, release):
        critical_blockers.append(("scope", "critical_rights_test_failed"))

    acceptance = services.approvals.current_bounded_risk_acceptance(
        release_ref, scope_ref
    )
    if critical_blockers:
        decision = "NO_GO"
    elif pending or unknown or failed:
        decision = "REVIEW_RISK_GAPS"
    elif not services.tests.required_business_and_privacy_tests_pass(
        release_ref, scope_ref
    ):
        decision = "NO_GO"
    else:
        decision = "READY_FOR_SIGNOFF"

    # Không dùng approval để ghi đè blocker bắt buộc/trái authority.
    return {
        "decision": decision,
        "scope_version": scope.version,
        "release_version": release.version,
        "eligible_edges": total_edges,
        "verified_edges": len(verified),
        "pending_edges": len(pending),
        "unknown_edges": len(unknown),
        "failed_edges": len(failed),
        "edge_coverage_pct": percent(len(verified), total_edges),
        "inventoried_copies": len(copies),
        "governed_copies": governed_copies,
        "copy_coverage_pct": percent(governed_copies, len(copies)),
        "critical_blocker_codes": critical_blockers,
        "risk_acceptance_ref": getattr(acceptance, "safe_ref", None),
    }
~~~

### 27.1. Validator không tự quyết định tính hợp pháp

Kết quả READY_FOR_SIGNOFF chỉ có nghĩa **đã đáp ứng rule set nội bộ trong scope**, không thay Data Owner/Privacy/Legal khi pháp luật hoặc case đặc biệt cần review. Mọi noncritical gap phải có **approved risk treatment**, không chỉ ignore.

### 27.2. Pseudocode có chỗ cần hoàn thiện khi triển khai

Cần xử lý **concurrent updates, stale policy snapshots, evidence duplicates, source rename, tenant scoping, legal hold version, idempotency và change events**. Không được dùng hàm \`getattr\` hoặc pseudo interface như chứng cứ thư viện production đã tồn tại.

### 27.3. Không tính FAILED thành UNKNOWN nếu đã biết

Một raw identity export đã được chứng minh đến external vendor là **FAILED_VERIFICATION**, không “unknown” để giảm mức nghiêm trọng. Sau fix, cần **current egress retest** trước khi chuyển verified.

### 27.4. Consistent as-of

Trong production, map registry, evidence ledger và release build cần **consistent as-of snapshot/transactional or version-fenced reads**. Nếu không, thay đổi giữa lần đọc có thể làm một edge mới không vào denominator.

## 28. Metric và dashboard production

Một dashboard data map nên nhìn vào **scope/quality/risk/ownership**, không dùng một % duy nhất để che các blind spots.

| Chỉ số | Định nghĩa gợi ý | Diễn giải/giới hạn |
| --- | --- | --- |
| Verified edge coverage | V/E | Mẫu số known eligible flows |
| Copy governance coverage | D/C | Owner + lifecycle/evidence hiện hành |
| Critical edge coverage | Verified critical / inventoried critical | Không che high risk |
| Unknown share | UNKNOWN edges / E | Missing evidence/identity |
| Failed verification share | Confirmed failed / E | Proven mismatches |
| Orphan node/flow count | Active assets không có owner/purpose | Governance gap |
| External recipient mapping | Known external edges approved / external edges | Scope đúng tenant/region |
| Classification freshness | Current classified sensitive assets / relevant inventory | Not accuracy alone |
| Source discovery health | Successful scans/connectors / planned | Không suy 0 finding khi failed |
| Schema/flow drift | New unregistered edges and fields | Change detection |
| Retention anchor completeness | Copy/record classes with trusted due rule | Different from deleted |
| Deletion propagation completeness | Verified required sinks / due sinks | Respect holds/exceptions |
| Staging/CI exposure | Unowned real sensitive copies | Test env high priority |
| AI/telemetry coverage | Inspected tool/log sink paths / known | Report methods |
| Data minimization | Approved fields removed from sinks | May affect utility |
| Time-to-map-new-flow | Discovery → current approved mapping | Onboarding efficiency |
| Age of unresolved critical gaps | Since observed without valid resolution | Escalation |
| Functional business coverage | Approved journeys pass with minimum data | Avoid deny-all gaming |

### 28.1. Ví dụ tính số

Một scope có **250 eligible unique flow edges**. **185** reconciled-current verified, **25** pending, **20** confirmed failed, **20** unknown. Tổng 185+25+20+20=250. **Verified edge coverage = 185/250 = 74%**, **pending+unknown = 45/250 = 18%**, **confirmed failure share = 20/250 = 8%**.

Copy registry có **160 copies đã inventory**, **120** có owner, current retention/hold và accepted disposition state, nên **copy governance coverage = 120/160 = 75%**. Không gọi 74% là tỷ lệ PII đã an toàn hoặc 75% là tỷ lệ data đã xóa; đó là **metadata/evidence coverage theo đơn vị được công bố**.

### 28.2. Critical vs noncritical

Giả sử 20 unknown edges gồm 2 high-risk AI/ID-document exports và 18 low-risk safe operational metrics. Không nên cho GO chỉ dựa 74% tổng hoặc chấp nhận cả 20 bằng một exception chung. Reviewer cần **severity, recipients, controls và concrete mitigation** từng loại.

### 28.3. Runtime visibility caveat

Data map có thể không biết shadow SaaS hoặc file export thủ công. Đưa **source inventory completeness, scan failures, last successful observations và unowned/unsupported assets** vào dashboard để tránh “green map” khi scanner bị tắt.

## 29. Monitoring thay đổi và control drift

Map một lần trước launch chưa đủ nếu hệ thống tiếp tục ra feature. Cần nối pipeline thay đổi với **schema/asset/flow discovery**, review và evidence invalidation.

### 29.1. Trigger từ CI/CD

- New request/response field ở **REST/GraphQL/gRPC**.
- New message topic, key/header schema, DLQ policy.
- New exported CSV/PDF, BI dataset, ETL job/CDC connector.
- New sensitive field trong DB column hoặc nested JSON path.
- New log/tracing instrumentation, crash SDK và telemetry fields.
- New third-party SDK/app integration.
- New AI tool/memory/vector index/provider fallback.
- New cloud account, bucket, replica, snapshot.
- Purpose/retention/hold/rights change.
- Removal of API/worker không đồng nghĩa mọi backup đã mất.

### 29.2. Mẫu pipeline

~~~mermaid
flowchart TD
    CHANGE[Code schema IaC vendor or policy change] --> DIFF[Discover graph impact]
    DIFF --> CLASS[Reevaluate categories and purpose]
    CLASS --> MAP[Update nodes edges and copies]
    MAP --> TEST[Run positive and negative boundary tests]
    TEST --> VERIFY{Critical controls current?}
    VERIFY -->|Yes| REVIEW[Owners approve changed scope]
    VERIFY -->|No| BLOCK[Block release or contain path]
    REVIEW --> DEPLOY[Deploy or cutover]
    DEPLOY --> OBSERVE[Runtime and source inventory reconciliation]
    OBSERVE --> DRIFT{New unmapped assets or edges?}
    DRIFT -->|Yes| GAP[Create gap and owner escalation]
    DRIFT -->|No| FRESH[Refresh verified evidence]
    GAP --> CLASS
~~~

### 29.3. Invalidating evidence on drift

Nếu egress test dùng serializer v1 nhưng deployed v2 có new field, evidence không còn current. Không được giữ Verified từ test cũ vô hạn; recheck **source schema/PEP build, policy version và actual recipient**.

### 29.4. Changes ngoài CI/CD

Một admin bật SDK autocapture trong SaaS console hoặc analyst tạo manual CSV export có thể không qua Git. Cần **external config reviews, audit discovery và human process checks**, không chỉ static code scanning.

## 30. Incident response khi data map phát hiện luồng mới không được duyệt

Một unknown edge không tự là breach, nhưng **confirmed raw transfer** sang unapproved actor hoặc active credentials leak cần triage nhanh.

### 30.1. Runbook

1. Xác nhận **source/category/field class, actor, action, recipient/tenant/region, actual transfer method**.
2. Xác minh evidence, **phân biệt suspected vs confirmed**, không đưa full sensitive values vào ticket.
3. **Contain**: block endpoint/vendor export, disable autocollection, restrict account/credentials.
4. Với secrets, đánh giá **revoke/rotate/usage abuse** theo incident process.
5. **Map copies**: logs, APM, Kafka/DLQ, BI, AI provider, CI, SaaS, backups và browser cache.
6. Đánh giá **current authority, retention, scoped legal hold, data subject rights** với owners.
7. Fix **source-side projection/authorization/field allowlist**, không chỉ UI mask.
8. Test **happy/error/retry/fallback/restore paths** với synthetic fixtures.
9. Theo dõi external request/attestation và unverified copies, tránh claim global deletion.
10. Cập nhật map/evidence/current risk report và triggers cho regression detection.

### 30.2. Không dùng data map làm incident dump

Map chỉ cần **safe refs, category, source/sink, impact, evidence refs và status**. Nếu case bắt buộc giữ raw forensic evidence, lưu trong **restricted case store** theo scope/authority; không nhúng credential hay ID scan vào wiki/screenshot.

### 30.3. Reconciliation sau incident

Nếu endpoint mới bị tắt, graph có thể vẫn cần lưu **historical flow** với status RETIRED và liên kết residual copies. Không xóa node khỏi map ngay vì runtime traffic hiện không còn; như vậy sẽ làm mất khả năng theo dõi retention/deletion.

## 31. Map versioning, audit trail và reproducibility

Một reviewer cần tái hiện được **tại sao tại thời điểm release người quản trị tin rằng dữ liệu chỉ đi những đường được phép**.

### 31.1. Version dimensions

- Scope snapshot/version.
- Data catalog/classification version.
- Code build, API/event schema version.
- Source data source/asset IDs và lineage aliases.
- Policy purpose/retention/rights version.
- Scanner/instrumentation method/version.
- Vendor account/region/terms version.
- Reviewer approval/evidence timestamp.

### 31.2. Signed/controlled evidence không phải raw samples

Có thể giữ **versioned schema snapshots, safe counts, signed deployment refs, test results, approval records và scanner status**. Nếu dùng hashes cho matching, tránh unkeyed low-entropy PII hashes lưu công khai, vì có thể dictionary/reidentification.

### 31.3. Không để rename làm mất lineage

Một topic tên v1 được đổi thành v2 cần **semantic source-to-copy migration** thay tạo hai records không liên hệ. Ngược lại một route v2 có new recipient khác không được gộp vào v1 chỉ để giảm mẫu số.

### 31.4. Audit của map cũng phải có retention

Map có thể tiết lộ kiến trúc bảo mật và processing of personal data, nên reviewer access/audit và recordkeeping retention cần policy. Không lưu bản đồ đầy đủ trên public repository nếu nó chứa secret-store locations hoặc sensitive recipient details vượt quyền.

## 32. Quy trình kiểm tra data map trước khi phát hành

Một production checklist có giá trị khi nó dẫn đến **thao tác kiểm chứng và quyết định**, không chỉ các dấu tick.

### 32.1. Pha A — Inventory and classify

1. Chốt service/release/environment/tenant/region scope.
2. Lấy **deployed schema, IaC/CMDB/cloud resource inventory** đã được phép.
3. Lập danh sách **business entrypoints, actors, source data classes**.
4. Gắn owner/classification/labels cho field/record class/attachments.
5. Xác định **source-of-truth, derived stores, transient stores và backup/DR**.
6. Khảo sát **third-party SaaS, AI, analytics, logging, CI/test**.
7. Ghi **UNKNOWN/unsupported/inaccessible** có reason và owner.
8. Đóng snapshot với scope/version/as-of và expected source counts.

### 32.2. Pha B — Connect and justify flows

1. Nối **source → process → transform → sink** thành canonical edges.
2. Mỗi edge ghi **category, purpose, necessity, actor/tenant/action và recipient**.
3. Định nghĩa **approved raw, masked, omitted, tokenized, aggregated** representations.
4. Đối chiếu các **field/recipient allowlists** với deployed code/schema/SDK settings.
5. Tách **copy path** cho logs, messages/DLQ, cache/search, AI, vendor và DR.
6. Map **retention anchor, hold, rights/deletion/correction propagation**.
7. So khớp **declared vs discovered vs observed**; điều tra mismatch.
8. Kiểm linkability/derived sensitive outputs không bị gắn PUBLIC tùy tiện.

### 32.3. Pha C — Validate current controls

1. Chạy **positive business tests** cho user journeys được phép.
2. Chạy **negative privacy/security tests** cho unneeded fields/unauthorized roles.
3. Kiểm exact serialized bytes tại **HTTP, Kafka, export, AI tool, logging egress**.
4. Thử **error paths, retry, fallback, old client, restore và replay**.
5. Đối chiếu owner/current policies với version runtime.
6. Kiểm **sensor health, content inspection depth, scan coverage và freshness**.
7. Triage high-risk critical gaps; contain trước release nếu cần.
8. Ghi evidence refs (không raw PII) và reviewer sign-off.

### 32.4. Pha D — Maintain and hand off

1. Publish/lock **release-specific map snapshot** và decision log.
2. Chuyển ownership cho SRE/Data Steward/Business Owner.
3. Set **schema/SDK/vendor/AI/config change triggers**.
4. Monitor observed flows và alert new edges, new categories, unknown copies.
5. Reassess **disposition due/retention/hold, deletion propagation**.
6. Update flow/asset aliases khi rename/migration; giữ historical lineage.
7. Review expired exceptions; revoke temporary credentials/shares.
8. Báo gaps đang mở và evidence age; không để map chỉ tồn tại trong slide đã publish.

### 32.5. Tiêu chuẩn thực dụng cho readiness

Mỗi critical flow cần **owner, data class, purpose, recipient, transform, runtime verification, current security/lifecycle controls và risk status**. Những đường chưa thể quan sát cần **bounded alternative evidence/mitigation**, không xem màu xanh mặc định.

## 33. Ma trận kiểm thử data map production (120 tình huống)

Các tests sử dụng **synthetic data, mock vendor/AI, test tenant và metadata snapshots** theo authority được duyệt. Không đưa thông tin khách hàng thật hoặc live credentials vào CI để kiểm leakage. Mỗi case có thể tạo một **evidence ref, expected state, relevant edge, owner và test-version**.

| ID | Kịch bản | Kết quả mong đợi |
| --- | --- | --- |
| T001 | Có sơ đồ Web → API → DB nhưng không có logs | Chưa đủ data map production |
| T002 | Map chỉ có asset inventory, không flow edges | Missing lineage/process mapping |
| T003 | Flow có source nhưng không destination | UNKNOWN và owner review |
| T004 | Flow không có accountable owner | Coverage gap, critical gate đánh giá |
| T005 | Flow có owner nhưng không purpose | Not ready |
| T006 | Purpose có nhưng thiếu field necessity | Review minimization |
| T007 | Actor/tenant không xác thực | Authorization mapping fail |
| T008 | Recipient = “cloud” không exact tenant/region | Recipient UNKNOWN |
| T009 | External SaaS đã approved đúng account/region | Positive recipient mapping |
| T010 | Copy ref dùng email thật | Metadata minimization fail |
| T011 | Canonical ID dùng opaque scoped ref | Positive graph identity |
| T012 | Đổi tên API route nhưng cùng semantic edge | Alias/lineage preservation |
| T013 | API v2 gửi thêm field sang vendor | New edge/contract review |
| T014 | New GraphQL resolver không có trong map | Schema drift finding |
| T015 | GraphQL alias trả raw identity field | Boundary violation |
| T016 | gRPC unknown protobuf field đi tới logs | Schema review |
| T017 | JSONB nested field chưa phân loại | UNKNOWN classification |
| T018 | Schema label PUBLIC từ client | Ignore untrusted label |
| T019 | Dữ liệu mixed-class bị gắn toàn INTERNAL | Effective label review |
| T020 | Copy chứa KYC scan ở object store | Restricted category + lifecycle |
| T021 | File PDF overlay đen nhưng text layer raw | Redaction/test fail |
| T022 | Excel hidden sheet chứa contact info | Inspection gap/finding |
| T023 | Image có EXIF GPS | Metadata category finding |
| T024 | ZIP encrypted không inspect được | UNKNOWN, not clean |
| T025 | Scanner 403 trên bucket | Inaccessible, not zero risk |
| T026 | Scanner report 0 findings sau mất quyền | Sensor health fail |
| T027 | Owner manually exclude unscannable vendor | Governed exclusion required |
| T028 | Backend DTO chỉ có approved status fields | Positive minimal API path |
| T029 | UI masked nhưng JSON có raw phone | Failed egress verification |
| T030 | CSS hides raw DOM field | Actual browser disclosure remains |
| T031 | App exception ghi raw request | Log sink edge failed |
| T032 | Collector redacts sau raw app egress | Source boundary still exposed |
| T033 | Safe route/status/latency telemetry | Positive minimal log edge |
| T034 | SQL trace chứa bind token | Credential/privacy incident assessment |
| T035 | Metrics label chứa customer email | Sensitive telemetry finding |
| T036 | Trace baggage mang bearer token | Sensitive propagation finding |
| T037 | Kafka topic có full CustomerEntity | Overcollection/recipient review |
| T038 | Kafka key chứa raw email | Map key data too |
| T039 | Kafka header chứa Authorization | Leak/incident handling |
| T040 | Status-only event có safe ref/version | Positive message contract |
| T041 | Retry DLQ lưu full old payload | Independent copy node |
| T042 | Broker tombstone nhưng consumer state còn | Residual copy pending |
| T043 | CDC old upsert tới sau delete | No resurrection expected |
| T044 | Target tenant B nhận source tenant A | Cross-tenant blocker |
| T045 | Redis key chứa raw email | Linkable cache metadata finding |
| T046 | Search snippet raw identity field | Search egress violation |
| T047 | Warehouse analytics giữ toàn profile không purpose | Necessity review |
| T048 | BI dashboard ẩn PII nhưng CSV raw | Export edge failure |
| T049 | Dashboard aggregate group size 1 | Inference risk |
| T050 | Hashed email gắn anonymous không review | Linkability finding |
| T051 | RAG chunk chứa support ticket PII | Derived/source lineage classification |
| T052 | Embedding metadata có email | Sensitive vector mapping |
| T053 | AI tool trả CustomerEntity cho order status | Source projection failure |
| T054 | AI trả đáp án sạch nhưng prompt raw | Provider input failed |
| T055 | AI provider fallback sang unapproved tenant | Block/recipient review |
| T056 | Provider no-training claim = no retention | Unsupported inference |
| T057 | AI tool gửi only status/approved next action | Positive scoped tool edge |
| T058 | Model trace chứa full prompt | Separate telemetry copy node |
| T059 | SDK session replay thu input thanh toán | Autocapture mapping failure |
| T060 | Mobile app thu precise GPS không purpose | Purpose/minimization review |
| T061 | Browser offline cache có raw old response | Residual copy node |
| T062 | CI artifact chứa screenshot support thật | Test data exposure |
| T063 | Synthetic fixtures có proven fake values | Positive test dataset classification |
| T064 | Gitignore bỏ file nhưng history/LFS chứa data | Historical copy remains |
| T065 | Xóa Docker container nhưng volume còn | Copy disposition incomplete |
| T066 | Vendor CSV import đã nhận HTTP 202 | ACK not verified deletion |
| T067 | SaaS tenant mới chỉ thêm qua admin console | Non-CI discovery required |
| T068 | Vendor onward subprocessor không có trong map | Recipient/contract review |
| T069 | New cloud region chứa replica | Region/backup node update |
| T070 | Cloud backup object version chưa inventory | Copy governance gap |
| T071 | DB current row deleted, DR snapshot retains | Restore lifecycle still applies |
| T072 | DR restore reintroduces deleted subject | Rights gate fail |
| T073 | DR restore checks current deletion/holds/ACL | Positive restore validation |
| T074 | Valid invoice legal hold preserves scoped evidence | Restricted preservation |
| T075 | Hold một invoice làm mở toàn customer profile | Hold scope fail |
| T076 | Hold release nhưng old export remains active | Current policy reevaluation |
| T077 | Target loaded_at reset original retention anchor | Lifecycle error |
| T078 | Restore resurrects revoked access token | Security blocker |
| T079 | Delete 204 coi là all copies erased | Invalid global claim |
| T080 | Provider attests only current primary copy | Residual UNKNOWN |
| T081 | Source-to-copy graph không có retention owner | Copy governance gap |
| T082 | Orphan staging temp table sau failed migration | Orphan-copy alert |
| T083 | Multipart uploads chưa dọn | Version/copy discovery |
| T084 | Object TTL configured nhưng cleanup job failed | Runtime readback required |
| T085 | Developer có quyền đọc map chứa raw identifiers | Metadata privacy failure |
| T086 | Opaque refs+RBAC+map access audit | Positive metadata security |
| T087 | Flow được vẽ nhưng chưa deployed | DECLARED, not observed |
| T088 | Flow observed nhưng không declared | New discovered edge |
| T089 | Current flow no traffic because quarterly job | Test/declared dormant path |
| T090 | Old owner left team | Owner transfer required |
| T091 | Last-reviewed date mới nhưng evidence old | Stale evidence |
| T092 | Release version khác source schema map | Drift, revalidation |
| T093 | Data map tháng trước không ghi new SDK | Not current |
| T094 | Scanner chỉ metadata nhưng nói full content | Incorrect inspection depth |
| T095 | Synthetic egress test kiểm actual JSON bytes | Positive scope evidence |
| T096 | Only happy path tested; error leaks PII | Not verified effective |
| T097 | New request field parser silently drops, logger captures | Source ingress still risky |
| T098 | Invalid status code returns raw customer data | Error-path blocker |
| T099 | Data map E=250, V=185 | Verified edge coverage 74% |
| T100 | E=250, P=25, F=20, U=20 | Partition sums to 250 |
| T101 | C=160, D=120 governed copies | Copy governance coverage 75% |
| T102 | E=0 due connector failure | N/A + source health alert |
| T103 | E=0 approved scope truly no flows | N/A, no 100% claim |
| T104 | Duplicate edge from two discovery tools | Canonical dedup |
| T105 | Source rename creates duplicate flow | Alias migration |
| T106 | Edge declared multiple purposes but one unapproved | Purpose-specific review |
| T107 | Same source, different actor/recipient | Distinct policy paths |
| T108 | Critical high-risk flow UNKNOWN amid high total coverage | Critical gate/blocker |
| T109 | Known confirmed raw export marked UNKNOWN | Evidence integrity fail |
| T110 | Risk exception no owner/expiry | Reject exception |
| T111 | Approved bounded low-risk gap with restrictions | Reviewer may treat conditionally |
| T112 | No Data Owner/Privacy sign-off for critical categories | Governance gap |
| T113 | Security scanner scans employee private folder without authority | Unauthorized scan |
| T114 | Audit row stores full PII sample | Evidence minimization fail |
| T115 | Data map uses old policy after consent withdrawal | Current rights review |
| T116 | Deletion ledger propagated to search and vector | Positive lifecycle edge |
| T117 | Copy count decreased because scanner lost access | No risk-reduction claim |
| T118 | Newly onboarded cloud account causes coverage drop | Annotate cohort/scope change |
| T119 | Incident disables API, but historic vendor copy remains | Retain historical edge/residual |
| T120 | CI gate, owner sign-off, risk register and live checks all pass | Scoped production readiness |

### 33.1. Tập kiểm thử cần data giả có ground truth

Fixtures gồm **hai tenant, contact/ID secrets giả, order-status event, Kafka headers/DLQ, log errors, synthetic PDFs có hidden layer, S3-style object version, AI tool mock, vector metadata, revoked user và legal hold**. Không dùng live production credential, customer document hoặc support screenshot thật trong CI.

### 33.2. Kiểm thử phải tạo evidence map

Mỗi case nên liên kết tới **flow_safe_ref, expected field/copy class, actor/access profile, test version, policy version, applied method, observed result, owner và time**. Một test PASSED không có source/sink/version cụ thể khó dùng cho production sign-off.

### 33.3. Các lớp kiểm chứng

- **Graph structure:** known assets có owners, critical edges có endpoints.
- **Purpose/access:** authority and field necessity per recipient.
- **Data quality/classification:** category/label/derived classification.
- **Security/egress:** raw sensitive values không tới disallowed sinks.
- **Lifecycle:** rights/retention/holds/copies/disposition.
- **Observability:** scanner health, sampling, unknowns, stale evidence.
- **Governance:** exceptions, approvals, change-trigger updates.
- **Business:** legitimate authorized workflows hoạt động đúng.

### 33.4. Đừng suy thành “100% an toàn”

120 test cases tạo reference coverage cho các failure patterns phổ biến; real production có **custom vendors, unsupported files, dormant paths, new releases và human exports**. Báo **scope, method, population, test limitations và residual unknowns**.

## 34. Case study: data map cho hệ thống đơn hàng trước Go-Live

### 34.1. Bối cảnh

Một nền tảng bán hàng chuẩn bị phát hành phiên bản mới sử dụng **Spring Boot Order API, PostgreSQL, Redis, Kafka, object storage, search, APM/SIEM, billing, carrier SaaS và AI support**. Danh mục từ team kiến trúc có 5 boxes: frontend, API, DB, Kafka, cloud. Release manager thấy có sơ đồ và muốn tick “Đã có data map”.

Data steward kiểm tra và phát hiện:
- Form nhận **contact phone và delivery address**, đúng task giao hàng.
- REST DTO response trả **raw phone** cho client support vốn chỉ cần masked suffix.
- Kafka ShipmentStatusChanged phát **CustomerEntity** thay status-only event.
- Error handler ghi **full request body** tới observability vendor.
- AI tool nhận **raw customer profile** mặc dù chỉ trả order status.
- CSV export từ BI chứa address/phone, vendor report không có field contract.
- CI dùng một production screenshot từ ticket hỗ trợ.
- Backups có noncurrent object versions ngoài tài liệu.
- Delete/restrict ledger chưa được thử khi Kafka replay và restore.
- Dữ liệu invoice có valid hold, cần preserve restricted chứ không xóa tràn.

### 34.2. Graph phát hiện sau inventory

~~~mermaid
flowchart LR
    WEB[Customer form] --> API[Order API]
    API --> DB[(Order and customer DB)]
    API --> LOG[(APM and SIEM)]
    DB --> KAFKA[(Status topic and DLQ)]
    DB --> UI[Support DTO]
    DB --> EXPORT[BI CSV export]
    DB --> AI[AI tool adapter]
    DB --> BACKUP[(DR snapshot and versions)]
    KAFKA --> CONSUMER[Shipment consumer]
    EXPORT --> VENDOR[Reporting vendor]
    AI --> PROVIDER[AI provider]
    UI --> STAFF[Assigned support agents]
    BACKUP --> RESTORE[Restore workflow]
    RESTORE --> RIGHTS[Current rights deletion hold ledger]
    LOG --> MAP[Data map and evidence]
    VENDOR --> MAP
    PROVIDER --> MAP
    CONSUMER --> MAP
    STAFF --> MAP
    RIGHTS --> MAP
    MAP --> REVIEW[Go no-go and remediation owners]
~~~

### 34.3. Mẫu edge review

| Edge | Data category | Purpose/recipient | Kết quả |
| --- | --- | --- | --- |
| Web → Order API | Delivery contact/address | Active order | Approved minimum |
| Order API → APM | Raw request body | Diagnostic vendor | Confirmed failure |
| DB → Kafka | Full CustomerEntity | Status consumers | Overcollection |
| DB → Support UI | Full phone | Assigned support | Masking boundary failure |
| DB → AI tool | Full profile | Order status model | Unapproved field transfer |
| BI → report vendor | Raw contact CSV | Reporting | Pending purpose/export review |
| DB → DR | Restricted snapshot | Recovery | Known but versions/lifecycle incomplete |
| Invoice → restricted store | Hold-related evidence | Dispute case | Authorized preservation |
| CI artifact → runner | Real screenshot | Testing | Misplaced sensitive copy |

### 34.4. Đọc KPI đúng

Scope ban đầu có 250 eligible flow edges, trong đó **185 current-verified, 25 pending, 20 confirmed failed và 20 UNKNOWN**. Edge coverage **74%** là thông tin hữu ích, nhưng những raw **APM, AI, carrier/export** failures có thể khiến production release **NO_GO** dù có nhiều flows low-risk đạt.

Trong 160 copies, 120 có owner/retention/disposition current: **75% copy governance coverage**. Những copies vendor và noncurrent backup chưa kiểm không bị biến thành “không tồn tại”.

### 34.5. Remediation theo gate

1. Thay **Support API DTO** bằng masked view trước client serialization.
2. Kafka producer dùng **orderSafeRef/status/sourceVersion**, bỏ full entity.
3. Structured logs tại source; không full request/SQL bind/secret.
4. AI tool chỉ đưa status/minimum scoped facts cho approved model tenant.
5. Rà soát BI export và recipient field/retention contract.
6. Thay CI screenshot bằng synthetic fixture, xử lý historical artifact.
7. Inventory backup chains/object versions/region; test restore current rights.
8. Hold giữ invoice evidence đúng scope với restricted access.
9. Rerun **negative egress tests** trên current deployed build.
10. Đánh dấu **VERIFIED, PENDING, FAILED, UNKNOWN** theo từng edge/copy.
11. Review Data Owner/Security/Privacy, sửa map/policy và quyết định release theo critical gaps.

### 34.6. Báo cáo sau khi sửa

“Đã mở rộng data map từ five-box topology sang source–sink/copy graph và xác định các luồng APM, Kafka, AI, vendor exports, CI cùng backup. Các API/event/log egress được sửa và kiểm tại đúng boundary trên release candidate; một số external copies cần attestation và lifecycle follow-up. Đối với critical transfer paths, các failed/unknown cases còn mở được nêu riêng trong decision log. Không tuyên bố mọi dữ liệu toàn doanh nghiệp đã được phát hiện hoặc xóa.”

### 34.7. Học từ case study

Một data map không nhất thiết phải có nhiều hình; nó phải cho phép **truy từ dữ liệu tới tác vụ, người nhận, bản sao và biện pháp**, đồng thời **chỉ ra chỗ chưa biết**. “Có diagram” không tương đương “đủ bằng chứng để GO”.

## 35. Bài tập thực hành: chứng minh “đã có data map”

### 35.1. Bối cảnh

Một learning platform chuẩn bị đưa phiên bản Spring Boot mới vào production. Hệ thống gồm **identity/student profile, enrollment và progress, billing/invoice, support chats/screenshots, Kafka/DLQ, CDC, analytics/BI, AI tutor/RAG, CI/test, SaaS processors, PostgreSQL, Redis, search, object storage và DR backups**.

Tài liệu kiến trúc mới ghi “Web → Backend → Database → Kafka → Cloud”. Đội ngũ đã inventory **250 eligible unique flow edges**: **185 verified current, 25 pending, 20 confirmed failed, 20 UNKNOWN**. Copy registry có **160 copies**, trong đó **120 governed** với owner, retention/hold và current handling evidence.

Trong khi review xuất hiện các findings:

- HTTP error logger gửi raw student email tới external APM.
- AI Tutor tool nhận **StudentEntity** dù chỉ cần course progress.
- Kafka event có full profile trong body/headers.
- Một CI artifact chứa screenshot support với ID thật.
- Invoice dispute đang có **valid scoped legal hold**.
- Một deletion/restriction event đến trong quá trình reindex search/vector.
- CRM SaaS trả ACK cho yêu cầu disposition nhưng chưa xác minh backup copies.
- SDK analytics mới bật autocapture device ID.
- Một encrypted ZIP archive bị mất quyền inspect.
- Rollback từ old backup có nguy cơ phục hồi user đã xóa.

### 35.2. Nhiệm vụ học viên

1. Chỉ ra **ít nhất 8 thiếu sót** của five-box architecture khi dùng thay data map.
2. Định nghĩa scope snapshot cho **release, environment, region/tenant, time window**.
3. Liệt kê source/processing/storage/derived/transit/telemetry/external/backup/test nodes.
4. Tạo **20 flow edges** có hướng và edge type rõ ràng.
5. Xác định source of truth của student, enrollment, invoice và deletion rights.
6. Tách **asset identity** khỏi copy instance/snapshot identity.
7. Đặt canonical safe refs cho nodes/edges/copies, không chứa raw student email.
8. Gắn category/label cho contact, ID evidence, secrets, free text, embeddings.
9. Xác định effective sensitivity của mixed-class object bucket.
10. Ghi purpose/necessity/actor/action/recipient cho từng critical data flow.
11. Đề xuất **field allowlist** cho enrollment event và AI Tutor tool.
12. Nêu nơi phải mask/omit, và nơi raw processing có thể cần scoped authority.
13. Map Kafka key/header/DLQ, retries và CDC tombstone.
14. Map logs/APM/traces và kiểm source-side sanitization.
15. Map BI CSV/PDF exports và recipient-specific fields.
16. Map mobile SDK/autocapture và vendor tenant/region.
17. Map source→AI tool→provider, prompt trace, RAG chunk và vector store.
18. Map CI artifacts và chứng minh dữ liệu test synthetic.
19. Tạo copy registry bao gồm backup chains và object noncurrent versions.
20. Gắn original retention anchor/hold/rights policy cho records/copies.
21. Phân biệt **DECLARED, DISCOVERED, OBSERVED, RECONCILED_CURRENT, UNKNOWN**.
22. Xử lý encrypted ZIP thiếu quyền: không tự gọi sạch.
23. Tính verified edge coverage **V/E**.
24. Tính copy governance coverage **D/C**.
25. Tính pending+unknown và failed shares.
26. Viết negative test cho raw email trong APM/error path.
27. Viết negative test cho raw StudentEntity trong AI serialized request.
28. Viết positive tests cho enrollment/AI tutor được phép sau minimization.
29. Thiết kế restore test chống resurrection của erased student.
30. Viết GO/NO-GO note nêu evidence refs, gaps, owner và approved mitigations.

### 35.3. Deliverables mô phỏng

Bài làm nên có **asset registry, flow-edge registry, copy registry, evidence manifest**, một data-flow diagram, bảng findings và decision note. Những artifacts này sử dụng **safe metadata/synthetic examples**, không đưa customer PII thật hoặc live credentials vào hồ sơ.

### 35.4. Rubric

| Trục | Mức đạt |
| --- | --- |
| Scope | Có exact service/release, tenant/region, exclusions, as-of |
| Completeness | Có input, internal use, AI, logs, SaaS, backups, CI |
| Provenance | Stable IDs, source/derived lineage, schema versions |
| Purpose | Field necessity, actor/action, approved recipients |
| Classification | Effective categories/labels, UNKNOWN visible |
| Lifecycle | Holds, retention, deletion, restore/rollback |
| Security | Source sanitization, authz, copy restrictions |
| Evidence | Current method/depth, actual boundary tests |
| KPIs | Correct denominator, no double count/zero-as-100 |
| Decision | Critical GO/NO-GO and owner responsibilities |

## 36. Đáp án định hướng

### 36.1. Bản đồ tối thiểu đạt yêu cầu

Một map phù hợp sẽ có **student profile service → enrollment → Kafka → consumers → analytics**, **enrollment → AI tool scoped projection → provider**, **API error handler → APM vendor**, **primary DB → snapshots/object versions → DR restore**, **support → screenshots → CI artifact**, **billing → restricted legal evidence**, **search/vector → rights/deletion ledger** và các flows tới SaaS/CSV/notifications.

Không bắt buộc hình phải đẹp, nhưng phải **query được graph** để trả lời từ category sensitive tới source, destination, processor, copy, owner, purpose và lifecycle.

### 36.2. Purpose, category và minimization

Enrollment cần **student safe ref/course ref/entitlement state**, không mặc định cần full birthdate, ID scan hoặc support transcript. AI Tutor cần **authorized course progress**, không full StudentEntity. Support có thể xem masked contact; raw reveal phải có **task-scoped grant**. Billing invoice dưới hold giữ đúng evidence trong **restricted store**; không mở quyền tiếp thị hoặc AI vì record còn tồn tại.

### 36.3. Giải trình copy và rights

Đối với Kafka: map **topic, producer, consumer groups, key/header/body, DLQ/retry và retained state**. Đối với AI: map **prompt/tool input, provider tenant, region, traces, vector chunks/memory và retention**. Đối với DR: map **snapshot chain, key/region/permission, restore target và current deletion ledger**.

Một encrypted ZIP thiếu inspector là **UNKNOWN_CONTENT** cần owner và restricted review. CRM ACK chỉ xác nhận một bước workflow; có thể tiếp tục **PENDING_EXTERNAL/UNKNOWN_RESIDUAL**.

### 36.4. Kết quả metric

Từ 250 eligible edges, 185 verified: **185/250 = 74%**. Pending + UNKNOWN là **(25+20)/250 = 18%**. Confirmed failures là **20/250 = 8%**. Copy governance = **120/160 = 75%**. Đơn vị là **known edges/copies**, không phải tỷ lệ dữ liệu cá nhân đã được xóa hoặc mức tuân thủ toàn công ty.

### 36.5. Test và quyết định release

Với APM: gửi **synthetic email marker** qua success/error flows, kiểm **actual application→APM serialized event**, không chỉ dashboard sau ingest. Với AI: mock provider/approved test account, assert input chỉ gồm **course status/progress fields** và không có raw entity ở request/trace/fallback. Positive tests đảm bảo enrollment và tutor vẫn phục vụ đúng user.

Raw PII tới external APM, unauthorized AI oversharing và CI real screenshot cần **containment, scope review, fix-at-source, test current build**. Release **không nên được tự động GO** vì aggregate 74%; critical severity/owners quyết định NO_GO hoặc risk treatment theo authority. Sign-off liệt kê **remaining FAILED/PENDING/UNKNOWN, copy residuals và next review**.

### 36.6. Bài học

**Data map là nền để đặt đúng câu hỏi và hành động**, không phải bằng chứng tự thân. Một flow có đủ metadata nhưng không test sink không giống **reconciled-current**; một deletion request có policy nhưng thiếu restore path chưa bảo đảm chống resurrection.

## 37. Những hiểu lầm và anti-pattern của data map production

| Hiểu lầm | Vì sao sai | Điều cần làm |
| --- | --- | --- |
| “Có sơ đồ API→DB là xong.” | Thiếu data categories, sinks, copies | Source-to-recipient graph |
| “Chỉ inventory bảng.” | Không thấy logs, AI, SaaS | Nodes và edges liên thông |
| “CMDB là data map.” | Thiếu contents/purpose | Nối catalog/lineage |
| “Một mũi tên đủ.” | Không biết field, actor, recipient | Typed edge contract |
| “Source label áp cho mọi copy.” | Purpose/access/region khác | Effective label theo context |
| “Có GDPR/privacy policy chung đủ.” | Không chứng minh field necessity | Purpose-specific approval |
| “Role có SELECT là được export.” | Permission khác authority | Recipient review |
| “Full Kafka entity an toàn vì TLS.” | Thừa fields/consumers | Minimal producer schema |
| “UI che thì API cũng che.” | Raw JSON/DOM có thể còn | Boundary test |
| “APM chỉ là vận hành.” | Collector có PII copy | Map telemetry |
| “Collector redact là source sạch.” | Raw đã rời source | Source-side sanitization |
| “Metric tags không thể nhạy.” | Email/ID có thể linkable | Label allowlist |
| “AI reply không chứa PII là đủ.” | Prompt/tool đã gửi raw | Pre-provider projection |
| “Embedding tự vô danh.” | Source-derived/linkable | Lineage/classification |
| “Không train là không lưu.” | Provider logs/cache khác training | Exact features/terms |
| “SaaS region một nơi đại diện tất cả.” | Backup/support/subprocessor khác | Exact recipient map |
| “Backup mã hóa nghĩa dữ liệu không nhạy.” | Key-holder đọc raw | Raw classification and IAM |
| “Object current xóa là mọi version xóa.” | Noncurrent/replica còn | Version-aware copy registry |
| “PDF tô đen là redact thật.” | Text layer/metadata còn | Extract/byte verification |
| “CI/test không cần map.” | Artifacts có thể dùng data thật | Test copy inventory |
| “Tên synthetic.csv là data giả.” | Có thể production dump | Provenance validation |
| “No findings nghĩa clean.” | Sensor có thể hỏng | Health and UNKNOWN |
| “Encrypted ZIP không scan được nghĩa sạch.” | No evidence | Restricted review |
| “Map sửa hôm nay nghĩa current.” | Evidence build cũ | Version/freshness checks |
| “Không có traffic nghĩa flow mất.” | Dormant jobs, fallback | Declared+test |
| “Unknown owner có thể exclude.” | Che lỗ hổng | Governed review |
| “Đếm endpoints là đếm edges.” | Một endpoint nhiều sinks | Canonical edge unit |
| “100% declared là verified.” | Deployment/test khác | Evidence tiers |
| “Zero denominator là 100%.” | Rỗng có thể do sensor lỗi | N/A + source health |
| “Coverage cao thì GO.” | Một raw KYC export đủ nghiêm trọng | Critical gate |
| “Risk acceptance bỏ mọi luật.” | Mandatory duties khác | Authority-based decision |
| “Vendor ACK là global deletion.” | Backups chưa kiểm | Scoped evidence |
| “Delete 204 xóa hết copies.” | History/AI/backups còn | Copy graph and readback |
| “Rollback từ snapshot cũ an toàn.” | Rights/labels/tokens stale | Recheck current ledger |
| “Hold nghĩa được dùng cho AI.” | Preservation khác reuse | Restricted hold purpose |
| “Chỉ cần cập nhật hằng năm.” | Deploy/SDK/provider đổi | Change triggers |
| “Xóa retired edge khỏi map.” | Historical residuals còn | Retired lineage status |
| “Map nên có full raw record để audit.” | Biến map thành PII lake | Safe metadata refs |
| “One tool sẽ khám phá mọi shadow export.” | Scan scopes/methods giới hạn | Multi-source reconciliation |
| “Copy count giảm là risk giảm.” | Có thể mất connector | Sensor health and cohorts |
| “Test pass là mọi environment safe.” | Scope/build khác | Scoped claims |
| “Owner là tên một team chung.” | Không có accountability | Assigned role/case owner |
| “Dữ liệu phải giữ theo hold nên không cần retention map.” | Hold cần review/release | Scoped governance |
| “Một version map dùng mãi.” | Field/recipient/purpose đổi | Versioned snapshots |
| “Không có raw email thì derived data PUBLIC.” | Reidentification possible | Contextual review |
| “Có data map thì không cần authorization test.” | Map ghi intent, không enforce | Runtime security proof |
| “Release hoàn tất thì map bất biến.” | New flows và copies liên tục | Handover/monitoring |

### 37.1. Câu hỏi tự kiểm

Chọn category **personal_contact** và thử lần theo **source → collection/processing → every critical recipient/copy → policy/owner → retention/deletion/restore**. Nếu graph dừng ở “cloud”, một vendor không xác định hoặc UNKNOWN không có owner, checklist còn gap. Nếu thấy unapproved raw transfer thực tế, đây là **known failure**, không được đổi nhãn thành UNKNOWN để giảm severity.

### 37.2. Không tối ưu số lượng boxes

Một map có hàng nghìn assets nhưng thiếu **business purpose, actual flow tests, ownership và copy lifecycle** có thể kém hơn map nhỏ có scope rõ, bằng chứng mới và được cập nhật khi thay đổi.

## 38. Handover và vận hành data map sau production release

Một data map không có **change owner và refresh process** sẽ nhanh chóng trở thành sơ đồ lịch sử. Bàn giao cần hỗ trợ công việc thường ngày: onboarding integrations, reviews, security incidents, data subject requests, retention/deletion và DR drills.

### 38.1. Bộ tài liệu và thông tin bàn giao

| Artifact | Nội dung tối thiểu | Người tiếp nhận |
| --- | --- | --- |
| Scope snapshot | Service/release, environment/tenant, regions, exclusions | Release manager/Data Steward |
| Asset registry | Source/derived/transient/backup owners và category | Data Steward/Platform |
| Flow registry | Source→sink, field scope, actor, purpose, recipients | Engineering/Data Owner |
| Copy registry | Replica, logs, vendor imports, DLQ, CI, backup versions | Store/processor owners |
| Evidence manifest | Scan/test/deployment version, method, checked at | Security/QA |
| Purpose/authority map | Processing necessity, recipient, constraints | Data Owner/Privacy |
| Lifecycle map | Retention anchor, holds, deletion/restore propagation | Records/DBA |
| Open gaps | FAILED/PENDING/UNKNOWN, severity, owner, next checks | Security/Release owner |
| Exceptions | Scope, mitigation, approver, expiry/review | Governance/risk owner |
| Monitoring | Schema drift, new recipients, scanner health alerts | SRE/Platform |
| Incident runbook | Raw egress/credential/new flow containment | Security/IR |
| Change review protocol | Triggers, approval, versioning, evidence renewal | Service owners |

### 38.2. Sự kiện nào cần cập nhật map?

- **Code/schema:** thêm field, route, exporter, event, error payload hoặc query projection.
- **Infrastructure:** thêm DB replica, bucket, region, backup, managed service.
- **Data processing:** ETL mới, scheduled export, BI view, feature store, vector index.
- **Client/SDK:** mobile permission, session replay, browser storage, autocapture.
- **AI/model:** new tool, RAG corpus, provider fallback, prompt logging, agent memory.
- **Vendors:** new tenant/account, processor/subprocessor, support access, terms/retention.
- **Governance:** purpose, label/category, owner, legal hold, subject rights hoặc retention thay đổi.
- **Incident:** scanner tìm raw PII/secret, unapproved transfer, remediation/decommission.

### 38.3. Bảo tồn lineage khi retire

Một API route đã tắt vẫn có thể để lại **export files, logs, queues, cached copies, archived prompts và backups**. Thay vì xóa flow record, chuyển **RETIRED_WITH_RESIDUAL_COPIES** (nếu phù hợp) và giữ approved historical lineage cho disposition/incident.

### 38.4. Map không thay runtime security controls

Khi service gặp lỗi policy evaluation, phải có **source/API/egress enforcement** fail-safe đúng yêu cầu. Data map cung cấp metadata để **thiết kế và xác minh controls**, không thể tự chặn raw transfer nếu enforcement chưa triển khai.

### 38.5. Governance cho chính map metadata

Data map có thể tiết lộ **cấu trúc bảo mật, tên hệ thống, recipients và sensitive business processes**. Dùng **least privilege, owner/audit, retention/backup strategy**, và không lưu raw production records trong evidence. Khi cần restricted case evidence, tham chiếu **safe evidence ref**.

## 39. Checklist production — Đã có data map

Checklist sau là **bộ câu hỏi kiểm chứng**. Tích ô chỉ khi có **scope/evidence hiện hành**, không tích từ niềm tin hoặc một tên file.

### 39.1. Xác nhận phạm vi

- [ ] Xác định đúng service, release/build, môi trường, tenant, vùng triển khai và as-of snapshot.
- [ ] Có approved business purpose và phạm vi dữ liệu/record classes.
- [ ] Out-of-scope có owner, lý do và hạn xem xét; không giấu shadow paths.
- [ ] Có canonical IDs cho asset, edge, copy; không dùng raw personal IDs.
- [ ] Có asset/node registry, directed flow registry, copy registry và evidence ledger.
- [ ] Source-of-truth, derived storage, telemetry, transit, backups, external recipients được tách rõ.
- [ ] Multi-tenant/region/account boundaries có locator và authorization.
- [ ] Các source discovery methods và giới hạn quan sát được công bố.
- [ ] Graph có chiều và loại edge, không chỉ mô tả topology máy chủ.
- [ ] Data map metadata store có owner, RBAC và retention.

### 39.2. Phân loại, mục đích và quyền

- [ ] Các dữ liệu personal/contact/identity/payment/secrets/free text/derived được phân loại.
- [ ] Mixed data có effective label/protection phù hợp.
- [ ] Unknown/unsupported data được ghi UNKNOWN, không tự PUBLIC.
- [ ] Mỗi critical edge có Data Owner và exact purpose/necessity.
- [ ] Processing authority, actor/role/tenant/action được review theo chính sách áp dụng.
- [ ] Field allowlist cho từng destination/recipient được phê duyệt.
- [ ] Source-side projection đã kiểm, không full entity by default.
- [ ] Mask/redact/token/omit và enforcement boundary được map.
- [ ] Approved raw reveal/break-glass có case scope và expiry/audit.
- [ ] Có version của classification, policy và deployed schema.
- [ ] Dữ liệu derived/hashed/embedding được xem xét linkability/inference risk.
- [ ] New-purpose reuse không tự được approved vì dữ liệu có sẵn.

### 39.3. Mọi nơi phát sinh hoặc giữ bản sao

- [ ] Browser, mobile SDK, input autocapture, session replay, offline caches được kiểm.
- [ ] REST/GraphQL/gRPC/SSE/WebSocket/error bodies và debug endpoints được xem xét.
- [ ] HTTP logs/APM/SQL diagnostics/tracing/crash/metrics labels là sinks trong graph.
- [ ] Kafka message body, key, headers, DLQ, retry, CDC và consumers được map.
- [ ] Search, Redis cache, data lake, warehouse, BI views, scheduled CSV/PDF được map.
- [ ] AI/RAG tool results, prompts, embeddings, provider settings, traces và memory có source lineage.
- [ ] External CRM, carrier, payment, email, observability/AI vendor có exact tenant/account/region.
- [ ] Subprocessors/onward copies được kiểm theo contract và khả năng evidence.
- [ ] Dev/test/staging/CI/developer copies có provenance, restrictions và disposal.
- [ ] Object stores có current/noncurrent versions, metadata/tags, snapshots/replicas.
- [ ] Database backup/DR có chain/location/encryption/key/restore rights mapping.
- [ ] External/processor file imports, rejected rows và support attachments có copy owner.
- [ ] Không có logging full raw body/secret ngoài approved restricted case workflow.
- [ ] Current mapped graph khớp deployed source/sink contracts trong scope.

### 39.4. Retention, legal holds và quyền chủ thể

- [ ] Record/copy classes có retention rule và original trusted business anchor.
- [ ] Retention không reset bởi import/migration hoặc new target timestamp.
- [ ] Legal holds có scoped authority, restricted preservation, review/release.
- [ ] Correction/restriction/erasure rights ledger ảnh hưởng đúng critical paths.
- [ ] Deletion propagation có source→copy lineage, gồm search/vector/queues khi áp dụng.
- [ ] Replay/CDC/rollback/restore chống resurrect deleted or revoked data.
- [ ] Backup versions và external copies có valid policy/owner.
- [ ] Store-specific disposition state tách ACK, requested, attested, verified, unknown.
- [ ] Không gọi một DELETE API response là global deletion proof.
- [ ] Không purge archived/evidence records có obligation/hold chưa giải quyết.
- [ ] Historical flows retired vẫn truy được residual copies.

### 39.5. Bằng chứng, số liệu và release decision

- [ ] Tách **DECLARED, DISCOVERED, OBSERVED, RECONCILED_CURRENT** trong registry.
- [ ] Trạng thái FAILED/PENDING/UNKNOWN không bị tính verified.
- [ ] Có source/schema/PEP build version, last success và evidence method/depth.
- [ ] Map được review sau latest relevant deploy/schema/SDK/vendor change.
- [ ] Đo **V/E edge coverage** và **D/C copy governance** với denominator rõ ràng.
- [ ] Zero denominator hiển thị N/A và kiểm sensor/scope thật.
- [ ] Critical category/sink coverage có report riêng, không bị trung bình hóa.
- [ ] Scanner health, unsupported formats, unknown owners được công khai.
- [ ] Có ít nhất positive business và negative privacy assertions cho critical paths.
- [ ] Test actual serialized outputs tại API, logs, Kafka, AI tool, CSV/PDF khi liên quan.
- [ ] Test error/retry/fallback/dormant/restore paths có risk cao.
- [ ] Unapproved external raw transfer/secret leak/cross-tenant access được containment.
- [ ] Risk acceptance (nếu có) ghi owner, scope, mitigation, expiry; không override nghĩa vụ.
- [ ] Data Owner/Security/Privacy/Records sign-off theo policy và category.
- [ ] GO/NO-GO note gắn release, current evidence refs và open issues.
- [ ] Handover owner, monitoring alerts và change-trigger process có hiệu lực.

### 39.6. Ví dụ biên bản GO/NO-GO bằng YAML

~~~yaml
production_data_map_signoff:
  service_ref: learning-platform
  release_ref: rc-opaque-v7
  scope_snapshot_ref: map-snapshot-opaque-21
  as_of_utc: "2026-11-30T00:00:00Z"
  eligible_edges: 250
  verified_current_edges: 185
  pending_edges: 25
  confirmed_failed_edges: 20
  unknown_edges: 20
  verified_edge_coverage_pct: 74.0
  inventoried_copies: 160
  governed_copies: 120
  copy_governance_coverage_pct: 75.0
  critical_unapproved_transfer: NOT_CLEARED
  release_decision: NO_GO
  incident_or_remediation_ref: finding-safe-ref-11
  open_risk_register_ref: risk-safe-ref-42
  evidence_manifest_ref: evidence-safe-ref-54
  current_data_owner_signoff: PENDING
  current_security_privacy_signoff: PENDING
  note: "Synthetic illustration. Coverage is not proof of global data safety."
~~~

Đây là **bộ dữ liệu và quyết định minh họa**. Với critical raw disclosure chưa được xử lý, quyết định **NO_GO** có cơ sở rõ ràng. Một hệ thống khác có thể được GO với approved bounded noncritical gaps, nhưng chỉ theo **nghĩa vụ và risk policy thực tế**, không tự áp ngưỡng 74% như chuẩn chung.

## 40. Tổng kết: data map phải sống cùng hệ thống production

Tiêu chí **“Đã có data map”** không có nghĩa đội dự án đã vẽ một sơ đồ đẹp. Nó đòi khả năng **đi từ loại dữ liệu nhạy cảm đến nơi thu thập, xử lý, biến đổi, lưu giữ, chia sẻ, backup và xóa**, với owner và mục đích rõ ràng. Data map phải nối **source, flow, recipient, derived/copy instances, category/label, actor/access, retention/hold/rights và evidence hiện hành**.

Một **map production-ready** có **scope/version, canonical graph, critical-flow verification, known limitations và cơ chế phát hiện thay đổi**. Data map còn phải bao phủ những nơi thường bị bỏ quên như **logs/APM, Kafka DLQ, analytics, AI prompt/tool context, SaaS exports, CI test artifacts, object versions và DR restores**. Không thể đánh đồng **policy declaration với runtime enforcement**, vendor ACK với physical deletion, hoặc scanner không thấy dữ liệu với không có dữ liệu.

Khi release, hãy đọc **verified edge coverage và copy governance** cùng các **FAILED/PENDING/UNKNOWN critical gaps**; các chỉ số này mô tả **độ đầy đủ và tin cậy của bản đồ trong phạm vi đã biết**, không phải tuyên bố tự động về tuân thủ hay xóa hết dữ liệu. Sau release, mọi thay đổi schema, code, SDK, region, provider, purpose hoặc retention cần được phản ánh trong map và bằng chứng.

**Ghi nhớ:** **Đừng tick “Đã có data map” chỉ vì có diagram.** Hãy **truy vết node–edge–copy tới từng mục đích, người nhận và owner, đối chiếu deployed/runtime evidence, kiểm các đường dữ liệu nhạy và quyền vòng đời, giữ UNKNOWN minh bạch**, rồi chỉ kết luận đạt production gate trong **phạm vi đã kiểm chứng và có người chịu trách nhiệm cập nhật khi hệ thống thay đổi**.


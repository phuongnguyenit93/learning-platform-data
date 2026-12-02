# Audit data access

## Mục tiêu học tập

Sau bài học này, người học có thể:

- Giải thích **audit data access (kiểm toán truy cập dữ liệu)**: ghi nhận có kiểm soát các hành động đọc, truy vấn, xuất, sửa, xóa, chia sẻ, giải mã hoặc tra ánh xạ để biết **ai hoặc hệ thống nào đã làm gì với dữ liệu nào, vì mục đích nào, khi nào, kết quả ra sao**.
- Phân biệt **access control**, **authorization decision**, **application log**, **database audit**, **security monitoring**, **data lineage** và **audit trail**; không coi một HTTP access log là bằng chứng đầy đủ rằng dữ liệu đã được đọc hoặc xóa.
- Xác định **phạm vi audit theo mức phân loại và rủi ro**: đối tượng dữ liệu, nhóm trường, số bản ghi, môi trường, quyền, tác nhân, hành động nhạy cảm và các trường hợp truy cập bị từ chối.
- Thiết kế **audit event schema** có identity, actor/delegation, purpose, asset, action, decision, execution outcome, timestamp, trace reference và policy version nhưng **không chép raw payload, credential hay dữ liệu cá nhân không cần** vào hệ thống audit.
- Lựa chọn điểm phát sinh sự kiện ở **API/service, database, export job, BI, object storage, log query, token vault và bên thứ ba** để giảm vùng mù, hạn chế ghi trùng và không phá vỡ hiệu năng.
- Bảo vệ tính **đầy đủ, toàn vẹn, khả dụng, quyền truy cập và vòng đời** của audit trail; biết những giới hạn của asynchronous logging, audit trong transaction, queue, retry, sự kiện đến sai thứ tự và hệ thống lưu trữ.
- Dùng audit để kiểm tra **least privilege, field/row scope, mục đích sử dụng và minimization**, phát hiện bulk access, cross-tenant queries, export bất thường, break-glass và re-identification.
- Xây dựng **ví dụ Java/Spring Boot, SQL, YAML/JSON, Mermaid, test matrix, case study và bài thực hành** theo bối cảnh phân loại, giới hạn thu thập/chia sẻ, retention, xóa dữ liệu, log, backup và test.

## 1. Audit data access là gì?

**Audit data access** là quá trình tạo, bảo quản, đối chiếu và sử dụng **bằng chứng có cấu trúc về các thao tác tiếp cận hoặc xử lý dữ liệu** để trả lời:

- **Who:** chủ thể thực hiện là người, workload, service account, job hay đối tác nào?
- **What:** thao tác đọc, tìm kiếm, thay đổi, xuất, tải, giải mã, chia sẻ hay xóa gì?
- **Which data:** asset, nhóm dữ liệu, phạm vi bản ghi/trường nào liên quan?
- **Why:** mục đích nghiệp vụ hoặc nhiệm vụ nào được phép?
- **When and where:** thời điểm và ranh giới hệ thống/môi trường nào?
- **Authorized?** policy nào đã đánh giá quyền, với quyết định gì?
- **What happened?** thao tác thực tế thành công, lỗi, không tìm thấy dữ liệu hay bị từ chối?
- **Evidence quality:** sự kiện có thể kiểm tra, truy vết và bảo vệ khỏi sửa/xóa không?

Trong module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, audit không chỉ phục vụ an ninh mà còn giúp phát hiện **data access rộng hơn nhu cầu**: một nhóm BI xem số điện thoại khi chỉ cần thống kê, một partner đọc đơn ngoài phân công, hoặc một operator xuất bản raw data trong lúc điều tra lỗi.

> **Nguyên tắc:** **Audit việc sử dụng dữ liệu, không nhân bản dữ liệu để audit.** Bản thân audit trail phải được phân loại, giới hạn người xem, tránh thu thập thừa và có retention/xóa theo chính sách.

### 1.1. Một ví dụ tối giản

Shipping Worker có nhiệm vụ lấy thông tin giao nhận của **vận đơn đang được phân công**. Thay vì ghi:

```text
INFO user=... retrieved shipment with name, phone, address, note, full DTO
```

có thể ghi sự kiện audit có kiểm soát:

```json
{
  "event_type": "data_access",
  "event_version": 2,
  "actor_ref": "svc-shipping-worker",
  "actor_type": "SERVICE",
  "purpose_ref": "P-SHIPMENT-FULFILLMENT",
  "asset_ref": "orders.shipping_details",
  "action": "READ_FIELDS",
  "field_categories": ["recipient_contact", "delivery_address"],
  "object_scope_ref": "SHIP-TEST-007",
  "authorization_decision": "PERMIT",
  "execution_outcome": "SUCCESS",
  "record_count": 1,
  "occurred_at": "2026-11-30T08:00:00Z",
  "policy_version": "shipping-access-v3",
  "request_ref": "REQ-TEST-101"
}
```

Tất cả giá trị là **giả lập**, không chỉ ra hệ thống thật. Event không chứa tên, điện thoại, địa chỉ, token truy cập, cookie hoặc toàn bộ SQL parameters. Tuy nhiên, **mã vận đơn hoặc request reference vẫn có thể liên kết về một cá nhân**, vì vậy audit log cũng cần quyền và retention phù hợp.

### 1.2. Audit không đồng nghĩa luôn lưu một dòng cho mỗi record

Với một export gồm hàng nghìn bản ghi, log từng record có thể tạo một **tập định danh thứ hai** rất lớn. Có thể ghi sự kiện theo **export job, truy vấn, dataset, field contract, phạm vi được phép và số lượng bản ghi**, đồng thời giữ khả năng truy ra danh sách ảnh hưởng trong kho hạn quyền **khi thật sự cần**.

Với một hành động đặc biệt nhạy cảm như **tra ngược pseudonym về danh tính** hoặc đọc một hồ sơ cá nhân theo yêu cầu hỗ trợ, có thể cần chi tiết theo object hơn. **Độ hạt audit phải do purpose, risk, nghĩa vụ và khả năng điều tra quyết định**, không mặc định chỉ một chế độ.

## 2. Audit data access và access control liên quan thế nào?

**Access control** quyết định và thực thi “có được truy cập không?”. **Audit** ghi nhận bằng chứng “quyết định nào được đưa ra và thao tác gì đã xảy ra?”. Cả hai cần nhau nhưng **không thể thay thế**.

| Hoạt động | Chức năng | Ví dụ |
|---|---|---|
| **Authentication** | Xác định người/workload | Xác minh danh tính Carrier A |
| **Authorization** | Quyết định quyền theo role/object/field/purpose | Carrier A được xem đơn đã phân công |
| **Policy enforcement** | Ngăn hoặc giới hạn thao tác | API chỉ trả projection đã duyệt |
| **Access audit** | Ghi quyết định và kết quả | Carrier A đọc một vận đơn, outcome=success |
| **Detection/monitoring** | Tìm hành vi bất thường | Cùng carrier đọc tăng đột biến |
| **Access review** | Rà soát quyền và dữ liệu đã dùng | Quyền export có còn cần thiết? |
| **Incident response** | Điều tra và xử lý tác động | Khoanh vùng dữ liệu đã bị đọc hoặc xuất |

### 2.1. Authorized không có nghĩa đã thành công

Một request có thể được `PERMIT` nhưng database lỗi và **không trả dữ liệu**. Ngược lại, query được phép và trả **0 dòng** cũng khác với query trả 1.000 dòng. Vì vậy cần tách:

- `authorization_decision`: `PERMIT`, `DENY`, `INDETERMINATE` theo policy.
- `execution_outcome`: `SUCCESS`, `FAILURE`, `NO_MATCH`, `PARTIAL`, `NOT_EXECUTED` theo nghĩa nghiệp vụ.
- `records_returned` hoặc phạm vi được xác minh khi có cơ sở đo chính xác.

Không ghi `data_access_success=true` ngay sau khi check quyền mà chưa biết thao tác thực tế.

### 2.2. Denied attempts cũng có giá trị

Thử truy cập sai tenant, không có quyền export, hoặc cố resolve pseudonym ngoài mục đích là dấu hiệu cần điều tra, dù dữ liệu **không được tiết lộ**. Tuy nhiên sự kiện `DENY` không nên tiết lộ tên/ID người khác cho caller hoặc sao chép raw request vào log.

Một hệ thống có thể audit cả **attempt** và **outcome**, với event ID/correlation để tránh hiểu lầm là hai lần truy cập khác nhau.

### 2.3. Audit không sửa được lỗi phân quyền

Nếu endpoint cho phép đọc mọi bản ghi và chỉ ghi rất nhiều audit log, dữ liệu vẫn bị lộ. **Enforcement ở server, object-level authorization, field projection, hạn export và purpose control** phải ngăn hành vi không đúng trước; audit là lớp chứng minh, phát hiện và giải trình.

## 3. Phân biệt access log, security log, database audit và audit trail

| Loại log/chức năng | Thường ghi gì? | Giới hạn |
|---|---|---|
| **HTTP access log** | URL path, status, method, duration | Không chắc backend đã đọc dữ liệu gì; URL có thể chứa dữ liệu nhạy cảm |
| **Application operational log** | Lỗi, thời gian, mã sự kiện, request ref | Có thể thiếu actor/purpose/object; không mặc nhiên đủ bằng chứng |
| **Authorization decision log** | Request context, policy, permit/deny | Permit không chứng minh query thực sự đã chạy và dữ liệu đã đến caller |
| **Database audit** | Kết nối, query/object access, DDL/DML tùy DBMS | Khó biết business purpose/đối tác thật nếu chỉ thấy service account |
| **Object storage access log** | Get/Put/Delete object, caller, key/bucket | Không biết người dùng cuối nếu mọi request đi qua backend chung |
| **Export/job audit** | Ai tải/xuất, contract, số dòng, nơi nhận | Có thể không biết bản sao tạo tiếp sau download |
| **Token vault/decryption audit** | Ai dùng quyền tra mapping/giải mã | Chỉ phản ánh một lớp, không bao quát dữ liệu đã cache |
| **Access audit trail** | Sự kiện có ý nghĩa nghiệp vụ được tương quan từ nhiều lớp | Cần thiết kế coverage, integrity, retention và điều tra |
| **SIEM/alert** | Tương quan hành vi và cảnh báo | Không thay log nguồn hoặc bằng chứng nguyên vẹn |

### 3.1. Request không luôn bằng data access

Ví dụ `GET /shipments/SHIP-TEST-007` có thể bị chặn trước DB, được trả từ cache, hoặc truy vấn backend nhưng trả 404. Một dòng HTTP status 200 **không tự chứng minh** người nhận đã đọc được thông tin cá nhân nếu response chỉ có trạng thái tổng hợp; ngược lại, một API lỗi sau khi đã stream một phần response có thể vẫn làm lộ một số bản ghi.

Audit nên đặt ở **ranh giới nghiệp vụ thực sự biết field và object scope**, đồng thời dùng audit DB/storage cho những đường truy cập ngoài ứng dụng.

### 3.2. Database audit không biết toàn bộ context nghiệp vụ

Một database có thể chỉ thấy `svc-orders` thực hiện query. Nếu 100 người dùng và 5 đối tác đều đi qua service này, muốn biết ai đã ra lệnh cần **correlation tới context xác thực ở backend**.

Không đưa user token/secret vào SQL comment để tạo trace. Có thể dùng **request/job reference an toàn, session context được kiểm soát, audit service và correlation ID** theo khả năng của nền tảng, bảo vệ tránh giả mạo.

### 3.3. Audit log và data lineage khác nhau

**Data lineage** cho biết dữ liệu từ nguồn nào qua phép biến đổi nào tới asset nào; **access audit** cho biết ai đã thực hiện/thử thực hiện thao tác trên asset trong ngữ cảnh nào.

Một export có thể cần cả:

- Lineage: `orders.shipping_details → carrier-export-v2`.
- Audit: `actor=export-service, recipient=Carrier-A, approved-field-contract=v2, rows=42, outcome=success`.

Không nhầm một sơ đồ data flow với bằng chứng đã truy cập hay đã xóa.

## 4. Mục đích và phạm vi audit phải được xác định trước

Một tổ chức có thể audit để:

1. **Xác minh thực thi quyền:** phát hiện đọc sai object/tenant/field hoặc truy cập bằng quyền quá rộng.
2. **Giải trình hoạt động với dữ liệu cá nhân/nhạy cảm:** ai đã truy cập dữ liệu trong phạm vi có thẩm quyền và vì sao.
3. **Phát hiện bất thường:** bulk export, tra mapping, truy cập ngoài giờ, service account lạm dụng.
4. **Điều tra sự cố:** xác định actor, tài sản, mốc, phạm vi dữ liệu có thể bị ảnh hưởng.
5. **Review dữ liệu tối thiểu:** liệu role và workflow có thực sự cần những nhóm trường được truy cập?
6. **Quản trị vendor và sharing:** phát hiện luồng recipient không nằm trong policy.
7. **Bảo vệ integrity:** ghi thao tác sửa, thay quyền, thay chính sách và lifecycle.
8. **Kiểm tra retention/deletion:** phân biệt request, thực thi và kết quả trên từng target.

**Purpose audit** cũng là một mục đích xử lý dữ liệu và phải được quản trị. Không thu vô hạn lịch sử theo dõi hoạt động của nhân viên hoặc khách hàng chỉ vì “có thể hữu ích sau này”.

### 4.1. Quyết định mức coverage

| Loại thao tác | Điều nên xem xét audit | Mức chi tiết cần đánh giá |
|---|---|---|
| Đọc hồ sơ giao nhận có định danh | Actor, đơn trong quyền, nhóm trường, mục đích, kết quả | Theo case/object khi rủi ro đủ cao |
| Truy cập BI aggregated metrics | Workload, dataset, query type, kết quả | Có thể theo job/query, không cần mỗi dòng |
| Bulk export dữ liệu cá nhân | Actor, recipient, contract, row/field scope, count, outcome | Chi tiết và kiểm soát chặt |
| Detokenization/re-identification | Caller, workflow, purpose, object scope, decision | Audit độ tin cậy cao |
| Đọc mapping vault/key use | Workload, operation, key/mapping reference an toàn | Tách quyền audit, alert bất thường |
| Ghi/sửa/xóa dữ liệu nguồn | Object scope, actor, version, action/result | Có thể liên kết tới change audit |
| Thay access/retention policy | Ai đổi, bản version, phạm vi, phê duyệt | Bảo vệ integrity và review |
| Truy cập log chứa dữ liệu nhạy cảm | Người/job truy vấn, index/asset, phạm vi, export | Đề phòng “audit system là đường vòng” |
| Backup download/restore | Actor, asset/snapshot ref, environment, outcome | Đặc biệt với restore sang quyền rộng |
| Partner API reads | Identity bên nhận, scope, batch/records, policy | Phân biệt tenant/recipient |
| Denied/failed attempts | Decision, reason code, source context vừa đủ | Không log mật khẩu hay raw input |

### 4.2. Nguyên tắc risk-based, không log tất cả giống nhau

Ghi mọi read từng row trong một hệ có lưu lượng rất lớn có thể tạo quá nhiều dữ liệu và làm tăng chi phí, vùng lộ hoặc rủi ro monitoring. Ngược lại, **lấy mẫu ngẫu nhiên** đối với mọi lần tra thông tin nhạy cảm có thể bỏ sót hành vi phải được audit đầy đủ.

Cần ra quyết định **event categories nào bắt buộc đầy đủ**, event nào có thể tổng hợp/rút gọn hoặc sampling khi được chấp nhận, và **mức đảm bảo của pipeline audit** là gì. Không tự đưa ra thời gian lưu cố định hay sampling ratio chung.

## 5. Inventory: biết dữ liệu được truy cập ở những lớp nào

Thực hiện data inventory cho **đường có bản rõ** và **đường chỉ có tham chiếu**, bao gồm:

- UI/mobile/web client; API gateway và backend.
- Service-to-service calls, batch/cron/jobs, admin endpoints.
- Database SQL/NoSQL, views, procedures và console trực tiếp.
- Cache, search index, object storage, media/file download.
- Event bus, queue, DLQ, replay tools.
- Data warehouse, BI, notebooks, query console, export CSV.
- Tokenization/mapping vault, KMS/decryption services.
- Logs, tracing, APM, SIEM, security analytics.
- Backup, snapshots, archives, DR restore.
- Vendors, support tools, data processors và onward sharing.
- Staging/test và exception dùng dữ liệu từ production.

### 5.1. Data categories và classification

Một asset có thể chứa:

| Data category | Ví dụ | Đặc điểm cần audit |
|---|---|---|
| Direct personal identifier | Tên, số điện thoại, email, địa chỉ | Ai xem bản rõ và vì purpose nào |
| Indirect identifier | Order ref, customer ID, IP, session ID | Có liên kết về người qua nguồn khác không |
| Transaction/financial | Mã giao dịch, amount, trạng thái | Ai đọc/xuất và có sửa trái quyền không |
| Behavioral/inferred | Clickstream, scoring, history | Profiling/cross-purpose join |
| Credentials/secrets | API token, cookie, private key | Không bao giờ dùng raw value làm audit payload |
| Confidential business data | Giá nội bộ, chính sách, mô hình | Export và quyền theo bên nhận |
| Free text | Ghi chú vận đơn, ticket, form | Có thể chứa dữ liệu nhạy cảm khó dự đoán |
| Audit metadata | Actor ID, asset, timestamp, purpose | Có thể tự là dữ liệu liên kết/nhạy cảm |

**Classification label** như `INTERNAL`, `CONFIDENTIAL`, `RESTRICTED` là taxonomy minh họa của tổ chức; nhãn không tự trả lời dữ liệu có được xử lý cho purpose cụ thể hay không.

### 5.2. Không chỉ xem dữ liệu ở source DB

Một kỹ sư không có quyền query `orders` vẫn có thể tải full request từ log collector hoặc đọc snapshot. Threat model phải xem **mọi bản sao, kho dẫn xuất và admin/debug access**, không giả định kiểm soát tốt ở API đã bao phủ toàn bộ dữ liệu.

## 6. Data flow và trust boundaries của access audit

```mermaid
flowchart LR
    U[Người dùng / Caller] --> G[API Gateway]
    G --> A[Ứng dụng + Authorization]
    A --> D[(Business Database)]
    A --> C[(Cache / Search)]
    A --> E[Export / Partner Adapter]
    A --> V[Token Vault / Decrypt Service]
    A --> Q[Audit Event Producer]
    D --> B[DB Audit Adapter]
    E --> Q
    V --> Q
    B --> Q
    Q --> K[(Durable Audit Queue)]
    K --> P[Validation / Privacy Filter]
    P --> S[(Protected Audit Store)]
    S --> M[Security Detection / SIEM]
    S --> R[Authorized Audit Reviewer]
    D --> X[(Backup / Archive)]
    E --> T[Approved Recipient]
```

Sơ đồ là **kiến trúc minh họa**, không chứng minh mọi hệ thống đều cần một queue hoặc service trung tâm. Điều quan trọng là gắn được **business-level intent** với thao tác thực tế và biết **audit event nào có thể bị mất khi một thành phần lỗi**.

### 6.1. Các trust boundaries cần xét

| Boundary | Rủi ro | Câu hỏi kiểm chứng |
|---|---|---|
| Client → API | Caller giả mục đích/tenant/actor | Identity và purpose có được lấy từ nguồn tin cậy? |
| Application → database | Query trực tiếp/bypass service | DB audit và IAM có bao phủ đường này? |
| Service → audit queue | Event bị drop, sửa, gửi trùng | Bảo đảm delivery/idempotency, schema và quyền |
| Audit queue → collector | Collector sửa hoặc chứa raw payload | Filter, integrity, validation, data minimization |
| Audit store → SIEM | Quá rộng quyền truy vấn, egress sang vendor | Field projection, retention, export controls |
| App → partner | Truy cập ngoài mục đích, export mới | Recipient-specific access và audit |
| Prod → test/DR | Copy dữ liệu thật hoặc audit log có PII | Synthetic fixtures, tách credential, restore review |
| Security admin → audit store | Có thể xóa/sửa bằng chứng của chính mình | Separation of duties và tamper-evidence |

### 6.2. Correlation không phải suy đoán danh tính

Một `request_ref` giúp nối API event với DB/storage events nhưng không tự chứng minh người dùng cuối. Identity chain phải gắn từ **authenticated principal**, service account, effective actor và delegation được xác minh; không tin `X-User-Id` do client tự khai.

## 7. Xác định actor, subject, recipient và delegation

Nhiều hoạt động không trực tiếp do một user click:

- Một worker đọc dữ liệu để hoàn tất đơn.
- Một batch job xuất dữ liệu cho đối tác.
- Support Agent dùng chức năng “xem như người dùng” có kiểm soát.
- Admin truy cập theo chế độ break-glass.
- Warehouse query chạy qua tài khoản dịch vụ dùng chung.
- Một service giải mã field trước khi gửi response.

### 7.1. Phân biệt các danh tính

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| `authenticated_actor` | Danh tính đã được chứng thực tại boundary | `svc-shipping` hoặc nhân viên hỗ trợ |
| `effective_actor` | Chủ thể mà quyền/quyết định đang đại diện | Nhân viên thực hiện case hỗ trợ |
| `initiating_actor` | Người/sự kiện kích hoạt chuỗi xử lý | Người bấm “export”, scheduler có quyền |
| `service_identity` | Workload đang gọi hệ đích | `svc-report-exporter` |
| `recipient_ref` | Nơi/bên nhận dữ liệu | Carrier A hoặc bucket được duyệt |
| `subject_scope_ref` | Người/đối tượng có dữ liệu được truy cập | Mã vận đơn hoặc customer pseudonym đã review |
| `purpose_ref` | Mục tiêu nghiệp vụ có thẩm quyền | `P-DELIVERY`, `P-SUPPORT-CASE` |
| `delegation_ref` | Quyền đại diện/ủy nhiệm đã xác minh | Case-based support delegation |

### 7.2. On-behalf-of chain

Nếu API Gateway xác thực một người, backend gọi service, service gọi database, **cả service account và actor nguồn** có thể cần được audit, nhưng không đưa bearer token hoặc chuỗi ủy quyền có chứa secret vào event.

Chain nên do hạ tầng tin cậy tạo và truyền bằng phương thức được phê duyệt, với bound context và chống client spoofing.

### 7.3. Không ghi quyền dựa vào claim tự khai

Header `purpose=P-SUPPORT` hoặc body `audited=true` không biến truy cập thành hợp lệ. Audit có thể ghi **requested purpose** nhưng phải phân biệt với **approved/effective purpose** lấy từ policy server. Chỉ log thông tin cần để phân tích, không lưu nguyên header.

### 7.4. Tài khoản chia sẻ gây mất khả năng quy trách nhiệm

Nhiều người dùng chung `admin` hoặc một API key của toàn bộ vendor khiến audit khó phân biệt ai thực hiện. Nên ưu tiên **identity riêng, workload identity theo recipient, hạn quyền, phê duyệt thao tác nhạy cảm và khả năng liên hệ người chịu trách nhiệm**.

Không lấy việc có bảng audit làm lý do chấp nhận shared credential không kiểm soát.

## 8. Thiết kế một audit event schema vừa đủ

Một event có cấu trúc cần **đủ điều tra nhưng không chứa payload gốc**.

### 8.1. Trường khuyến nghị

| Nhóm | Thuộc tính | Lưu ý minimization |
|---|---|---|
| Identity | `event_id`, `event_version` | Dùng ID độc lập, không mã hóa personal data vào ID |
| Time | `occurred_at`, `recorded_at` | Phân biệt thời điểm thao tác và thời điểm collector ghi |
| Actor | `actor_ref`, `actor_type`, `workload_ref` | Tránh raw email, credential; hạn quyền mapping |
| Delegation | `initiating_actor_ref`, `delegation_ref` | Chỉ khi có workflow ủy nhiệm |
| Purpose | `effective_purpose_ref`, `case_ref` | Lấy từ nguồn đáng tin, không tin claim tự khai |
| Asset | `asset_ref`, `data_category`, `classification_ref` | Nhãn phải được kiểm chứng theo policy |
| Scope | `object_scope_ref`, `field_categories`, `record_count` | Không chép field values hoặc raw result set |
| Action | `action`, `recipient_ref` | Phân biệt read/search/export/resolve/delete |
| Authorization | `policy_ref`, `policy_version`, `decision`, `reason_code` | Không lưu secret trong policy context |
| Result | `execution_outcome`, `error_code` | Permit khác success; tránh raw exception |
| Correlation | `request_ref`, `trace_ref`, `job_ref` | Không dùng raw URL/query chứa PII |
| Origin | `service_ref`, `environment`, `source_system` | Không mặc định ghi IP nếu không cần |
| Integrity | `schema_version`, `writer_identity`, `ingest_status` | Hỗ trợ kiểm chứng provenance |

Đây là tập **candidate fields**, không có nghĩa mọi event bắt buộc chứa tất cả. Một denied request có thể không có record count; một batch export có job ref và field contract thay vì object ref từng người.

### 8.2. JSON audit event minh họa

```json
{
  "event_id": "AUD-TEST-1008",
  "event_version": 2,
  "event_type": "DATA_ACCESS",
  "occurred_at": "2026-11-30T08:30:00Z",
  "recorded_at": "2026-11-30T08:30:01Z",
  "actor": {
    "ref": "support-agent-TEST-7",
    "type": "HUMAN",
    "workload_ref": "support-api"
  },
  "context": {
    "purpose_ref": "P-SUPPORT-CASE",
    "case_ref": "CASE-TEST-072",
    "environment": "test",
    "request_ref": "REQ-TEST-501"
  },
  "data": {
    "asset_ref": "orders.shipping_details",
    "data_categories": ["contact", "address"],
    "classification_ref": "CONFIDENTIAL",
    "object_scope_ref": "SHIP-TEST-007",
    "field_contract_ref": "support-shipping-v2"
  },
  "operation": {
    "action": "READ_FIELDS",
    "authorization_decision": "PERMIT",
    "execution_outcome": "SUCCESS",
    "record_count": 1
  },
  "policy_ref": "support-case-access-v3",
  "audit_schema_version": 2
}
```

Các mã và actor đều **giả lập**. Không đưa số điện thoại, địa chỉ, tên, nội dung ticket, IP có thể nhận diện khi không cần, raw query/body, cookie hoặc token vào event.

### 8.3. Dữ liệu gián tiếp vẫn có thể nhạy cảm

`object_scope_ref` và `case_ref` có thể nối với database hoặc làm lộ việc một cá nhân tham gia một quy trình. Audit store phải **phân loại và giới hạn quyền riêng**, không tuyên bố dữ liệu “đã ẩn danh” chỉ vì chỉ dùng ID.

Có thể dùng mã pseudonym theo scope hoặc token một lần phù hợp, nhưng cần đánh giá **mapping vault, kỳ sử dụng và khả năng điều tra khi cần**. Không dùng hash không khóa của email/điện thoại làm bằng chứng ẩn danh.

## 9. Data minimization khi chính audit là một luồng thu thập dữ liệu

Audit rất dễ trở thành **kho hồ sơ thứ hai** nếu cứ ghi toàn bộ giá trị trước/sau thay đổi, raw SQL parameters, object serialization hoặc response body.

### 9.1. Quy trình chọn field

1. Xác định **câu hỏi điều tra** cần trả lời.
2. Liệt kê **metadata tối thiểu** để xác minh quyền, phạm vi và kết quả.
3. Đánh giá có cần **field name/category** thay vì field value không.
4. Chọn granularity **per object, per request, per job hoặc aggregate**.
5. Giới hạn định danh, thời gian chính xác và khả năng liên kết nếu không cần.
6. Xác định retention, người đọc, mục đích và bản sao của chính audit log.
7. Test **đường lỗi, retry, framework logging và export** để chứng minh không raw payload.
8. Rà soát khi schema hoặc mục đích điều tra thay đổi.

### 9.2. Nên và không nên ghi

| Tình huống | Audit phù hợp để xem xét | Không nên mặc định ghi |
|---|---|---|
| Đọc số điện thoại để giao hàng | Asset, purpose, order scope, field category, outcome | Số điện thoại và địa chỉ thật |
| Tra thông tin hỗ trợ | Case ref, actor/delegation, object ref, field contract | Toàn văn ticket hoặc dữ liệu người dùng khác |
| Export BI | Query/export job, dataset, field set, row count, recipient | File CSV và toàn bộ row values |
| Thay preference | Actor/workflow, field ID, source/version, quyết định | Raw history vượt nhu cầu hoặc bằng chứng consent chưa được bảo vệ |
| Giải mã data field | Caller, purpose, key/mapping ref, scope, result | Plaintext và key material |
| Truy cập bị từ chối | Actor, resource category, policy, reason code | Mật khẩu, token, raw params ngoài nhu cầu |
| Xóa dữ liệu | Job, scope, policy version, target outcomes | Full record vừa bị xóa |
| Điều tra lỗi | Correlation ref, error code, service, attempt | Stack trace có request body/secret |

### 9.3. Không nhầm “audit metadata only” với không thể điều tra

Với một số trường hợp, tổ chức có thể cần lưu **tham chiếu chi tiết tới phiên bản dữ liệu đã xử lý** hoặc evidence trong kho hạn quyền, có thời hạn và mục đích xác định. Nhưng không vì vậy lưu toàn bộ raw payload trong mọi audit event.

Có thể tách **operational audit metadata** và **evidence vault dành cho vụ việc cụ thể**, với owner, quyền, integrity và retention riêng.

### 9.4. Không làm metric label chứa dữ liệu cá nhân

Tránh `data_access_total{email="...", customer_id="..."}` vì metrics hệ thống thường được truy cập rộng, có cardinality lớn và khó xóa chọn lọc. Dùng các chiều như `asset_type`, `action`, `decision`, `service` hoặc `reason_code` đã được review.

## 10. Audit theo field, row, object và batch

### 10.1. Object-level audit

Khi Support Agent mở một đơn, có thể cần record theo **đơn/case** thay vì từng field value. Đối với dữ liệu nhạy cảm, có thể ghi `field_categories` hoặc `field_contract_ref` để biết caller đã được trả loại thông tin nào.

**Authorization object-level** phải được thực hiện trước khi đọc; audit không được làm lộ object của người khác trong response nếu bị từ chối.

### 10.2. Row-level audit

Khi một truy vấn có thể trả hàng trăm người, chỉ ghi `query executed` chưa đủ để hiểu quy mô. Ghi **số dòng thực trả** hoặc batch scope chính xác khi có thể, đi cùng field contract và dữ liệu lọc đã được phê duyệt.

Không tạo một mảng `all_customer_ids` vô hạn trong log audit, trừ khi có yêu cầu có cơ sở với kho bảo vệ và lifecycle phù hợp.

### 10.3. Field-level audit

Một số nhóm trường cần đặc biệt chú ý như **contact details, credentials, financial identifiers, sensitive classifications hoặc raw behavior**. Nếu muốn đánh giá quyền riêng, dùng **field categories/projection version** có thể tốt hơn ghi các giá trị.

Một thay đổi contract thêm `recipient_phone` vào API đã có audit theo endpoint phải kích hoạt review; nếu không, audit có thể không phát hiện **field scope tăng**.

### 10.4. Batch/export audit

Một export nên có:

- Actor và người phê duyệt nếu có.
- Purpose và recipient được kiểm chứng.
- Asset/field contract version.
- Row scope filter và số bản ghi **đo được**.
- Thời gian, file/object reference có bảo vệ.
- Trạng thái thực thi, bao gồm **PARTIAL** khi stream chỉ được một phần.
- Quyền download, TTL và các lần tải.
- Thông tin lifecycle, nơi nhận và audit của bản copy khi phù hợp.

Nếu export bị hủy sau khi đã viết một phần file, không ghi “0 data transferred” chỉ vì job `FAILED`.

## 11. Các điểm phát sinh audit event trong kiến trúc

### 11.1. API gateway

Phù hợp cho authentication, transport, request metadata và các lần bị từ chối ở ranh giới. Nhưng gateway thường **không biết field nào được database trả** hoặc kết quả business authorization ở sâu trong service.

Không để gateway log full query string, headers chứa Authorization, cookies hoặc raw body chỉ để kiểm toán.

### 11.2. Application/service boundary

Tốt để biết business purpose, actor, object, field projection và quyết định authorization. Đặt audit tại **điểm đã xác minh quyền và biết kết quả thao tác**, không chỉ ở controller annotation.

Cần kiểm tra những đường không qua controller như scheduled job, message consumer, admin CLI hoặc batch export.

### 11.3. Database

DB audit hữu ích cho direct SQL, privileged console access và những hoạt động bypass ứng dụng. Nhưng có thể rất nhiều volume và **không biết effective business actor** nếu nhiều caller dùng chung pool/service identity.

Thiết lập coverage dựa trên công nghệ DBMS thực, dữ liệu/query nhạy cảm, quyền DBA và giới hạn không log parameter values. **Không mặc định một câu SQL SELECT trên view đồng nghĩa mọi row được xuất ra ngoài**.

### 11.4. Object storage và file download

Audit `GET/PUT/DELETE` của object, link download, signed URL issuance/use và truy cập từ account khác. File có thể chứa dữ liệu cá nhân dù filename chỉ là mã ngẫu nhiên. Không đặt email/phone trong object key.

Nếu signed URL cho phép tải mà không có user identity ở object storage, cần tương quan với **sự kiện cấp URL** và hạn dùng; vẫn có giới hạn trong việc khẳng định người cuối cùng đã dùng URL là ai nếu link bị chia sẻ.

### 11.5. Analytics/BI

Audit query dataset, job/notebook, identity, purpose, field scope, export/download và access tới raw zone. Không coi việc dashboard chỉ hiển thị aggregate là bằng chứng client/connector không tải raw data.

### 11.6. Tokenization, encryption và re-identification

Audit các lần gọi `resolve_pseudonym`, `decrypt_sensitive_field`, bulk mapping reads và key usage khi phù hợp. Tách role quản trị khóa khỏi quyền đọc toàn bộ hồ sơ người dùng; key use log không nên chứa plaintext/key.

### 11.7. Backups, DR và test

Audit snapshot creation/read/export/restore, backup key access, restore environment, privileged operator và reprocessing. Khi restore dữ liệu cũ, cần **reconcile retention/deletion/permission states** trước khi môi trường được dùng bình thường.

## 12. Đảm bảo audit chính xác với thao tác thực tế

### 12.1. Sự kiện trước và sau hành động

Có thể phân biệt:

```text
ACCESS_ATTEMPTED → AUTHORIZED / DENIED
                     ↓
                DATA_OPERATION
                     ↓
            SUCCESS / NO_MATCH / PARTIAL / FAILURE
```

Không phải mọi hệ thống cần phát ba event riêng. Có thể ghi một event kết quả hoặc nhiều event liên kết bằng correlation, nhưng phải xác định rõ **event chứng minh điều gì**.

### 12.2. Read audit không giống write audit

**Writes** có thể dùng transactional outbox trong cùng transaction với thay đổi nghiệp vụ để giảm mất event. **Reads** thường không thay đổi DB, nên không thể đơn giản “ghi audit cùng transaction” rồi có đảm bảo nguyên tử tương tự đối với dữ liệu đã trả cho caller.

Với truy cập nhạy cảm, cần kiến trúc bảo đảm tương xứng, có thể gồm:

- Kiểm tra sự sẵn sàng của đường audit trước khi thực hiện.
- Gửi event tới kênh durable theo chính sách trước/hoặc sau hành động với correlation.
- Ghi event result chính xác, retry và xử lý duplicate.
- Không stream dữ liệu ra ngoài trước khi kiểm tra những điều kiện audit bắt buộc nếu thiết kế yêu cầu.
- Theo dõi **audit gap** và quyết định vận hành khi queue/collector lỗi.

Không tự tuyên bố “exactly once audit” chỉ vì dùng message broker; delivery, consumer, storage và đối chiếu mới quyết định mức đảm bảo thực tế.

### 12.3. Audit writer thất bại: không fail-open tùy tiện

Nếu yêu cầu audit bắt buộc với hành động như bulk export, decryption hoặc break-glass, pipeline audit unavailable có thể là lý do **từ chối hoặc tạm hoãn hành động** theo policy. Với tác vụ ít nhạy cảm hoặc thiết yếu, có thể dùng hàng đợi an toàn, phương án dự phòng đã được duyệt và cảnh báo.

Phải cân bằng **availability và risk**, không tự áp một fail-closed khiến mọi dịch vụ dừng; nhưng cũng không silently drop audit của thao tác nhạy cảm rồi ghi là đã audit.

### 12.4. Idempotency và duplicate events

Một request có thể retry, hoặc producer gửi lại event sau timeout. Dùng `event_id` và idempotent ingestion; đừng đếm duplicate là nhiều lần truy cập nếu cùng một thao tác thực, nhưng cũng đừng **gộp hai lần đọc khác nhau** chỉ vì cùng request ID do client tự gửi.

### 12.5. Event order và clock skew

Phân biệt `occurred_at` ở hệ thống phát và `ingested_at` ở collector. Khi có thứ tự quan trọng, dùng version/sequence trong scope phù hợp và đồng hồ được quản trị. Không kết luận chắc chắn “actor X làm trước Y” chỉ từ timestamps có thể lệch giữa các hệ thống.

## 13. Kiến trúc audit pipeline có kiểm soát

```mermaid
flowchart TD
    A[Trusted Application / DB / Object Source] --> B[Audit Event Validation]
    B --> C{Đúng schema và allowlist?}
    C -->|Không| X[Reject / Quarantine metadata + alert]
    C -->|Có| D[Authenticated audit producer]
    D --> E[(Durable Queue / Outbox)]
    E --> F[Deduplication + provenance check]
    F --> G[Integrity-controlled audit storage]
    G --> H[Detection and correlation]
    G --> I[Authorized review / investigation]
    G --> J[Retention and lifecycle job]
    J --> K[Verification / hold handling]
```

### 13.1. Audit producer phải xác thực được

Nếu bất kỳ hệ thống nào cũng có thể gửi event với `actor=admin, decision=DENY`, attacker có thể **đầu độc bằng chứng hoặc tạo false positive**. Producer identity, topic/write ACL, schema validation, authentication và provenance là cần thiết.

Không lấy trường `trusted=true` trong payload làm bằng chứng producer được tin.

### 13.2. Schema registry và event evolution

Audit schema V2 thêm `recipient_ref` có thể làm một số consumer V1 không biết lưu. Cần schema compatibility tests, version, default có ngữ nghĩa đúng và alert khi trường bắt buộc bị thiếu.

Không âm thầm chuyển `decision=null` thành `PERMIT` hoặc `unknown` thành `PUBLIC`.

### 13.3. Dữ liệu không hợp lệ trong audit event

Nếu producer vô tình đưa raw phone/address vào `object_scope_ref` hoặc `error_code`, privacy filter phải phát hiện/giảm và báo đội sở hữu nguồn. Nhưng **filter ở collector không thay trách nhiệm giảm dữ liệu tại nguồn**: buffer/queue trước collector có thể đã chứa raw.

Không ghi nguyên event bị từ chối vào một “quarantine log” quyền rộng rồi tạo bản lộ mới.

### 13.4. Retention của retry/DLQ

Audit queue, retry store và DLQ cũng có vòng đời, owner và quyền. Một event chứa metadata nhạy cảm có thể ở DLQ lâu hơn audit store chính. Cần policies, backlog detection và xử lý sự kiện lỗi mà không làm mất integrity.

## 14. Bảo vệ tính toàn vẹn, chống sửa/xóa audit trái phép

Một audit trail chỉ hữu ích nếu người điều tra có cơ sở tin rằng nó **chưa bị thay đổi tùy tiện** và biết rõ các khoảng thiếu dữ liệu.

### 14.1. Những kiểm soát có thể kết hợp

- **Append-only design** cho những event cần lưu theo policy.
- **Tách role** người phát event, người quản trị data nghiệp vụ, người truy vấn audit và người đổi retention.
- **Access control** hạn quyền sửa/xóa, export và query audit.
- **Tamper-evident mechanisms** như hash chaining, chữ ký hoặc kiểm tra digest phù hợp.
- **Trusted ingestion metadata**, identity nguồn, sequence và kiểm tra consistency.
- **Storage protection** như immutable/WORM settings nếu nền tảng và chính sách phù hợp.
- **Backup/recovery, replication và monitoring** để tránh mất dữ liệu hoặc mất khả năng truy cập.
- **Regular verification** với những tín hiệu missing events, ingestion gaps, schema drift.

Không khẳng định dùng hash chain hoặc WORM là bằng chứng tuyệt đối: nếu một producer bị chiếm quyền và **không phát sự kiện ngay từ đầu**, storage nguyên vẹn vẫn có thể thiếu lịch sử truy cập.

### 14.2. Append-only không đồng nghĩa giữ vô hạn

Một kho audit chỉ thêm sự kiện vẫn phải có **retention, archival/deletion policy và exception có cơ sở**. Tamper-evidence và retention compliance cần cùng tồn tại.

### 14.3. Bảo vệ audit khỏi chính người bị audit

Một DBA có thể sửa customer DB và cũng có thể muốn xóa DB audit. Nếu cùng một tài khoản có toàn quyền trên cả hai kho, bằng chứng kém độc lập. Nên xem xét **separation of duties, log forwarding sang security boundary, quyền hạn có review và cảnh báo thay đổi cấu hình audit**.

### 14.4. Tính toàn vẹn và confidentiality cùng quan trọng

Audit log có thể tiết lộ một nhân viên đã mở case nhạy cảm hoặc một khách có mặt trong một dataset. Giới hạn quyền đọc, masking theo role, audit các lần **truy cập chính audit log** và retention theo mục đích.

## 15. Retention và classification của audit data

### 15.1. Audit trail là một asset riêng

Nhật ký kiểm toán thường có **purpose, owner, classification, access policy, retention trigger và bản sao riêng** so với dữ liệu nghiệp vụ được truy cập.

Ví dụ một access event ghi việc đọc địa chỉ giao hàng. Nó không phải tự động được giữ **cùng số ngày** với địa chỉ nguồn; nhưng không vì thế được giữ vô hạn. Cần xác định các nhu cầu điều tra/kiểm soát và nghĩa vụ áp dụng.

### 15.2. Metadata policy minh họa

```yaml
audit_policy_id: DATA-ACCESS-AUDIT
policy_version: 2
status: example_only

scope:
  event_types:
    - data_read
    - data_export
    - sensitive_field_decryption
    - pseudonym_resolution
    - privileged_direct_query
    - retention_deletion_action
  covered_assets:
    - orders.shipping_details
    - analytics.raw_events
    - identity.mapping_vault

classification:
  reference: company-data-classification-policy
  audit_data_is_sensitive: true

collection:
  event_schema: data-access-audit-v2
  policy_ref_required: true
  fields_are_allowlisted: true
  raw_payload_collection: prohibited_by_default
  secrets_collection: prohibited

access:
  writer: authenticated_workloads_only
  reviewer: authorized_security_or_governance_roles
  export_permission: separate_approval
  admin_write_delete: restricted_and_monitored

lifecycle:
  retention_trigger: trusted_event_occurred_at
  retention_schedule_ref: approved-audit-retention
  hold_workflow_ref: authorized-case-scoped-hold
  archive_policy_ref: approved-audit-archive
  deletion_verification: required_by_scope

verification:
  source_coverage_review: required
  integrity_checks: enabled_in_approved_design
  schema_and_privacy_tests: required
  last_verification_state: pending
```

Các giá trị là **tham chiếu giả định**, không là cấu hình được thi hành tự động và không tuyên bố đáp ứng một tiêu chuẩn pháp lý cụ thể.

### 15.3. Mốc tính hạn và ngoại lệ

Có thể tính từ thời điểm event, ngày đóng case, hoặc một trigger khác theo mục đích đã được phê duyệt. Nếu audit trail đang được giữ để điều tra một vụ việc, có thể có hold **theo case/asset scope**, với owner và điều kiện release.

Không dùng một cờ `LEGAL_HOLD=true` từ ứng dụng không có quyền để dừng deletion vĩnh viễn.

### 15.4. Xóa dữ liệu nguồn không tự xóa audit trail

Một yêu cầu sửa/xóa/hạn chế xử lý hợp lệ có thể ảnh hưởng nhiều asset; phải đánh giá **audit evidence tối thiểu nào cần giữ theo nghĩa vụ/ngoại lệ**, có thể giảm, hạn quyền, xóa hoặc thay tham chiếu ra sao. Không xóa audit trail bừa để “không còn dấu vết”, cũng không giữ nguyên raw PII trong audit vô hạn.

### 15.5. Backup và restore

Snapshot của audit store có thể cần integrity, mã hóa và kiểm soát riêng. Khi restore, cần tái áp dụng **retention/deletion/hold states** và quản trị dữ liệu đã hết hạn; không cho snapshot cũ “hồi sinh” audit events hoặc quyền truy cập đã bị xử lý ngoài chính sách.

## 16. Phân quyền truy cập audit log và kiểm tra việc xem log

### 16.1. Một số role minh họa

| Role | Quyền cần cân nhắc | Quyền không mặc định |
|---|---|---|
| **Business Owner** | Xem báo cáo tổng hợp truy cập theo asset/purpose | Đọc mọi event có subject ID |
| **Security Analyst** | Điều tra event theo case trong phạm vi | Bulk export mọi audit record |
| **Data Governance/Privacy Reviewer** | Kiểm tra policy, minimization và rủi ro | Xem plaintext data nếu không cần |
| **SRE** | Xem sức khỏe pipeline, backlog, error codes | Xem nội dung event nhạy cảm toàn công ty |
| **Audit Producer Service** | Ghi event đúng schema/topic | Sửa/xóa event đã phát |
| **Audit Storage Admin** | Quản trị hạ tầng theo quyền | Mặc định đọc/decrypt mọi record hoặc vô hiệu audit |
| **Incident Responder** | Truy vấn theo incident scope/time có quyền | Dùng dữ liệu cho mục đích khác sau điều tra |
| **External Auditor** | Nhận tập evidence được duyệt | Truy cập trực tiếp toàn bộ SIEM |

### 16.2. Access audit of audit

Một security analyst tìm kiếm toàn bộ lịch sử của một người trong audit store cũng là một **truy cập dữ liệu có thể nhạy cảm**. Cần audit những hành động query/export/decrypt audit data phù hợp, với cơ chế chống vòng lặp vô hạn (không audit từng event đọc audit của chính mình theo cách tự khuếch đại).

Có thể audit **request của reviewer, scope, purpose, approval và outcome**, tách khỏi query engine hoặc dùng meta-audit channel phù hợp.

### 16.3. Break-glass access

Quyền khẩn cấp có thể cần khi dịch vụ gặp sự cố, nhưng không được biến thành bypass vô điều kiện. Nên có:

- Định danh người thao tác rõ ràng.
- Incident/case ID và lý do.
- Quyền/tập dữ liệu/thời gian tối thiểu.
- Cơ chế phê duyệt trước hoặc review sau theo policy và mức khẩn cấp.
- Audit độc lập và alert thích hợp.
- Thu hồi quyền sau khi kết thúc.

Không đính kèm nguyên hồ sơ hoặc credential vào ticket break-glass để làm bằng chứng.

## 17. Java/Spring Boot: audit ở ranh giới nghiệp vụ

Các đoạn Java sau là **minh họa kiến trúc**, không phải mã production hoàn chỉnh. Cần nối với Spring Security, policy registry, durable audit writer, IAM, transaction và chuẩn dữ liệu cụ thể.

### 17.1. DTO không cho phép raw payload

```java
public enum DataAccessAction {
    READ_FIELDS, SEARCH, EXPORT, UPDATE, DELETE,
    RESOLVE_PSEUDONYM, DECRYPT_FIELD
}

public enum AccessDecision {
    PERMIT, DENY, INDETERMINATE
}

public enum ExecutionOutcome {
    SUCCESS, NO_MATCH, FAILURE, PARTIAL, NOT_EXECUTED
}

public record DataAccessAuditEvent(
    String eventId,
    String actorRef,
    String serviceRef,
    String purposeRef,
    String assetRef,
    String objectScopeRef,
    String fieldContractRef,
    DataAccessAction action,
    AccessDecision decision,
    ExecutionOutcome outcome,
    long returnedRecordCount,
    String policyVersion,
    String requestRef,
    java.time.Instant occurredAt
) {}
```

**Không thêm** `rawRequest`, `responseBody`, `password`, `authHeader`, `recipientPhone` hoặc `deliveryAddress` vào record chỉ để debug.

### 17.2. Service boundary: kiểm tra quyền trước khi đọc

```java
// Tất cả thành phần nghiệp vụ bên dưới đều là API giả định.
public CarrierShipmentDto getAssignedShipment(
        AuthenticatedWorkload caller,
        String shipmentRef) {

    AccessDecision decision = AccessDecision.DENY;
    ExecutionOutcome outcome = ExecutionOutcome.NOT_EXECUTED;
    long rowCount = 0L;

    try {
        authorization.requireAssignedShipment(
            caller, shipmentRef, "P-SHIPMENT-FULFILLMENT"
        );
        decision = AccessDecision.PERMIT;

        CarrierShipmentDto dto =
            repository.readShippingProjection(shipmentRef);

        if (dto == null) {
            outcome = ExecutionOutcome.NO_MATCH;
            return null;
        }

        rowCount = 1L;
        outcome = ExecutionOutcome.SUCCESS;
        return dto;

    } catch (AccessDeniedException ex) {
        // Không log ex.getMessage() nếu có thể chứa dữ liệu nhạy cảm.
        decision = AccessDecision.DENY;
        outcome = ExecutionOutcome.NOT_EXECUTED;
        throw ex;

    } catch (RuntimeException ex) {
        outcome = ExecutionOutcome.FAILURE;
        throw ex;

    } finally {
        // Minh họa: production cần cơ chế durable và error handling rõ.
        auditRecorder.recordMetadata(
            caller, shipmentRef, "orders.shipping_details",
            "P-SHIPMENT-FULFILLMENT",
            "carrier-shipping-v2",
            decision, outcome, rowCount
        );
    }
}
```

Ví dụ làm rõ **decision khác outcome**, nhưng có giới hạn:

- `auditRecorder` lỗi trong `finally` có thể làm thay đổi ngoại lệ/response; phải có thiết kế rõ cho failure.
- Với asynchronous event, việc hàm `recordMetadata` trả về không tự chứng minh event đã được lưu durable.
- Response streaming, lazy-loading, cache và network failure có thể làm kết quả truy cập khác giá trị ngay sau repository call.
- Permission có thể đổi trong khi request chạy; cần xét concurrency/TOCTOU.
- Các service trực tiếp DB, batch và admin workflows không qua method này cần audit riêng.
- Không suy cả truy cập authorization bị từ chối đều có đủ `shipmentRef` đáng tin để log.

### 17.3. Audit export batch

```java
public ExportResult exportApprovedDataset(
        AuthenticatedWorkload caller,
        ExportRequest request) {

    ExportPolicy approved = policyRegistry.requireApprovedExport(
        caller,
        request.datasetRef(),
        request.recipientRef()
    );

    // Projection và row scope phải được thực thi tại server.
    ExportResult result = exporter.execute(
        approved.fieldAllowlist(),
        approved.rowScope(),
        approved.maxRows()
    );

    auditRecorder.recordExportResult(
        caller,
        approved.purposeRef(),
        approved.recipientRef(),
        approved.datasetRef(),
        approved.contractVersion(),
        result.actualRecordCount(),
        result.outcome()
    );

    return result;
}
```

Đây không phải implementation xử lý lỗi đầy đủ. Nếu export stream một phần dữ liệu rồi xảy ra lỗi, audit cần **PARTIAL và actual transferred scope** khi xác định được. Với export nhạy cảm, cần xem audit readiness, durable result recording và không trả file raw trước authorization/field restrictions.

### 17.4. Không chỉ dựa vào AOP/controller annotations

Spring AOP hoặc interceptors có thể tạo audit tự động, nhưng:

- Một controller gọi nhiều service; một service đọc cache/DB nhiều lần.
- Method có thể return DTO chưa serialize hoặc bị filter.
- Batch jobs, message consumers và SQL console có thể bypass interceptor.
- Log arguments/return values bằng reflection rất dễ capture PII.
- Security decision ở annotation chưa chắc kiểm tra **object-level permission**.

AOP thích hợp làm **instrumentation một số boundary**, không phải thay thế mô hình authorization và event schema theo nghiệp vụ.

### 17.5. Không tự dùng audit như policy engine

Audit nên nhận **kết quả authorization đáng tin**. Nếu audit layer chỉ dựa trên client `role=ADMIN` hoặc `purpose=DELIVERY` để quyết định nhãn, hệ thống có thể ghi bằng chứng sai.

Tách **policy decision point**, **policy enforcement point** và **audit evidence** là cách giúp kiểm tra trách nhiệm.

## 18. SQL minh họa cho audit store

### 18.1. Schema metadata tối thiểu

```sql
-- Schema minh họa; cần điều chỉnh kiểu dữ liệu/index/partition
-- theo database cụ thể và chính sách của tổ chức.
CREATE TABLE data_access_audit (
    event_id         VARCHAR(128) PRIMARY KEY,
    event_type       VARCHAR(64) NOT NULL,
    event_version    INTEGER NOT NULL,
    occurred_at      TIMESTAMP NOT NULL,
    ingested_at      TIMESTAMP NOT NULL,
    actor_ref        VARCHAR(128) NOT NULL,
    service_ref      VARCHAR(128),
    purpose_ref      VARCHAR(128),
    asset_ref        VARCHAR(128) NOT NULL,
    action_code      VARCHAR(64) NOT NULL,
    decision_code    VARCHAR(32) NOT NULL,
    outcome_code     VARCHAR(32) NOT NULL,
    policy_version   VARCHAR(128),
    request_ref      VARCHAR(128),
    record_count     BIGINT
);
```

Trường `actor_ref`/`request_ref` có thể liên kết cá nhân và phải hạn quyền/retention. Tránh đưa toàn bộ `object_scope_ref` hoặc field-level detail vào bảng tổng hợp nếu không cần; có thể dùng kho riêng có kiểm soát cho evidence theo case.

### 18.2. Truy vấn tổng hợp theo asset/action

```sql
SELECT
    asset_ref,
    action_code,
    decision_code,
    COUNT(*) AS audit_event_count
FROM data_access_audit
WHERE occurred_at >= :from_utc
  AND occurred_at < :to_utc
GROUP BY asset_ref, action_code, decision_code;
```

Báo cáo dạng này không cần raw PII; cần kiểm tra quyền, kết quả nhóm nhỏ và khả năng suy luận từ filter.

### 18.3. Kiểm tra export bất thường

```sql
SELECT
    service_ref,
    asset_ref,
    COUNT(*) AS export_jobs,
    SUM(CASE
        WHEN record_count > :approved_review_threshold THEN 1
        ELSE 0
    END) AS large_exports
FROM data_access_audit
WHERE action_code = 'EXPORT'
  AND occurred_at >= :window_start
  AND occurred_at < :window_end
GROUP BY service_ref, asset_ref;
```

`approved_review_threshold` là ngưỡng **được duyệt theo asset**, không phải số chung. Query còn phải xem kết quả `PARTIAL`, duplicate events, phân biệt `requested_count` và `actual_count`, cũng như các bản xuất qua đường khác.

### 18.4. Phát hiện khoảng trống audit

Nếu app phát số lượng thao tác có quyền nhưng audit store nhận ít event hơn, có thể có mất dữ liệu. Có thể đối chiếu **số truy cập theo action/period/producer** giữa nguồn đã xác minh và audit sink, theo dõi sequence gap và DLQ.

Không mặc định hai bộ đếm phải trùng tuyệt đối: retry, cache, sampling được phê duyệt và stage semantics có thể khác. Định nghĩa **expected coverage** là một phần của thiết kế.

### 18.5. Database audit trực tiếp

Với quyền truy cập SQL trực tiếp, logging query hoặc database native audit cần được chọn theo DBMS. **Không ghi full bind parameters** chứa email, phone, secret hay payload vào log query chỉ để “đủ bằng chứng”; có thể audit principal, object, class of operation, execution outcome, scope theo khả năng nền tảng và rủi ro.

## 19. Liên kết audit với classification và minimization

### 19.1. Classification quyết định mức audit, không tự cấp quyền

Một dữ liệu `RESTRICTED` thường cần review kỹ hơn về actor, export, decryption hoặc bulk access, nhưng nhãn không tự nói mọi lần đọc phải lưu full object ID hay retention bao nhiêu ngày.

Cần mapping từ **data category + action + purpose + recipient + threat model** tới **coverage, event fields, integrity controls, access to audit và retention**.

### 19.2. Kiểm chứng field minimization qua audit

Nếu Shipping Service chỉ cần `shipment_ref`, `recipient_contact` và `delivery_address`, audit event có thể ghi `field_contract_ref=carrier-shipping-v2`. Khi DTO mới thêm `customer_marketing_score`, contract change review phải phát hiện **mở rộng field scope**.

Audit không nên tự chụp mọi response để so sánh. Dùng **schema version, allowlist test, nguồn metadata và integration test có fixture giả** để kiểm chứng.

### 19.3. Kiểm chứng row minimization

Audit `returnedRecordCount` hoặc `query_scope_ref` giúp phát hiện service bình thường chỉ trả một đơn bỗng trả hàng nghìn. Nhưng chỉ đếm số dòng không đủ: một dòng chứa hồ sơ 200 trường có thể rủi ro hơn 10 dòng chỉ có trạng thái.

Kết hợp số record với **data categories, field contract và object/tenant scope**, không chấm rủi ro chỉ từ volume.

### 19.4. Purpose limitation

Một cùng actor có thể được đọc email để gửi thông báo giao dịch, nhưng không được dùng cho marketing ngoài điều kiện xử lý phù hợp. Audit nên gắn **effective purpose và workflow/case đáng tin** để reviewer kiểm tra, không suy từ `HTTP 200` rằng mục đích hợp lệ.

### 19.5. Có quyền nhưng không cần dùng

Nhân viên có role cho phép đọc rộng hơn nhiệm vụ vẫn có thể tạo rủi ro over-access. Audit giúp đánh giá **use-of-access**, xem actor nào liên tục truy cập dữ liệu ngoài nhu cầu dự kiến và liệu nên thu hẹp role/policy. Tuy nhiên kết luận về hành vi con người phải dựa trên ngữ cảnh, tránh suy đoán sai từ anomaly đơn lẻ.

## 20. Phát hiện bất thường bằng audit

### 20.1. Những tín hiệu đáng xem

- Số lượt đọc hồ sơ định danh tăng đột biến so với pattern có căn cứ.
- Một account bắt đầu đọc nhiều tenant hoặc đối tượng ngoài nhiệm vụ.
- Nhiều lần `DENY` cho asset nhạy cảm.
- Truy cập trực tiếp database không qua service được phê duyệt.
- Export số lượng lớn hoặc tới recipient mới.
- Burst decryption hoặc `resolve_pseudonym` trên nhiều chủ thể.
- Break-glass access không có case/approval phù hợp.
- Truy cập log index, snapshot hoặc mapping vault ngoài khung công việc.
- Cùng identity xuất hiện ở nhiều workload/nguồn không tương thích.
- Audit pipeline bị vô hiệu, giảm coverage hoặc thay đổi config trước một lần xuất dữ liệu.

### 20.2. Baseline phải theo ngữ cảnh

Một SRE xử lý incident có thể truy vấn nhiều request references hơn bình thường; một job đối soát có thể đọc nhiều giao dịch theo lịch. Ngược lại, một lần đọc sai hồ sơ đặc biệt nhạy cảm có thể nghiêm trọng dù volume thấp.

Tạo baseline theo **role, purpose, asset, time window và workflow**, xác minh true positives/false positives. Không tự kết luận “truy cập ban đêm là ác ý” hoặc dùng anomaly score làm bằng chứng hành vi vi phạm.

### 20.3. Quy trình alert

```mermaid
flowchart TD
    A[Audit events + baseline] --> B[Detection rule]
    B --> C{Tín hiệu đáng quan tâm?}
    C -->|Không| D[Theo dõi theo retention]
    C -->|Có| E[Alert với metadata tối thiểu]
    E --> F[Reviewer xác minh context/policy]
    F --> G{Nghi ngờ lạm dụng hoặc sự cố?}
    G -->|Chưa đủ| H[Điều chỉnh rule / ghi finding]
    G -->|Có| I[Incident workflow có quyền]
    I --> J[Khoanh phạm vi asset, actor, recipient, copies]
    J --> K[Khắc phục quyền / data flow / lifecycle]
    K --> L[Kiểm chứng + review residual risk]
```

Không tự động khóa mọi tài khoản chỉ dựa trên một alert không rõ ngữ cảnh khi việc đó có thể làm gián đoạn dịch vụ quan trọng; quyết định tự động hóa cần đánh giá riêng.

### 20.4. Tôn trọng dữ liệu cá nhân trong điều tra

Một analyst điều tra không nhất thiết cần danh sách tên/địa chỉ đầy đủ. Bắt đầu bằng metadata, policy context, số lượng và scoped references; chỉ mở rộng dữ liệu khi có purpose, quyền và quy trình đã duyệt.

## 21. Audit access khi có vendor, export và onward sharing

### 21.1. Trách nhiệm phía gửi

Sender có thể chứng minh:

- Bên nhận/consumer đã được xác thực.
- Purpose, asset và contract đã được phê duyệt.
- Những field/row nào được quyết định và thực tế gửi theo scope.
- Kênh/đường export, thời gian, outcome và kích thước/count phù hợp.
- Quyền download, object ref và TTL nếu áp dụng.
- Có thông tin lifecycle và đầu mối nhận khi cần correction/deletion.

### 21.2. Những giới hạn của audit phía gửi

Sau khi recipient nhận bản rõ, sender không tự biết **mọi lần truy cập, bản copy, export hoặc onward transfer** của recipient. Một transfer success không chứng minh recipient chỉ dùng dữ liệu đúng mục đích hoặc đã xóa mọi bản sao.

Cần **hợp đồng/điều kiện, governance, đánh giá bên nhận, các cam kết audit/acknowledgement phù hợp và offboarding workflow**. Phạm vi trách nhiệm cụ thể cần đối chiếu theo vai trò và quy định áp dụng.

### 21.3. Nội dung audit khi offboarding

- Recipient/service identity và ngày thu hồi quyền.
- Tình trạng API key, topic subscription, bucket share, export link.
- Những transfer refs và bản copy liên quan theo inventory.
- Yêu cầu xử lý dữ liệu cũ và acknowledgement/ngoại lệ.
- Người xác minh, policy version và finding còn mở.

Không ghi “vendor data fully deleted” chỉ vì đã disable credential. Cũng không tự áp một thời hạn pháp lý chung.

## 22. Access audit và retention, correction, deletion

Audit có thể giúp chứng minh **ai thực hiện bước nào** trong quy trình vòng đời dữ liệu, nhưng cần tránh tạo “bản sao vĩnh viễn” của những giá trị đáng lẽ phải xóa.

### 22.1. Tách deletion request, action và verified state

```text
REQUESTED → AUTHORIZED → ENQUEUED
                        ↓
              TARGET_PROCESSING
                        ↓
              PARTIAL / FAILED / VERIFIED
```

Một `DELETE` SQL trên source có thể thành công nhưng cache, search index, data lake, vendor và backup vẫn còn. Audit của deletion workflow nên ghi **asset/target refs, policy version, outcome, retry, exception và verification state**, không ghi lại chính raw dữ liệu cần xóa.

### 22.2. Legal/regulatory hold

Nếu có một ngoại lệ lưu giữ được cơ quan/bộ phận có thẩm quyền xác minh, audit nên ghi **hold reference, scope, người phê duyệt, hiệu lực, review và release**. Không tin một cờ `hold=true` do client tùy ý gửi.

Một hold có thể yêu cầu giữ evidence trong phạm vi hẹp, nhưng không cho phép mọi người sử dụng dữ liệu đó cho mục đích khác.

### 22.3. Sửa dữ liệu và audit versions

Khi hồ sơ được sửa hợp lệ, một audit event có thể cần biết **field nào, actor, purpose, source version, correction reference** để giải trình; không nhất thiết cần lưu cả giá trị cũ/mới bản rõ ở audit store thông thường.

Nếu cần chứng cứ giá trị cũ trong một số workflow, tách kho hạn quyền, retention và review riêng. Không mặc định `oldValue`, `newValue` cho mọi cột trong mọi entity.

### 22.4. Xóa audit log theo chính sách

Khi hết purpose/retention, audit store cũng phải có cleanup và verification như các asset khác, xét ngoại lệ và nghĩa vụ. Không để debug archive hoặc exported audit CSV tồn tại vô hạn chỉ vì kho chính đã có TTL.

## 23. Audit trong môi trường test, staging và restore

### 23.1. Synthetic test events

Dùng các actor, customer, order, shipment, case refs **giả lập**, tránh sử dụng dữ liệu production thực trong bài test hoặc screenshot. Để test leak detection, dùng **marker giả** chỉ xuất hiện khi serializer ghi raw field ngoài schema cho phép.

### 23.2. Test staging và production phải tách quyền

Không dùng kho mapping/khóa hoặc service account production để chạy integration tests nếu không có quy trình ngoại lệ có căn cứ. Audit pipeline ở test phải đủ kiểm chứng schema và control, nhưng không cần copy toàn bộ audit stream của production.

### 23.3. Restore audit store và restore nguồn

Khi một snapshot cũ được restore:

- Kiểm tra quyền và integrity của snapshot.
- Đối chiếu những event/retention states đã thay đổi sau mốc snapshot.
- Tránh làm mất bằng chứng hiện hành hoặc “hồi sinh” metadata đã hết hạn.
- Xem bản restored có phù hợp purpose/hold và vùng môi trường không.
- Audit chính việc **restore**: actor, scope, source snapshot và outcome.

### 23.4. Không làm giả lịch sử để test

Không chèn synthetic audit events vào production audit store như thể chúng là truy cập thật; nếu cần kiểm thử cảnh báo ở môi trường thật, phải đánh dấu nguồn/test marker và dùng quy trình được duyệt để tránh báo cáo sai.

## 24. Access review: chuyển audit thành hành động giảm quyền

Audit có giá trị khi giúp đưa ra những quyết định như:

- Role nào có thể bỏ quyền đọc field cá nhân?
- Job nào cần aggregate thay vì raw export?
- Workload nào không dùng quyền `decrypt` trong thời gian review?
- Vendor nào vẫn được phép nhận data sau khi hợp đồng đã kết thúc?
- Support workflow nào có quá nhiều phép tra hồ sơ không gắn case?
- Có những endpoint mà actor không được phép nhưng vẫn trả dữ liệu?
- Có những asset được truy cập qua SQL console thay vì API đã review?
- Có truy cập audit log hoặc backup ngoài purpose không?

### 24.1. Quy trình review tham khảo

1. Chọn **asset, data category, classification, purpose và kỳ review**.
2. Đối chiếu policy cấp quyền với identity inventory/active roles.
3. Tổng hợp audit events **đúng ý nghĩa** theo actor/action/object/recipient.
4. Kiểm tra ngữ cảnh đặc biệt: scheduler, incident, break-glass, service dependency.
5. Xác định **over-privilege hoặc over-use** có chứng cứ, tránh kết luận từ một điểm bất thường.
6. Đề xuất giảm field, row, export permission, thời hạn hoặc thay bằng aggregate.
7. Giao owner, phê duyệt, triển khai và **re-test negative access**.
8. Cập nhật role/access registry, review date và residual risk.
9. Xem có cần cập nhật data classification, purpose, retention hoặc sharing contract không.

### 24.2. Không dùng audit thiếu coverage để chứng minh “không ai đọc”

Một dataset có **0 audit events** có thể vì không có ai đọc, nhưng cũng có thể do trực tiếp DB bypass, collector lỗi, policy bị tắt hoặc một consumer chưa instrumented. Phải xác minh **coverage và pipeline health** trước khi kết luận.

### 24.3. Tập trung giảm access thay vì chỉ thêm cảnh báo

Nếu báo cáo cho thấy 90% truy cập chỉ cần trạng thái đơn nhưng API trả toàn bộ hồ sơ, biện pháp tốt hơn là **projection/DTO nhỏ, server-side aggregation và hạn quyền**; không chỉ thêm alert “đọc nhiều field”.

## 25. Case study: audit truy cập dữ liệu giao hàng

### 25.1. Bối cảnh

Nền tảng thương mại điện tử giả định có:

- **Customer/Order DB:** tên, email, điện thoại, địa chỉ, lịch sử đơn.
- **Shipping Service:** truy cập các đơn được phân công cho Carrier A/B.
- **Support Tool:** giúp khách xử lý vấn đề giao hàng.
- **BI Warehouse:** thống kê tỷ lệ giao hàng thành công theo tuần.
- **Export Service:** tạo file giao nhận và báo cáo.
- **Log Collector/APM:** lưu metadata vận hành.
- **Mapping Vault:** cung cấp pseudonym cho analytics.
- **Backup/Staging:** khôi phục và kiểm thử.

### 25.2. Rủi ro ban đầu

1. Shipping Service dùng một SQL account đọc được **mọi đơn**.
2. Support Agent chỉ cần một case nhưng được cấp quyền bulk export.
3. BI nhận `CustomerEntity` đầy đủ và aggregate ở frontend.
4. App log raw shipping request vào collector.
5. Export tạo file CSV ở object storage với link dài hạn.
6. DB admin có thể query trực tiếp nhưng DB native audit chưa bật.
7. Audit event dùng `request.userEmail` làm `actor` và ghi raw response vào `details`.
8. Khi backup được restore vào staging, quyền audit và dữ liệu thật không được đánh giá.

### 25.3. Chia control theo boundary

| Boundary | Access enforcement | Audit cần | Control privacy |
|---|---|---|---|
| Support → Order API | Identity, case, object + field permission | Actor/case/object/contract/decision/outcome | Không ghi raw phone/address |
| Shipping → Order DB | Assignment, tenant, purpose, projection | Workload/recipient, query scope, count | Chỉ thông tin giao nhận cần |
| BI → Analytics | Dataset/purpose, aggregate, export role | Dataset/query/export, outcome | Không client-side raw aggregate |
| Export → Object storage | Recipient, row/field scope, link TTL | Job, file ref, count, download | Không đặt PII trong filename |
| DB admin → Source | Privileged access, separation of duties | DB principal, object/operation | Hạn quyền trực tiếp và data exfil |
| User → Mapping vault | Purpose-bound detokenization | Actor/workflow/resolve ref/decision | Mapping riêng, không lộ secret |
| Logging → Collector | Allowlist field và topic | Pipeline coverage, meta-audit | Không raw request/response |
| Backup → Staging | Restore authorization và isolation | Snapshot, actor, env, outcome | Synthetic tests, retention reconciliation |

### 25.4. Thiết kế audit event cho ba tình huống

**Tình huống A – truy cập hợp lệ một vận đơn:**

```json
{
  "event_type": "DATA_ACCESS",
  "actor_ref": "svc-carrier-a",
  "asset_ref": "orders.shipping_details",
  "purpose_ref": "P-SHIPMENT-FULFILLMENT",
  "object_scope_ref": "SHIP-TEST-007",
  "field_contract_ref": "shipping-projection-v2",
  "action": "READ_FIELDS",
  "decision": "PERMIT",
  "outcome": "SUCCESS",
  "record_count": 1
}
```

**Tình huống B – bị từ chối vì sai đối tác:**

```json
{
  "event_type": "DATA_ACCESS",
  "actor_ref": "svc-carrier-b",
  "asset_ref": "orders.shipping_details",
  "action": "READ_FIELDS",
  "decision": "DENY",
  "reason_code": "OBJECT_NOT_IN_ASSIGNED_SCOPE",
  "outcome": "NOT_EXECUTED",
  "request_ref": "REQ-TEST-902"
}
```

**Tình huống C – export có kiểm soát:**

```json
{
  "event_type": "DATA_EXPORT",
  "actor_ref": "svc-report-export",
  "initiating_actor_ref": "ops-analyst-test",
  "recipient_ref": "approved-logistics-report",
  "purpose_ref": "P-DELIVERY-METRICS",
  "asset_ref": "analytics.delivery_metrics",
  "field_contract_ref": "aggregate-weekly-v3",
  "action": "EXPORT",
  "decision": "PERMIT",
  "outcome": "SUCCESS",
  "record_count": 12,
  "export_ref": "EXPORT-TEST-008"
}
```

Các JSON đều **thiếu một số metadata** để trình bày ngắn gọn; implementation thực phải có schema/version/time/correlation/source integrity theo policy. `record_count=12` là giả lập, không nói rằng 12 người được xuất.

### 25.5. Một phát hiện từ audit

Trong kỳ review, có nhiều export `orders.raw_customer_data` từ role BI dù dashboard chỉ cần metric tổng hợp. Kết luận không nên chỉ là “tăng cảnh báo export”. Các bước:

1. Xác minh audit coverage, actor/workload và những job hợp lệ.
2. Kiểm tra purpose của BI và field/row thực sự cần.
3. Xác định export chứa dữ liệu cá nhân và đã tới những nơi nhận nào.
4. Thu hồi quyền raw export không cần, tạo server-side aggregate.
5. Sửa DTO/SQL/warehouse contract để tránh tạo raw copy mới.
6. Đánh giá bản CSV/warehouse/log đã tồn tại, retention và deletion có thẩm quyền.
7. Kiểm thử negative permission, export, collector và backup/restore.
8. Ghi owner, decision, evidence và residual risk.

### 25.6. Dấu hiệu hoàn thành có kiểm chứng

- Authorization kiểm tra tenant, object, purpose và field ở server.
- Audit phân biệt `PERMIT`/`DENY` và `SUCCESS`/`PARTIAL`/`FAILURE`.
- Đường trực tiếp DB, storage, export, token vault và break-glass có coverage phù hợp.
- Không raw phone/address/credential trong application audit hoặc collector.
- BI chỉ nhận aggregate theo purpose; role export được thu hẹp.
- Audit store hạn quyền, tamper-evident nếu cần và có retention riêng.
- Vendor, CSV, cache, DLQ, backup và staging có lifecycle/owner/verification.
- Test có dữ liệu synthetic và báo cáo gaps còn tồn đọng.

## 26. Bài thực hành: thiết kế access audit cho hệ thống đa nguồn

**Tình huống:** Một ứng dụng Spring Boot cho phép nhân viên hỗ trợ tra một hồ sơ, Shipping Worker đọc địa chỉ theo vận đơn, BI xuất báo cáo, một service có thể giải mã mã định danh và SRE đôi khi query trực tiếp DB khi xảy ra sự cố. Service đang log full DTO; warehouse nhận raw customer data; object storage giữ export; audit queue có retry/DLQ. Tổ chức muốn biết **ai đã xem những dữ liệu nào**, nhưng không muốn tạo thêm kho chứa thông tin cá nhân không cần.

### 26.1. Nhiệm vụ

1. Viết **purpose statement** cho support read, giao nhận, BI metrics, giải mã và incident access. Giải thích vì sao không nên dùng chung `purpose=OPERATIONS` cho tất cả.
2. Lập inventory các asset, nhóm dữ liệu, nhãn tham khảo, người sở hữu, nơi lưu và recipient, kể cả backup, log và staging.
3. Vẽ DFD có trust boundaries: browser→API, service→DB, app→audit queue, audit store→SIEM, sender→vendor, production→staging.
4. Định nghĩa access actions: `READ_FIELDS`, `SEARCH`, `EXPORT`, `UPDATE`, `RESOLVE_PSEUDONYM`, `DECRYPT_FIELD`, `DELETE`.
5. Chọn event granularity theo **object/request/job/query**, nêu lý do với mỗi luồng.
6. Thiết kế **audit schema allowlist** tách actor/workload/effective actor, asset, purpose, policy, decision, outcome, scope và timestamps.
7. Đưa ra **những field tuyệt đối không log mặc định**: password, token, cookie, phone, address, request body, full query parameter, secrets, plaintext decrypted values.
8. Nêu cách xác minh caller/tenant/purpose/case, không tin client tự ghi `actor=admin`.
9. Chỉ ra đường có thể bypass application audit: direct SQL, BI raw query, object store, backup restore, vendor export, mapping vault, admin tools.
10. Thiết kế xử lý **audit queue unavailable** cho bulk export/resolve pseudonym và các read thông thường; ghi rõ trade-off availability.
11. Đề xuất chống duplicate, gap detection, schema drift và tamper-evidence.
12. Định nghĩa quyền đọc/export audit log, cách audit truy cập vào chính audit store và retention riêng.
13. Viết ít nhất **15 test cases** cho quyền sai, event missing, fail-open, bulk read, raw PII leak, SQL direct, audit integrity và restore.
14. Đề xuất detection rules cho unusual export, cross-tenant attempts, admin access, break-glass và decryption.
15. Trình bày report gồm **coverage gaps**, residual risk, owner, kiểm chứng và biện pháp giảm quyền được triển khai.

### 26.2. Gợi ý cách giải

**Support:** audit theo case/object và field contract; event không ghi số điện thoại hoặc nội dung hồ sơ. Đường authorization kiểm tra case assignment, role và object.

**Shipping:** audit theo assigned shipment, recipient và purpose; không dùng một global service key cho mọi carrier.

**BI:** audit theo dataset/query/export job, số bản ghi và field categories; thay raw data bằng server-side aggregate nếu đủ cho mục đích.

**Mapping vault:** audit các lần resolve/decrypt với actor, purpose, policy và scope; bảo vệ mapping, không log plaintext/key.

**DB/SRE:** kiểm soát quyền privileged, db-native audit hoặc phương án tương đương theo nền tảng, correlation với incident/break-glass. Không thể chỉ dựa trên HTTP request logs.

### 26.3. Test matrix tham khảo

| Test | Điều kiện | Kỳ vọng |
|---|---|---|
| **Positive assigned read** | Carrier đọc đơn thuộc quyền | PERMIT + SUCCESS với projection đúng |
| **Wrong tenant** | Carrier/Support đọc đơn tenant khác | DENY, không rò hồ sơ |
| **Field expansion** | Thêm `birth_date` vào Entity | Không tự vào DTO/audit payload |
| **Denied read** | Caller thiếu scope | Audit denial, không ghi raw input |
| **Policy inconclusive** | Registry lỗi | Không biến `INDETERMINATE` thành `PERMIT` |
| **Read NO_MATCH** | Request hợp lệ nhưng không có record | Không ghi SUCCESS/1 row sai |
| **Partial export** | Stream lỗi giữa chừng | Outcome=PARTIAL, không ghi 0 transferred nếu đã gửi |
| **Bulk export** | Viewer chỉ có quyền dashboard | Không được download raw |
| **Direct DB read** | DBA theo incident query DB | Có coverage tương ứng và review quyền |
| **Decrypt** | Resolve pseudonym theo case hợp lệ | Có audit metadata, không plaintext |
| **Unauthorized decrypt** | Caller không có purpose | Denied và có tín hiệu kiểm tra |
| **Audit writer failure** | Durable queue không sẵn | Hành vi theo risk policy, không silent-drop |
| **Duplicate event** | Retry cùng event ID | Idempotent; không đếm gấp đôi |
| **Out-of-order** | Ingest timestamp khác event time | Correlation/ordering có ngữ nghĩa đúng |
| **Schema drift** | Producer thêm raw request field | Validation/privacy check phát hiện |
| **Framework logging** | Exception có marker dữ liệu giả | Không rò marker vào collector/APM |
| **SIEM access** | Reviewer không có case tra mọi người | Không cho truy vấn vượt scope |
| **Audit tampering** | Admin trái quyền xóa/sửa | Ngăn hoặc phát hiện qua control |
| **Backup restore** | Khôi phục snapshot cũ | Lifecycle/policy và quyền được re-evaluate |
| **Vendor copy** | Export sang recipient | Transfer audit + lifecycle/ack có owner |
| **Retention** | Audit event hết purpose | Xử lý đúng schedule/hold, không giữ mãi |

### 26.4. Mẫu báo cáo hoàn thành kỹ thuật

```text
Scope: data access flows thuộc phiên bản được review
Assets: Order DB, Shipping API, BI, Export, Vault, Audit Store
Verified:
  - Object-level authorization của Support/Shipping
  - Audit event schema v2 (metadata only)
  - Export job audit và negative access tests
Pending:
  - Coverage của DB console/privileged path
  - Vendor downstream retention acknowledgement
  - Restore exercise của audit backup
Risk:
  - Audit gap nếu direct SQL bypass instrumentation
  - PII leak nếu gateway/APM tự capture raw request
Owner:
  - App Security, Data Governance, Platform, Vendor Owner
No claim:
  - Chưa tuyên bố đạt mọi nghĩa vụ hoặc xóa mọi bản copy
```

Đây là **báo cáo mẫu**, không nói các kiểm tra đã diễn ra trên một hệ thống production cụ thể.

## 27. Sai lầm thường gặp

| Sai lầm | Vì sao không đủ hoặc rủi ro? | Hướng sửa |
|---|---|---|
| “Access log HTTP là data access audit hoàn chỉnh.” | Không biết object/field/result thực | Audit ở business boundary, DB/storage/exports |
| “Có audit nghĩa là đã chặn truy cập sai.” | Ghi nhận không phải enforcement | Authorization trước thao tác |
| “PERMIT = dữ liệu đã được đọc.” | DB có thể lỗi, trả 0 row hoặc stream partial | Tách decision và execution outcome |
| “Mọi request status 200 đều có dữ liệu cá nhân.” | Có thể chỉ response metadata/aggregate | Gắn field contract và actual scope |
| “Ghi cả request/response là bằng chứng mạnh nhất.” | Tạo kho PII/secret thứ hai | Metadata allowlist và evidence vault riêng khi cần |
| “Audit toàn bộ row ID sẽ luôn tốt hơn.” | Tăng volume và linkage/privacy risks | Chọn granularity theo purpose và impact |
| “Dùng user email làm primary audit ID.” | Dễ lộ PII và thay đổi theo thời gian | Opaque actor ref với quyền mapping |
| “Token trong request giúp truy ra đúng người.” | Secret bị lộ, không đảm bảo nghiệp vụ | Trusted identity chain, không log token |
| “Client gửi purpose nên đã hợp lệ.” | Spoofing mục đích để vượt quyền | Backend policy và effective purpose |
| “Service account là đủ để biết người thao tác.” | Nhiều caller chia sẻ workload | Initiating/effective actor và delegation |
| “Spring AOP intercept mọi truy cập.” | DB console, batch, cache, lazy-load có đường khác | Coverage theo data flow |
| “DB audit cho biết mục đích nghiệp vụ.” | DB thường chỉ thấy SQL principal/object | Correlate application context |
| “Một event gửi vào queue nghĩa là đã được lưu.” | Producer/consumer/DLQ có thể lỗi | Durable acknowledgement và coverage checks |
| “Exactly once được bảo đảm vì broker có retry.” | Duplicate/missing có thể xảy ra nhiều hop | Event IDs, idempotency, reconciliation |
| “Bật WORM là không thể thiếu audit.” | Producer vẫn có thể không emit | Gap monitoring và independent controls |
| “Lấy mẫu mọi event để giảm chi phí.” | Có thể bỏ sót truy cập bắt buộc | Risk-based coverage per event class |
| “Audit store là kho security nên không cần retention.” | Over-retention và linkability | Lifecycle riêng cho audit metadata |
| “Audit logs luôn public/internal metadata.” | Subject/actor refs có thể liên kết cá nhân | Phân loại và IAM phù hợp |
| “Mọi Security Analyst có quyền đọc hết.” | Phát sinh theo dõi và over-access | Case/asset scoped review, access audit of audit |
| “Alert là bằng chứng chắc chắn có vi phạm.” | False positives, thiếu ngữ cảnh | Human/authorized triage và investigation |
| “Không có event nghĩa là không có truy cập.” | Instrumentation gaps, bypass hoặc collector lỗi | Coverage health và independent source checks |
| “Thu hồi API key là xóa dữ liệu ở partner.” | Bản export/cache/backup có thể còn | Offboarding và downstream lifecycle |
| “Đã xóa source thì audit phải xóa ngay.” | Có thể có nghĩa vụ giữ evidence tối thiểu | Policy riêng và thẩm định ngoại lệ |
| “Audit phải giữ nguyên oldValue/newValue mọi field.” | Lưu PII thừa và truy cập rộng | Field metadata, source version, evidence vault có quyền |
| “Production dump sang staging là ổn vì chỉ để test.” | Dữ liệu thật và audit refs có thể nhận diện | Synthetic fixtures và exception review |
| “Người xem dashboard được export raw.” | View access khác egress rights | Phân quyền export riêng và audit |
| “Kết quả audit thành công nghĩa là data minimization đạt.” | Có thể truy cập dữ liệu thừa hợp lệ về role | Review field/row/purpose, giảm DTO và quyền |

## 28. Checklist triển khai Audit data access

- [ ] Đã xác định mục đích audit và phân loại những loại truy cập cần coverage.
- [ ] Có inventory asset, data category, classification, owner và tất cả đường truy cập/copy.
- [ ] DFD đánh dấu API, DB, cache, BI, export, vault, logs, vendor, backup và staging.
- [ ] Tách authentication, authorization, enforcement, access audit và detection.
- [ ] Phân biệt `authorization_decision` với `execution_outcome`, kể cả `NO_MATCH` và `PARTIAL`.
- [ ] Có event schema có version, actor/workload, purpose, asset/action, field/row scope, policy và timestamp.
- [ ] Actor identity/delegation được lấy từ nguồn tin cậy, không từ header/client tự khai.
- [ ] Có audit các lần bị từ chối, bulk export, break-glass, decryption và re-identification theo risk.
- [ ] Đã đánh giá granularity per-object/per-job/per-query, tránh tạo kho raw record IDs không cần.
- [ ] Không ghi password, token, cookie, API key, raw DTO, SQL parameters hoặc plaintext vào audit.
- [ ] Audit metadata có phân loại, hạn quyền và retention riêng; không mặc định anonymous.
- [ ] Có schema/field allowlist, privacy validation và review khi DTO/event đổi.
- [ ] Query result/count và export outcome được đo chính xác hoặc ghi rõ hạn chế.
- [ ] DB privileged access và direct SQL không bypass hoàn toàn coverage.
- [ ] Access tới object storage, signed URLs, exports và tải file có audit phù hợp.
- [ ] BI raw query, dashboard drill-down và export có quyền riêng, scope được review.
- [ ] Token vault/mapping và các lần decrypt được audit mà không lộ key/plaintext.
- [ ] Audit producer được xác thực; queue/DLQ có IAM, idempotency, retry và monitoring.
- [ ] Có policy cho tình huống audit pipeline lỗi và hành động có rủi ro cao.
- [ ] Có kiểm soát integrity/tamper evidence phù hợp và phát hiện event gaps.
- [ ] Có separation of duties cho người quản trị dữ liệu và người quản trị audit.
- [ ] Reviewer chỉ xem evidence theo case/asset; truy cập audit store cũng có meta-audit.
- [ ] Có baseline/alerts có căn cứ cho bất thường, tránh suy diễn sai từ một event.
- [ ] Sharing/vendor có purpose, recipient, contract và lifecycle/acknowledgement theo phạm vi.
- [ ] Audit job sửa/xóa dữ liệu ghi target outcome, không lưu raw data đã xử lý.
- [ ] Retention/hold/deletion của audit logs theo chính sách và ngoại lệ được thẩm định.
- [ ] Backup/restore có access audit và không hồi sinh dữ liệu/audit đã hết hạn ngoài policy.
- [ ] Staging/test dùng synthetic records, không lấy raw production logs/credentials mặc định.
- [ ] Có positive/negative/error/partial/retry/duplicate/schema-drift tests xuyên nhiều boundary.
- [ ] Access review chuyển findings thành **thu hẹp field, row, export, role hoặc data sharing**.
- [ ] Có owner, policy version, verified status, coverage gaps, review trigger và residual risk.
- [ ] Không tự tuyên bố compliance pháp lý, audit đầy đủ hoặc xóa mọi bản sao khi chưa được kiểm chứng.

**Ghi nhớ:** **Audit data access là một hệ thống bằng chứng về việc dữ liệu được tiếp cận và sử dụng**, không phải một câu lệnh ghi log mọi payload. Thiết kế tốt kết nối **identity có thể tin cậy, mục đích và quyền theo field/row/object, quyết định authorization, kết quả thực tế, integrity và retention**. Đồng thời phải **tối thiểu hóa chính audit trail**, giám sát những đường truy cập bị bỏ sót, bảo vệ audit khỏi sửa/xóa trái phép và biến phát hiện thành **giảm quyền, giảm dữ liệu được chia sẻ và quản trị bản sao** trên toàn bộ vòng đời.

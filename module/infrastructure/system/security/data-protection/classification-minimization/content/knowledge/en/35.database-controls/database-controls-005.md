# Query minimization

## 1. Query minimization là gì?

**Query minimization** là nguyên tắc **chỉ truy xuất những dòng, cột, khoảng thời gian, mức độ chi tiết và số lượng bản ghi thực sự cần cho một tác vụ đã được cấp quyền**, thay vì lấy toàn bộ dữ liệu rồi lọc ở application, cache, API, analytics hoặc mô hình AI. Đây vừa là biện pháp **bảo vệ dữ liệu theo thiết kế**, vừa giúp **giảm bộ nhớ, network, I/O, chi phí và phạm vi ảnh hưởng** khi xảy ra lỗi hoặc rò rỉ.

Ví dụ, màn hình hỗ trợ khách cần hiển thị **trạng thái giao hàng và thời điểm dự kiến** của một đơn cụ thể. Một lệnh **SELECT *** từ bảng khách hàng liên kết đơn hàng có thể lấy cả email, điện thoại, địa chỉ, tài liệu định danh và các cột ẩn của hệ thống. Dù API cuối cùng chỉ trả hai trường, dữ liệu thừa đã đi qua **database driver, connection, ORM entity, process heap, profiler, exception/SQL logs, retry hoặc memory dump**. Query minimization yêu cầu lấy **đúng projection** ngay từ câu SQL hoặc tầng truy cập dữ liệu được tin cậy, đồng thời kiểm **đúng tenant, đúng đơn, đúng purpose và quyền hiện tại**.

Bài **“Query minimization”** thuộc chương **Database** của module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**. Module hướng dẫn thiết kế chính sách phân loại và tối thiểu hóa dữ liệu từ kiểm kê, gắn nhãn nhạy cảm đến xác định mục đích sử dụng và phạm vi chia sẻ; người học áp dụng **masking, hạn chế thu thập, retention, xóa dữ liệu và bảo vệ log, bản sao, dữ liệu kiểm thử trong toàn bộ vòng đời**. Trong bài này, tối thiểu hóa ở **tầng truy vấn** là bước ưu tiên **trước mọi xuất API, báo cáo, log, RAG, backup hay xuất dữ liệu cho đối tác**.

**Nguyên tắc cốt lõi:** **không truy vấn dữ liệu chỉ vì account database có thể đọc nó**. Một câu query hợp lệ về cú pháp nhưng đọc thừa, vượt tenant hoặc ngoài mục đích vẫn là thiết kế không phù hợp. Tối thiểu hóa không thay **authentication/authorization, SQL injection prevention, retention, encryption hoặc data deletion**; các kiểm soát cần phối hợp.

### Kết quả học tập

Sau bài học, người học có thể:

1. Phân biệt **query minimization, data classification, data masking, authorization, performance tuning và retention**.
2. Xây **task–field–row–time–purpose matrix** để chọn phạm vi query tối thiểu.
3. Viết SQL dùng **explicit projection, scoped WHERE, ORDER BY, LIMIT/keyset pagination và parameter binding** phù hợp.
4. Kiểm soát **tenant, owner, relationship, role, purpose, label/category và lifecycle state** trước truy vấn.
5. Hiểu giới hạn của **RLS, views, column privileges, stored procedures và dynamic masking**.
6. Xử lý **joins, aggregates, window functions, history tables, soft-deleted rows, large objects và JSON fields** mà không để lộ dữ liệu dư.
7. Tránh **SELECT *, unbounded export, ORM entity overfetch, hidden eager loading, GraphQL N+1 và cache chứa raw result**.
8. Thiết kế query an toàn cho **REST/GraphQL, background jobs, analytics, reporting, AI/RAG và tools**.
9. Phân biệt **ít dòng trả về** với **ít dữ liệu được database đọc, xử lý, tạm lưu hoặc truyền**.
10. Quản lý **logs, query parameters, CDC, staging, backups và kết quả truy vấn đã được sao chép**.
11. Viết **SQL, Java/Spring projection, policy YAML, pseudocode và ma trận kiểm thử**.
12. Đánh giá **privacy exposure, correctness, latency, query plans và hiệu quả nghiệp vụ**.

## 2. Năm chiều tối thiểu hóa trong truy vấn

Query minimization không chỉ là thêm LIMIT vào câu SQL. Cần quản lý ít nhất năm chiều độc lập.

| Chiều | Câu hỏi | Ví dụ tối thiểu hóa |
| --- | --- | --- |
| **Cột/field** | Trả những thuộc tính nào? | Chỉ status, ETA; không email/identity document |
| **Dòng/record** | Bản ghi của ai, tài nguyên nào? | WHERE tenant_id = :trustedTenant AND order_id = :allowedOrder |
| **Thời gian/version** | Lịch sử bao lâu và trạng thái nào? | Chỉ sự kiện trong case window hiện hành |
| **Số lượng/precision** | Bao nhiêu record, độ chi tiết gì? | Page size bị giới hạn; aggregate/coarse time bucket |
| **Mục đích/recipient** | Ai cần dữ liệu để làm gì, nơi nào nhận? | Chỉ đơn được phân công, export fields approved |

### 2.1. Một câu query nhỏ vẫn có thể sai

Trả đúng **một row** chứa **access_token** hoặc identity_document không cần thiết vẫn là oversharing. Một hàm lấy **5 dòng của tenant khác** cũng sai dù có LIMIT 5. **Số bytes/tokens không thể thay classification và authorization**.

### 2.2. Ít dữ liệu là điều kiện tương đối theo tác vụ

Một báo cáo thống kê có thể cần hàng triệu dòng làm đầu vào **bên trong database**, nhưng kết quả cho người dùng chỉ cần **aggregate đã kiểm ngưỡng tiết lộ**. Một nghiệp vụ đối soát được duyệt có thể cần nhiều cột hơn màn hình trạng thái. Đánh giá theo **purpose, actor, data category, utility và nơi dữ liệu được xử lý**; không chặn mọi truy vấn lớn một cách máy móc.

### 2.3. Ba ranh giới phải phân biệt

1. **Database scan footprint:** engine có thể đọc hàng nghìn rows/pages để tính kết quả.
2. **Result-set footprint:** số rows/columns thực sự ra khỏi database.
3. **Downstream exposure:** những dữ liệu cuối cùng xuất hiện ở ORM, API, cache, log, BI, AI hoặc third-party.

Một SELECT chỉ trả hai cột giúp giảm result-set nhưng engine vẫn có thể scan bảng lớn; index/partition/filter thiết kế đúng có thể giảm footprint và độ trễ. Ngược lại query có index nhanh nhưng trả dữ liệu nhạy cảm sai quyền vẫn không đạt data protection.

## 3. Query minimization khác các kiểm soát liên quan

| Biện pháp | Làm gì? | Vì sao chưa đủ |
| --- | --- | --- |
| **Authentication** | Xác nhận identity | Không chỉ định ai được đọc record/field nào |
| **Authorization** | Cấp quyền hành động trên resource | Có quyền xem một đơn không có nghĩa cần toàn profile |
| **Classification** | Nhận biết nhãn/category | Nhãn không tự giảm số cột/rows |
| **Masking** | Thay/che giá trị | Raw data có thể đã được query/đọc vào app |
| **Encryption** | Bảo vệ bytes trong một số trạng thái | Người có quyền giải mã vẫn đọc mọi trường |
| **Query minimization** | Chỉ truy xuất phần cần thiết | Không thay quyền và lifecycle |
| **Rate limiting** | Giới hạn tần suất truy vấn | Một query có thể xuất hết dữ liệu |
| **Pagination** | Chia kết quả thành trang | Có thể lần lượt đọc cả dataset |
| **Retention/deletion** | Giữ/xóa theo thời hạn/mục đích | Query vẫn có thể đọc row không thuộc scope |
| **RLS/column privileges** | Ép row/column access ở DB | Policy có bypass/operation caveats, không tự chọn fields cần cho task |
| **Data Loss Prevention** | Phát hiện/chặn luồng sai | Có thể đã query raw data trước khi DLP kiểm |
| **Audit** | Theo dõi access/decision | Không tự ngăn truy vấn sai |

### 3.1. Query tối thiểu là defense in depth

Để đáp ứng yêu cầu xóa dữ liệu, hệ thống cần **lifecycle/status filter**, nhưng query minimization không làm bản deleted được hard-purge. Để ngăn developer vô ý đọc cột nhạy, nên phối hợp **column grants, projection DTO, endpoint policy, code review và runtime tests**; không chỉ một SELECT trong ví dụ.

### 3.2. Tránh “lấy hết rồi mask”

Nếu câu SELECT lấy nguyên số tài khoản và masked DTO chỉ giữ bốn chữ số cuối, raw số vẫn đi qua **DB driver, memory, object mapping, trace và stack dump**. Khi tác vụ chỉ cần last4 và giá trị được phép lưu, tốt hơn là có **column/derived safe field riêng** hoặc **projection/transformation trong vùng tin cậy** với quyền đúng, kiểm linkability của last4.

## 4. Bắt đầu từ purpose và data contract

Trước khi viết repository method, xác định dữ liệu **thực sự giúp người dùng hoàn thành tác vụ nào**.

Ví dụ trong nền tảng bán hàng:

| Use case | Actor và scope | Data tối thiểu | Không cần |
| --- | --- | --- | --- |
| Khách xem tiến độ đơn | Customer sở hữu đơn | order_ref, delivery_status, ETA band | Identity docs, fraud note, payment token |
| Support giải quyết ticket | Nhân viên được phân công | ticket status, allowed case facts | Mọi ticket và full customer history |
| Nhân viên giao hàng | Authorized carrier | Recipient contact tại delivery window được duyệt | Payment history, identity scans |
| Finance đối soát | Đơn vị kế toán đúng kỳ | Invoice ID, amount/currency, settlement state | Customer password/auth tokens |
| Fraud review chuyên biệt | Reviewer có approval | Evidence fields theo case policy | Bulk toàn customer base |
| Dashboard SLA | Service operator | Counts/latency buckets | Raw customer identifiers |
| AI giải thích tình trạng | Approved model route | status/reason_code/coarse ETA | Full CustomerEntity và old chat history |
| Xóa dữ liệu | Lifecycle service có authority | Safe record refs, policy state, dependencies | Xuất raw PII ra audit log |

### 4.1. Data contract nên nằm trước ORM

Một API contract trả **orderStatus** không có nghĩa backend nên query cả **orders.customer.*.documents** rồi để serializer loại bỏ. Lớp access nên nhận **approved fields, tenant/resource scope và task** trước khi chạm database.

### 4.2. Mục đích khác nhau cần query khác nhau

Không dùng chung một hàm **findCustomerEverything()** cho shipping, billing, support, analytics, AI. Tạo các **task-specific read models/projections** với contract và quyền rõ ràng; chia sẻ phần kiểm scope thay vì chia sẻ raw entity toàn năng.

### 4.3. Không dùng quyền hạ tầng làm purpose

Một service account có SELECT trên bảng customers để backup hoặc migration không được tự sử dụng quyền đó cho model inference hoặc tiếp thị. **DB grant là khả năng kỹ thuật**, còn use-case authorization/purpose là quyết định nghiệp vụ cần thực thi.

## 5. Phân loại cột, bảng, JSON và dữ liệu dẫn xuất

Một bảng có thể trộn các mức nhạy cảm khác nhau. Taxonomy ví dụ **PUBLIC/INTERNAL/CONFIDENTIAL/RESTRICTED/UNKNOWN**, kết hợp category tags **personal_contact, financial_record, identity_document, authentication_secret, derived_sensitive**.

| Field | Nhãn/category minh họa | Thiết kế đọc |
| --- | --- | --- |
| order_status | INTERNAL/operational | Task-approved projection |
| delivery_eta_bucket | INTERNAL/operational | Cấp cho customer đúng đơn |
| customer_email | CONFIDENTIAL/personal_contact | Chỉ khi task/role cần |
| shipping_address | CONFIDENTIAL/personal_contact | Chỉ shipping case đang hiệu lực |
| payment_instrument_token | RESTRICTED/payment_secret | Không cấp cho status UI |
| identity_scan_blob | RESTRICTED/identity_document | Kho riêng và reviewer có quyền |
| password_hash | RESTRICTED/authentication_secret_derived | Không đọc trong customer profile query |
| internal_investigation_notes | RESTRICTED/derived_sensitive | Case-scoped, reviewer access |
| extra_metadata JSON | UNKNOWN/mixed | Whitelist keys, không trả nguyên JSON |
| audit_event_detail | Có thể hỗn hợp | Schema event-specific, safe refs |
| deleted_at/retention_state | Lifecycle metadata | Áp policy, không tự lộ cho mọi client |
| aggregate order_count | Có thể vẫn linkable | Review grouping/small counts |

### 5.1. Dữ liệu JSONB không mặc định an toàn

Một cột **metadata** có thể chứa nested email, token, phone hoặc user notes. Chọn **metadata** nguyên cột trong SQL chỉ vì cột không có tên nhạy là một cách lấy thừa. Projection nên dùng **approved JSON keys** và validate schema/version; với object chưa biết cấu trúc, **deny/review** thay vì chuyển raw blob.

### 5.2. Derived data vẫn cần phân loại

Order summary, normalized address, fingerprint, SHA-256(email), HMAC identifier hoặc embeddings vẫn có thể liên kết tới người dùng. Một cột **hashed_contact** không tự vô danh; cần review **low-entropy, key access, joinability, retention và purpose**.

### 5.3. Cột UNKNOWN không nên auto-select

Khi schema có cột mới, API cũ dùng SELECT * có thể bắt đầu đọc cả trường nhạy cảm. Explicit projections không tự cập nhật theo schema, tạo cơ hội **review trước khi mở quyền**. Cần schema drift tests và owner review, không đánh nhãn UNKNOWN thành INTERNAL cho tiện.

## 6. Query projection: không dùng SELECT * cho màn hình hẹp

Một anti-pattern:

~~~sql
-- Anti-pattern: câu truy vấn lấy toàn bộ cột dù API chỉ cần status.
SELECT *
FROM customer_orders
WHERE order_id = :order_id;
~~~

Không chỉ thiếu tenant/authorization; nó còn kéo cả fields ngoài purpose. Một thiết kế đúng phải có **scoped authorization** và **explicit field list**. Ví dụ sau giả định các biến đã được xác minh, không chỉ đọc từ client.

~~~sql
-- Minh họa PostgreSQL-like SQL; authorization vẫn phải được thực thi.
SELECT
    o.order_ref,
    o.delivery_status,
    o.delivery_eta_window
FROM customer_orders AS o
WHERE o.tenant_id = :trusted_tenant_id
  AND o.order_ref = :authorized_order_ref
  AND o.deleted_at IS NULL;
~~~

### 6.1. Projection giảm raw bytes qua driver

Nếu table có 80 fields nhưng view cần 3, explicit SELECT giới hạn **result-set fields** và nguy cơ accidental logging/serialization. Tuy nhiên DB vẫn có thể xử lý pages/index entries chứa dữ liệu khác; projection không thay **storage-level encryption và DB administration controls**.

### 6.2. Tham số binding là bắt buộc cho untrusted input

Đừng nối chuỗi SQL từ user ID hay route param. Dùng **prepared/bound parameters** và **allowlist** cho các phần không thể bind trực tiếp như column names/ORDER BY direction. Parameter binding giúp chống SQL injection, nhưng **không tự cấp quyền** nếu query thiếu tenant predicate.

### 6.3. Chọn field dẫn xuất ở DB có chủ ý

Nếu cần **delivery_eta_window** dạng bucket, có thể dùng **validated computed column, view, API transformation hoặc SQL expression**. Không tùy tiện log raw timestamp hoặc gửi full shipping address sang DB function bên ngoài. Độ chính xác của dữ liệu được chọn phải đủ cho business output.

## 7. Row minimization: lọc đúng tenant, actor và resource

Row filtering phải dựa trên **trusted actor identity, tenant scope, relationship và resource state**, không lấy tenant_id client truyền rồi tin đó là quyền.

### 7.1. Ví dụ truy vấn có quan hệ chủ sở hữu

~~~sql
-- Minh họa; bảng/quan hệ thay đổi theo business domain.
SELECT
    o.order_ref,
    o.delivery_status,
    o.delivery_eta_window
FROM customer_orders AS o
JOIN customer_order_access AS a
  ON a.tenant_id = o.tenant_id
 AND a.order_ref = o.order_ref
WHERE o.tenant_id = :trusted_tenant_id
  AND a.actor_ref = :authenticated_actor_ref
  AND a.can_read_status = TRUE
  AND a.revoked_at IS NULL
  AND o.order_ref = :requested_order_ref
  AND o.deleted_at IS NULL;
~~~

Cả **actor_ref và trusted_tenant_id** phải lấy từ identity/auth service, không chỉ HTTP payload. Nếu policy còn purpose hay case assignment, query/authorization layer phải đánh giá thêm; bảng access này chỉ minh họa một phần.

### 7.2. Quan hệ tồn tại ở nhiều chiều

Với Support, một nhân viên có thể được phân công **ticket X** nhưng không tự có quyền tất cả đơn của khách đó; carrier chỉ cần records của chuyến đang giao; Finance đọc invoices trong scope đơn vị. Cần mô hình **RBAC/ABAC/ReBAC hoặc policy-based** theo action, record và thời điểm.

### 7.3. Query mặc định deny khi thiếu scope

Không nên viết repository method biến thiếu tenant thành truy vấn toàn bảng:

~~~sql
-- Anti-pattern: khi :tenant_id NULL, bỏ lọc tenant.
SELECT * FROM customer_orders
WHERE (:tenant_id IS NULL OR tenant_id = :tenant_id);
~~~

Nếu tenant không có hoặc không verified, trả **DENY/REVIEW**, không thay bằng wildcard. Cũng không dùng **LIMIT 1** như cách sửa query vượt tenant; nó vẫn có thể trả một record không hợp lệ.

## 8. Soft delete, retention và điều kiện dòng còn được phép xử lý

Một record có thể không còn được sử dụng bình thường dù byte vẫn nằm trong database hoặc backup. Query minimization cần xét **status, deleted_at, retention expiry, legal hold và purpose restriction**.

### 8.1. Không đồng nhất trạng thái

| Trạng thái | Có thể còn bytes? | Normal query behavior |
| --- | --- | --- |
| ACTIVE | Có | Trả khi actor/task được phép |
| RESTRICTED_PROCESSING | Có | Chỉ approved specialized workflows |
| SOFT_DELETED | Có | Không trả qua normal access |
| PURGE_PENDING | Có | Không dùng cho normal task |
| HELD_FOR_PRESERVATION | Có | Hold không cấp quyền tái sử dụng |
| HARD_PURGED | Có thể còn copies/backup | Nguồn current DB không có record |
| ARCHIVED | Có | Chỉ đúng purpose/retention và quyền |
| UNKNOWN_LIFECYCLE | Không chắc | Fail-safe/review, không auto-include |

### 8.2. WHERE deleted_at IS NULL là một điều kiện, không là chính sách đầy đủ

Một hệ thống có thể có **legal holds, suspension, closed case, restricted purposes và retention** không thể tóm tắt bằng một cột. Data access layer nên sử dụng **current policy decision/DB view**; chỉ SQL WHERE phù hợp với trạng thái đã mô hình hóa thật.

### 8.3. Đừng để history table bypass

Temporal table, audit history, change log, CDC và previous versions có thể chứa dữ liệu đã xóa khỏi current table. A query “SELECT * FROM order_history WHERE actor=...” cần **quyền, purpose, retention và scope riêng**, không mặc định historical read như current read.

### 8.4. Legal hold không làm record active

Nếu record soft-deleted trước hold, hold chỉ có thể **ngăn disposition theo phạm vi hợp lệ**. Query status UI không được tự hiển thị record vì có hold; preserve và normal processing khác nhau.

## 9. Paging: LIMIT, OFFSET và keyset đúng mục đích

Pagination giảm **dữ liệu mỗi response**, nhưng cần thêm **authorization, sort deterministic, page-size cap, cumulative scope và stop conditions**.

### 9.1. LIMIT không tự bảo vệ

~~~sql
-- LIMIT nhỏ vẫn có thể trả dữ liệu sai tenant nếu thiếu filter.
SELECT order_ref, customer_email
FROM customer_orders
LIMIT 20;
~~~

Nếu chưa có tenant/action/purpose predicate, LIMIT chỉ làm số lượng exposed per call nhỏ hơn; attacker có thể lặp page requests để thu dataset lớn.

### 9.2. OFFSET pagination

~~~sql
SELECT o.order_ref, o.delivery_status, o.created_at
FROM customer_orders AS o
WHERE o.tenant_id = :trusted_tenant_id
  AND o.deleted_at IS NULL
ORDER BY o.created_at DESC, o.order_ref DESC
LIMIT :bounded_page_size OFFSET :bounded_offset;
~~~

**OFFSET** có thể tốn kém khi giá trị lớn và gây trang lệch khi data thay đổi giữa các requests. Cần **max page/offset, rate limits, authorized filters và deterministic ORDER BY**; không cho client tùy ý chọn cột nhạy làm sort.

### 9.3. Keyset pagination

~~~sql
-- Cursor gồm created_at và order_ref do server phát và ký/kiểm scope.
SELECT o.order_ref, o.delivery_status, o.created_at
FROM customer_orders AS o
WHERE o.tenant_id = :trusted_tenant_id
  AND o.deleted_at IS NULL
  AND (
      :cursor_created_at IS NULL
      OR (o.created_at, o.order_ref)
           < (:cursor_created_at, :cursor_order_ref)
  )
ORDER BY o.created_at DESC, o.order_ref DESC
LIMIT :bounded_page_size;
~~~

Keyset thường cải thiện efficiency cho deep pagination nếu có **index phù hợp và order stable**. Nhưng cursor phải được **bind với actor/tenant/filter/expiry**, không cho copy cursor của tenant khác hoặc sử dụng cursor sau khi quyền bị thu hồi. Với nullable sort keys, data types và mixed sort directions cần thiết kế so sánh riêng.

### 9.4. Không đưa raw PII vào cursor

Một cursor encode bằng Base64 nguyên email/ID tài khoản có thể bị đọc dễ dàng; Base64 không mã hóa. Dùng **opaque signed/encrypted cursor theo threat model**, không nhúng raw data thừa và đặt expiry/replay constraints.

## 10. Deterministic ORDER BY và dữ liệu có thể thay đổi

**LIMIT không có ORDER BY** không bảo đảm bạn nhận “20 bản ghi mới nhất” hay một thứ tự ổn định. Kết quả có thể khác khi query plan hoặc dữ liệu đổi.

### 10.1. Thứ tự phải nhất quán

Nếu ORDER BY created_at DESC nhưng nhiều row trùng timestamp, thêm **unique tie-breaker** như safe order_ref. Với pagination dài, có thể cần **snapshot/transaction consistency** để tránh bỏ/trùng bản ghi trong lúc data thay đổi.

### 10.2. Thay sort column theo user input

Một API nhận sort_by=customer_email rồi ghép trực tiếp vào SQL dễ có **SQL injection hoặc side-channel**; hãy allowlist **các sort keys phục vụ UI**. Một user không có quyền đọc income vẫn có thể suy thông tin nếu có thể sort/filter theo income; **điều kiện lọc và thứ tự cũng thuộc quyền truy vấn**, không chỉ output columns.

### 10.3. Không bắt query đọc toàn bộ khi không cần

Nếu UI chỉ cần 20 đơn đang mở, index phù hợp với **tenant/status/created_at** có thể tránh scan/sort quá rộng. Nhưng không tạo index chứa raw secrets nếu chúng không phục vụ truy vấn có quyền; index cũng có **storage copies và backup lifecycle**.

## 11. JOIN đúng scope: tránh fan-out và rò rỉ liên bảng

JOIN có thể vô tình tăng hàng trăm kết quả, kéo PII từ bảng liên quan hoặc tạo **cross-tenant leakage** nếu key không được ràng buộc đầy đủ.

### 11.1. Anti-pattern cross-tenant join

~~~sql
-- Sai: order_ref không nhất thiết unique toàn hệ thống.
SELECT o.order_ref, c.email
FROM customer_orders AS o
JOIN customers AS c
  ON c.customer_ref = o.customer_ref
WHERE o.tenant_id = :trusted_tenant_id;
~~~

Nếu customer_ref được tái sử dụng giữa tenants và JOIN thiếu c.tenant_id = o.tenant_id, query có thể lấy **email của tenant khác**. Một thiết kế tốt kết hợp **trusted tenant scope ở cả hai bên**, field projection và authorization.

~~~sql
-- Minh họa: JOIN theo composite tenant scope.
SELECT o.order_ref, o.delivery_status
FROM customer_orders AS o
JOIN customers AS c
  ON c.tenant_id = o.tenant_id
 AND c.customer_ref = o.customer_ref
WHERE o.tenant_id = :trusted_tenant_id
  AND o.deleted_at IS NULL
  AND c.deleted_at IS NULL
  AND o.order_ref = :authorized_order_ref;
~~~

Ví dụ không chọn c.email vì use case chỉ cần trạng thái. Nếu JOIN với customers không cần để kiểm điều kiện nào, **bỏ cả JOIN** có thể là cách tối thiểu nhất.

### 11.2. Dùng EXISTS thay JOIN khi chỉ cần chứng minh quan hệ

~~~sql
-- Không kéo columns của bảng access vào result-set.
SELECT o.order_ref, o.delivery_status
FROM customer_orders AS o
WHERE o.tenant_id = :trusted_tenant_id
  AND o.deleted_at IS NULL
  AND EXISTS (
      SELECT 1
      FROM customer_order_access AS a
      WHERE a.tenant_id = o.tenant_id
        AND a.order_ref = o.order_ref
        AND a.actor_ref = :authenticated_actor_ref
        AND a.can_read_status = TRUE
        AND a.revoked_at IS NULL
  )
ORDER BY o.order_ref DESC
LIMIT :bounded_page_size;
~~~

EXISTS hữu ích khi chỉ cần kiểm **quan hệ tồn tại** và tránh fan-out do nhiều access rows. Nhưng không phải mọi JOIN đều sai; chọn theo **query semantics, indexes và correctness**.

### 11.3. Kiểm cả aggregates sau JOIN

Một 1:N JOIN nhân bản order rows có thể làm SUM(amount) hoặc COUNT(*) sai. Query đúng dữ liệu nhưng sai phép tính dẫn đến business action sai, ví dụ giữ/thu tiền thừa. Dùng **pre-aggregation, distinct semantics có căn cứ hoặc EXISTS** khi thích hợp.

## 12. Aggregation: không phải cứ trả COUNT là vô hại

Analytics thường cần đọc nhiều rows để tạo aggregate. Query minimization cho analytics tập trung vào **result granularity, permitted dimensions, small-group handling, authorized source scope và retention**.

| Query/đầu ra | Rủi ro | Cách tiếp cận |
| --- | --- | --- |
| COUNT tất cả đơn theo tháng | Thường tương đối ít nhạy | Authorized aggregate + approved dimensions |
| COUNT theo email cụ thể | Xác nhận người có đơn hay không | Không cho unapproved identifier filter |
| SUM doanh thu nhóm rất nhỏ | Suy giá trị của một khách | Small-group suppression/threshold |
| GROUP BY user_id | Tạo dữ liệu theo cá nhân | Chỉ restricted purpose nếu hợp lệ |
| AVG thu nhập với n=1 | Tiết lộ giá trị cá nhân | Group sizing và query controls |
| Top-1 highest spender | Xác định cá nhân nhạy cảm | Category/access restrictions |
| Correlated repeated aggregates | Differencing/inference | Query auditing, budgets hoặc privacy-preserving method |
| COUNT trên deleted records | Lộ tồn tại record không nên dùng | Current lifecycle/purpose filter |

### 12.1. Ví dụ aggregate tối thiểu

~~~sql
-- Minh họa thống kê vận hành cho tenant được duyệt.
SELECT
    date_trunc('day', o.created_at) AS order_day,
    o.delivery_status,
    COUNT(*) AS order_count
FROM customer_orders AS o
WHERE o.tenant_id = :trusted_tenant_id
  AND o.deleted_at IS NULL
  AND o.created_at >= :approved_from
  AND o.created_at < :approved_to
GROUP BY date_trunc('day', o.created_at), o.delivery_status
ORDER BY order_day DESC, o.delivery_status
LIMIT :approved_bucket_limit;
~~~

Đây là query aggregate minh họa, chưa tự đáp ứng yêu cầu chống **small-group inference**; ứng dụng/reporting policy phải xem **những nhóm quá nhỏ, recipient và khả năng kết hợp nhiều truy vấn**.

### 12.2. Group suppression không tự đảm bảo privacy

Ngưỡng như “chỉ hiển thị nhóm có >= k records” có thể giảm nguy cơ trong một số tình huống nhưng **không là bảo đảm ẩn danh** khi query lặp, filter trùng lặp hoặc các nhóm có thành viên biết trước. Với analytics nhạy cảm, có thể cần **differential privacy/query budgets, restricted output review hoặc purpose-scoped access** tùy mục tiêu và chuyên môn.

### 12.3. Đừng dùng raw records ở app để tính count

Nếu chỉ cần tổng số đơn, ưu tiên **aggregate trong DB** thay vì SELECT hàng triệu rows sang app rồi COUNT. Điều này giảm exposure qua driver/heap/network, nhưng DB vẫn xử lý rows nguồn và cần authorization/query/resource controls.

## 13. Thời gian và độ chính xác: query đúng mốc cần thiết

Một báo cáo “số đơn giao trễ tuần này” không cần đọc toàn lịch sử 10 năm nếu không có mục đích. Khoảng thời gian là **một chiều tối thiểu hóa**, cần lấy từ task policy chứ không chỉ client.

### 13.1. Query bounded timeframe

~~~sql
SELECT
    o.order_ref,
    o.delivery_status,
    o.created_at
FROM customer_orders AS o
WHERE o.tenant_id = :trusted_tenant_id
  AND o.deleted_at IS NULL
  AND o.created_at >= :authorized_window_start
  AND o.created_at < :authorized_window_end
ORDER BY o.created_at DESC, o.order_ref DESC
LIMIT :bounded_page_size;
~~~

Dùng half-open intervals tránh vấn đề precision/boundary, nhưng phải xử lý **time zone normalization và DST** đúng nghiệp vụ. Time window phải được **validate và cap theo purpose**, không để user đưa mốc từ thời điểm khởi tạo hệ thống nếu role không được phép.

### 13.2. Giảm độ chi tiết khi phù hợp

Nếu mục đích là phân tích hiệu suất theo ngày, không cần trả timestamp millisecond của từng khách; dùng **day buckets** và aggregate hợp lệ. Tuy vậy coarse timestamps với nhóm nhỏ vẫn có thể suy luận cá nhân; đánh giá **output context**.

### 13.3. History retention khác query visibility

Có thể giữ một hồ sơ theo nghĩa vụ records nhưng không cho Support thường xem tất cả bản cũ. **Retained != authorized for current task**. Các query vào archive/temporal table cần **specialized access path**.

## 14. Row Level Security (RLS): lớp hỗ trợ, không thay projection

Một số hệ CSDL cung cấp **Row Level Security (RLS)** để thực thi điều kiện dòng tại DB. Nó hữu ích làm **defense in depth** chống query vô ý thiếu tenant, nhưng có **role/bypass/connection-context/operation semantics** phải hiểu rõ.

### 14.1. PostgreSQL-like ví dụ minh họa

~~~sql
-- Minh họa PostgreSQL; áp trên role/table/connection thật cần review kỹ.
ALTER TABLE customer_orders ENABLE ROW LEVEL SECURITY;

CREATE POLICY tenant_visible_orders
ON customer_orders
FOR SELECT
TO app_reader
USING (
    tenant_id = current_setting('app.current_tenant', true)::uuid
    AND deleted_at IS NULL
);

-- Một số deployment có thể cân nhắc FORCE ROW LEVEL SECURITY
-- để điều chỉnh hành vi table owner; không thay đánh giá superuser/
-- BYPASSRLS roles và thực tế quyền connection.
-- ALTER TABLE customer_orders FORCE ROW LEVEL SECURITY;
~~~

Giả định app được cấp role **app_reader** và thiết lập **trusted tenant context** đúng cách trong transaction. Nếu tenant context không có, phép so sánh với NULL nên không match rows; tuy nhiên **cách cast, lỗi khi context sai và quyền set context** phải được kiểm thử. Đừng tự xem custom GUC do client có thể đặt là boundary chắc chắn nếu không có cơ chế tin cậy.

### 14.2. RLS caveats cần biết

- **Superuser/BYPASSRLS** và một số **table owner** có thể không chịu cùng enforcement nếu không cấu hình đúng.
- **Connection pooling/session reuse** có thể làm rò tenant context; phải set/clear **transaction-scoped** theo thiết kế và test concurrent requests.
- **Security-definer functions, views, role switches, maintenance jobs và backup** có thể có semantics/bypass khác.
- RLS xử lý **rows**, không tự chọn **cột** cần cho task và không ngăn log raw result sau query.
- **UPDATE/INSERT/DELETE** cần xem **USING, WITH CHECK và action-specific policies**, không suy SELECT policy bao phủ mọi write.
- RLS không cấp phép **business purpose** nếu context không mang task/relationship và nguồn quyền đáng tin.
- Query planner, error messages, aggregates và side channels vẫn cần threat model.
- Migration/replica/BI accounts có thể dùng role rộng khác production app.

### 14.3. RLS và application query phải phối hợp

Một application có RLS vẫn nên query **explicit projection, bounded window, LIMIT và actor/task restrictions**. Một app role với RLS tenant-wide nhưng endpoint dành cho một đơn không được tự SELECT toàn bộ đơn của tenant rồi lọc JSON sau đó.

### 14.4. Kiểm RLS bằng negative tests

Dùng **hai tenants synthetic, hai roles, connection pool reuse, missing tenant context, parallel transactions, SECURITY DEFINER và maintenance role**, verify kết quả/deny. Không chỉ chạy một query đúng tenant rồi kết luận policy đã phủ hết.

## 15. Column privileges, security views và stored procedures

Một cách củng cố query minimization là giới hạn **quyền đọc cột** tại database, không chỉ trông vào convention rằng developer sẽ không dùng SELECT *.

### 15.1. Column-level grants

PostgreSQL-like minh họa:

~~~sql
-- Ví dụ giả định role chỉ có quyền những cột phục vụ status read.
REVOKE ALL ON TABLE customer_orders FROM app_status_reader;

GRANT SELECT (tenant_id, order_ref, delivery_status, delivery_eta_window, deleted_at)
ON TABLE customer_orders
TO app_status_reader;
~~~

Ở đây việc cấp quyền cả tenant_id/deleted_at có thể cần để áp predicate nhưng role vẫn có thể SELECT chúng trong phạm vi quyền; **column grants không tự bảo đảm một endpoint không đưa cột này cho client**. RLS và application projection vẫn cần. Quyền effective có thể đến từ **role inheritance, schema/table grants, views hoặc SECURITY DEFINER paths**, nên kiểm privileges thực và cả migration roles, không chỉ một câu GRANT/REVOKE.

### 15.2. Views làm read models

~~~sql
-- Read model chỉ gồm những field đã được duyệt cho tác vụ.
CREATE VIEW shipment_status_projection AS
SELECT tenant_id, order_ref, delivery_status, delivery_eta_window
FROM customer_orders
WHERE deleted_at IS NULL;
~~~

View giúp định danh **schema output ổn định**, nhưng không tự áp **actor/task-specific authorization**. Tùy database/version và chế độ **definer/invoker**, quyền đọc view và RLS có thể khác nhau; không tuyên bố view luôn kế thừa current-user permissions. Xác minh **effective privileges, security barriers khi cần, ownership, underlying policies và SQL function behavior**.

### 15.3. Stored procedures và database functions

Một procedure chỉ trả approved projection cho task có thể giúp **đóng bề mặt query**; tuy nhiên procedure chạy quyền nâng (security definer/owner), dynamic SQL, exception logging hoặc kết quả JSON tùy ý cũng có thể mở lỗ hổng. Hãy phân tách **resource authorization, caller identity, requested fields, safe error codes và function grants**.

### 15.4. Dynamic masking là lớp bổ sung

Nếu database trả **masked_email** nhưng application không cần email để trả status, vẫn nên **không SELECT email**. Dynamic masking có thể bảo vệ một số người xem, nhưng không thay **purpose, row authorization, encryption, output minimization** và có thể có bypass cho privileged roles, query functions hoặc aggregates theo sản phẩm.

## 16. Query plan, indexes và physical read footprint

Query minimization có **hai chiều**: dữ liệu được đưa ra khỏi database và phạm vi physical work DB phải thực hiện. Không có quan hệ một-một giữa hai chiều.

### 16.1. EXPLAIN và số row thực đọc

Một query SELECT 10 rows có thể **scan 10 triệu rows** để lọc/sort; một query aggregate trả 1 row có thể đọc toàn table. Index phù hợp, partition pruning, predicate pushdown và bounded time windows giúp giảm **I/O/CPU/spills/network**, nhưng không thay quyền business.

### 16.2. Chỉ số cần quan sát

| Signal | Gợi ý |
| --- | --- |
| Rows returned | Result-set boundary |
| Rows scanned/filtered | Phạm vi xử lý trong engine |
| Page reads/cache hits | I/O và cache pressure |
| Sort/hash spill bytes | Dữ liệu tạm trên disk |
| Execution time/p95 | Độ trễ và cạnh tranh |
| Network bytes to app | Exposure qua driver và truyền |
| Temp files used | Bản sao tạm cần quản lý/cleanup |
| Index usage | Query đang dùng đúng access path |
| Query fingerprint | Nhóm vấn đề không lưu raw parameter |
| Query cancellation/limits | Query resource budget được cưỡng chế |

### 16.3. EXPLAIN ANALYZE có thể thực thi query thật

Trên nhiều DB, **EXPLAIN** chỉ ước lượng plan, còn **EXPLAIN ANALYZE** thực thi câu truy vấn (có thể làm thay đổi dữ liệu với DML hoặc gọi functions có side effects). Không chạy với truy vấn thô/production PII một cách tùy tiện; giới hạn quyền và dùng môi trường/scope được phê duyệt. Plan text/statistics cũng có thể chứa **literals, identifiers hoặc cấu trúc nội bộ**, nên bảo vệ khi chia sẻ.

### 16.4. Predicate và index được thiết kế cùng nhau

Ví dụ index hỗ trợ truy vấn status theo tenant và thời gian:

~~~sql
-- Minh họa; đánh giá với workload/schema cụ thể trước khi tạo.
CREATE INDEX idx_orders_active_tenant_time_ref
ON customer_orders (tenant_id, created_at DESC, order_ref DESC)
WHERE deleted_at IS NULL;
~~~

Index này có thể giúp query active orders lấy pages theo tenant, nhưng **không tự cấp quyền**, và có thêm **storage/backup/change maintenance cost**. Một query dùng INDEX vẫn có thể rò rỉ nếu thiếu actor relationship hoặc purpose.

### 16.5. Không hy sinh security cho index-only optimization

Có thể thêm cột nhạy vào covering index để giảm heap access, nhưng việc index thêm dữ liệu tạo **bản sao trong storage và replication/backups** và không thay access policy. Quyết định phải cân nhắc **performance và classification**, không mặc định INCLUDE mọi field.

## 17. Query resource guards: timeout, caps và budgets

Một database account có quyền đọc dữ liệu lớn có thể vô tình chạy truy vấn không giới hạn. **Resource guards** giúp giảm blast radius và availability impact.

### 17.1. Các guardrail

- **Max rows/page size** tại API/repository; không tin user-supplied LIMIT.
- **Time window** phải có upper bound và purpose-specific default.
- **Statement timeout/deadline** trên read-only APIs nếu phù hợp.
- **Workload groups, concurrency/CPU/memory/temp budgets** theo database capabilities.
- **Pagination/cursor expiry và cumulative export limits**.
- **Read-only transaction/role** cho UI/analytics không cần write.
- **Cost-aware query review** trước khi chạy ad hoc exports.
- **Cancellation** để dừng query khi actor mất quyền hoặc workflow kết thúc, với caveats về async jobs.
- **Retry policy** không lặp vô hạn một truy vấn raw rất lớn.
- **Safe query fingerprint telemetry**, không log bind values PII.

### 17.2. Giới hạn mỗi page chưa ngăn bulk harvesting

Nếu page_size=100 nhưng một service có thể gọi 10.000 pages, tổng export vẫn lớn. Bổ sung **per-task record budgets, recipient limits, workflow approval, rate controls và anomaly monitoring**, nhất là tài khoản service/principal có scope rộng.

### 17.3. Timeout không phải cơ chế quyền

Statement timeout ngăn query chạy quá lâu, không chứng minh user có quyền đọc row/field được trả trước đó. Phải **authorization trước query và result projection**, không đổi quyền lấy performance.

## 18. Query minimization trong ORM và Java/Spring

Các ORM giúp thao tác nhanh nhưng có thể **load entire entity**, eager relationships, lazy-loading ngoài dự kiến hoặc serialize nested associations. Query minimization yêu cầu nhìn vào **SQL thực sự sinh ra**, không chỉ object cuối API trả.

### 18.1. Anti-pattern: lấy entity rồi tạo DTO sau

~~~java
// Anti-pattern: repository trả toàn entity chứa nhiều fields.
CustomerOrder order = orderRepository.findById(orderId)
    .orElseThrow();

// API cuối chỉ cần 2 fields nhưng ORM đã SELECT entity đầy đủ.
return new DeliveryStatusView(
    order.getDeliveryStatus(),
    order.getDeliveryEtaWindow()
);
~~~

Nếu entity có mapping nhiều cột, object/driver có thể đã nhận **PII/secret ngoài mục đích**. Các quan hệ EAGER, serialization, interceptors và audit listeners còn có thể đọc thêm dữ liệu.

### 18.2. Task-specific projection interface

Ví dụ dùng Spring Data-style projection (cú pháp mô phỏng cho mục đích học; cần đối chiếu version và entity mappings):

~~~java
public interface DeliveryStatusProjection {
    String getOrderRef();
    String getDeliveryStatus();
    String getDeliveryEtaWindow();
}

public interface OrderReadRepository
        extends org.springframework.data.repository.Repository<CustomerOrder, Long> {

    @org.springframework.data.jpa.repository.Query("""
        select o.orderRef as orderRef,
               o.deliveryStatus as deliveryStatus,
               o.deliveryEtaWindow as deliveryEtaWindow
          from CustomerOrder o
         where o.tenantId = :tenantId
           and o.orderRef = :orderRef
           and o.deletedAt is null
        """)
    java.util.Optional<DeliveryStatusProjection> findStatus(
        @org.springframework.data.repository.query.Param("tenantId") String tenantId,
        @org.springframework.data.repository.query.Param("orderRef") String orderRef
    );
}
~~~

**Cảnh báo:** ví dụ minh họa chọn cột, nhưng chưa bao gồm **actor relationship/case-specific authorization** và chưa chứng minh tenantId là trusted. Production cần service-layer policy hoặc DB-enforced scope, kiểm SQL thật phát sinh và quyền role. Không coi interface projection tự xử lý cross-tenant access.

### 18.3. JDBC projection với truy vấn đã xác minh scope

~~~java
import java.util.Map;
import org.springframework.jdbc.core.namedparam.NamedParameterJdbcTemplate;
import org.springframework.jdbc.core.namedparam.MapSqlParameterSource;

record OrderStatus(String orderRef, String status, String etaWindow) {}

final class OrderStatusReader {
    private final NamedParameterJdbcTemplate jdbc;

    OrderStatusReader(NamedParameterJdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    java.util.Optional<OrderStatus> findAuthorizedStatus(
            String trustedTenantRef,
            String authenticatedActorRef,
            String authorizedOrderRef) {

        String sql = """
            SELECT o.order_ref, o.delivery_status, o.delivery_eta_window
              FROM customer_orders o
             WHERE o.tenant_id = :tenant
               AND o.order_ref = :order
               AND o.deleted_at IS NULL
               AND EXISTS (
                    SELECT 1
                      FROM customer_order_access a
                     WHERE a.tenant_id = o.tenant_id
                       AND a.order_ref = o.order_ref
                       AND a.actor_ref = :actor
                       AND a.can_read_status = TRUE
                       AND a.revoked_at IS NULL
               )
             LIMIT 1
            """;

        var params = new MapSqlParameterSource()
            .addValue("tenant", trustedTenantRef)
            .addValue("order", authorizedOrderRef)
            .addValue("actor", authenticatedActorRef);

        return jdbc.query(sql, params, rs -> rs.next()
            ? java.util.Optional.of(new OrderStatus(
                rs.getString("order_ref"),
                rs.getString("delivery_status"),
                rs.getString("delivery_eta_window")))
            : java.util.Optional.empty());
    }
}
~~~

Các parameter **trustedTenantRef/authenticatedActorRef** cần đến từ identity service đáng tin; **authorizedOrderRef** phải gắn với task/client request đã kiểm. Đây là mẫu projection với EXISTS, nhưng việc cấp quyền thực tế có thể yêu cầu **purpose, time window, actor role và source classification** ngoài các trường ví dụ.

### 18.4. Lazy loading và serialization

Một entity có collection LAZY vẫn có thể bị truy vấn khi **serializer gọi getter**, GraphQL resolver, logging toString hoặc mapper truy cập relationship. Unit test chỉ nhìn JSON cuối không đủ: cần **SQL statement capture với dữ liệu synthetic**, verify không query cột/bảng ngoài scope.

### 18.5. Pageable và count query

Một **Page** ở ORM có thể chạy **COUNT(*)** thêm để biết tổng trang, đôi khi đắt hoặc tiết lộ total count. Nếu UI chỉ cần “có trang tiếp” có thể chọn **Slice/keyset + pageSize+1** khi phù hợp. Nhưng count query vẫn có quyền và performance semantics riêng; không phải lúc nào bỏ count cũng đúng business requirement.

## 19. N+1 và overfetch: hai cực cần cân bằng

Trong ORM/GraphQL, **N+1 queries** xảy ra khi lấy list rồi cho mỗi item lại query riêng, gây latency và load. Một giải pháp vội là JOIN FETCH toàn bộ graph hoặc SELECT * tất cả relationships; điều đó có thể **overfetch dữ liệu nhạy cảm**.

### 19.1. Thiết kế batching có mục đích

- Xác định **fields và related objects** UI thực sự yêu cầu.
- Dùng **batch SELECT các record refs được phép**, query đúng projection.
- Giới hạn **tenant scope, list length, max batch size**.
- Với GraphQL DataLoader, key phải có **tenant/authz context**, tránh cross-user/tenant cache.
- Chọn JOIN/EXISTS/pre-aggregation phù hợp để tránh **row multiplication**.
- Không giải N+1 bằng cách trả **toàn customer history** nếu chỉ cần 3 status fields.
- Theo dõi **number of queries + rows/bytes returned + sensitive columns touched**, không chỉ latency.

### 19.2. DTO projection là contract bảo mật

Một DTO không nên lấy từ entity rồi “xóa bớt” trước khi trả nếu query vẫn overfetch. DTO nên được cấp bởi **repository projection**, với field list được test. Khi thêm field mới, **review data classification và purpose** trước khi cập nhật projection.

### 19.3. Cache của DataLoader có phạm vi

Một cache per-request thường giảm N+1, nhưng nếu key chỉ là **order_ref** mà dữ liệu thuộc nhiều tenants, có thể trả nhầm object. Key cần **trusted tenant, actor/task scope và source/version** tùy chính sách; không đưa raw secret vào cache keys/logs.

## 20. REST, GraphQL và field selection từ client

Frontend thường cần subset fields; một API có thể hỗ trợ **field selection** nhưng không nên để user tự lấy bất kỳ database column nào.

### 20.1. REST endpoint cụ thể

Thay vì một endpoint **GET /customers/{id}?include=all**, có thể có endpoint **GET /orders/{safe_ref}/status** chỉ trả status view. Backend kiểm ownership/tenant và query đúng projection. Endpoint cho finance/billing là workflow riêng, không chia chung một response kiểu full customer profile.

### 20.2. GraphQL selection set không thay security

GraphQL cho client chỉ định fields trong query; nhưng server resolver có thể dùng **SELECT * hoặc full ORM entity** rồi field masking ở JSON. Ngoài ra **nested selections, fragments, aliases và introspection** có thể khiến truy xuất các fields khác. Server phải **authorize field/object, build projection theo selection hợp lệ, cap depth/complexity, tenant filter và batch safely**.

### 20.3. Không tự map tên field client vào SQL

~~~text
Anti-pattern:
SQL = "SELECT " + client_fields + " FROM customers WHERE ..."

Safer approach:
requested_fields -> server allowlisted API field codes
                -> approved DB columns/projection for actor and task
                -> bound parameters for values
                -> SQL builder that never accepts raw identifiers
~~~

Parameter binding không bind trực tiếp SQL identifier names theo cách bind values; cần **hard-coded allowlist** và SQL builder đáng tin. Query aliases không tự làm dữ liệu an toàn.

### 20.4. API response filtering không thay source filter

Một middleware strip field ở response giúp defense in depth, nhưng nếu repository đã query raw secret vào JVM heap thì data minimization tại nguồn chưa đạt. Cần **query-level projection**, access checks và response validation cùng nhau.

## 21. Dynamic filters và search queries

Search endpoints có thể nhận **q, filters, sort, date_range, facets**. Một endpoint linh hoạt quá mức có thể cho user khám phá dữ liệu không được đọc trực tiếp.

### 21.1. Filter và sort cũng là quyền

User không được xem **internal_fraud_flag** thì không nên được filter bằng internal_fraud_flag=true rồi suy khách nào bị gắn cờ. Một field không xuất trong SELECT vẫn có thể **rò qua WHERE, ORDER BY, COUNT, error hoặc timing**. Policy cần quyết định **allowed searchable/filterable/sortable dimensions theo task**.

### 21.2. Search result minimization

Trả **title/short safe snippet/status và approved safe refs**; không trả full document, raw OCR text, hidden metadata và toàn bảng facets chỉ để làm autocomplete. Highlighted snippets có thể vẫn chứa PII; cần **content-aware redaction/field projection**.

### 21.3. Pagination không hợp thức crawling

Limit=20 nhưng không hạn requests/filters vẫn cho download toàn dữ liệu. Với danh sách CONFIDENTIAL, xác định **purpose scope, rate/cumulative budgets, export approval và recipient**; không đẩy mọi quyết định sang API gateway rate limiting.

### 21.4. Full-text index và materialized search results

Một search index chứa text đã normalized, tokenized hoặc embedded vẫn có thể **phản ánh dữ liệu nguồn**; có thể tồn tại khi source soft-deleted. Query chỉ được truy cập **authorized chunks/current document state**, và index/caches/backups cần data lifecycle.

## 22. Query minimization cho background jobs, ETL và bulk export

Batch/ETL có thể cần đọc nhiều records, nhưng phải có **business purpose, bounded scope, field allowlist, checkpoint, recipient và retention** chứ không phải quyền “internal service”.

### 22.1. Các bước thiết kế

1. Xác định **task, owner, expiry, approved record classes**.
2. Áp **trusted tenant/partition/time windows** và lifecycle predicates.
3. Dùng **cursor/keyset hoặc streaming** đúng mô hình transaction/consistency.
4. Chỉ SELECT **required columns**; không full ORM entities.
5. Áp **row/field counts và output byte budgets**.
6. Với external recipient, dùng **separate export projection** và processor/region review.
7. Giới hạn **staging files, temp tables, object storage, queue, DLQ và retries**.
8. Register **export artifact/recipient/copy lineage**.
9. Theo dõi **actual rows/bytes transferred**, không chỉ job status.
10. Expire/dispose exports theo approved retention/hold; xử lý errors/partial exports.
11. Nếu source bị xóa/thu quyền trong lúc job chạy, có **cancel/revalidate/reconcile**.
12. Test restore/replay không tự xuất lại dữ liệu đã xóa.

### 22.2. Streaming giảm memory nhưng không giảm tổng exposure tự động

Một streaming query có thể giúp không giữ 1 triệu rows cùng lúc trong memory; nếu gửi cả 1 triệu ra CSV thì **tổng dữ liệu nhận vẫn không giảm**. Cần purpose, recipient, cumulative budget và field projection. Streaming chỉ là một lựa chọn quản lý tài nguyên.

### 22.3. Export luôn là hành động riêng

Có quyền đọc từng đơn hàng không tự cho phép **bulk export toàn tenant**. Thiết kế **EXPORT authorization** độc lập với READ, có yêu cầu approval, max count, destination và evidence khi cần. Không để client gọi GET pagination hàng nghìn lần để bypass export policy.

## 23. Analytics queries, small groups và privacy-preserving results

Phân tích dữ liệu thường hợp lệ khi dùng aggregate; nhưng kết hợp nhiều queries hoặc hiển thị nhóm nhỏ có thể **suy dữ liệu cá nhân**.

### 23.1. Data minimization trước analytics

- Loại **direct identifiers** trước khi dữ liệu rời trusted processing domain nếu không cần.
- Chỉ chọn **allowed measures và dimensions**, lọc đúng time/purpose.
- Tránh **GROUP BY individual ID/email** trong dashboard chung.
- Giới hạn **drill-down** vào raw records theo quyền riêng.
- Với nhóm nhỏ, cân nhắc **suppression, noise/query privacy budget hoặc restricted analyst review** tùy threat model.
- Kiểm **multi-query differencing**, không chỉ từng SELECT riêng.
- Materialized views/data marts có **classification, owner, lineage và retention** riêng.
- Query results được xuất sang BI/SaaS phải theo **recipient và approved field policy**.

### 23.2. Không coi aggregate luôn PUBLIC

Một dashboard có 1 người trong nhóm hiếm có thể gần như tiết lộ giá trị của họ. Các dữ liệu đã aggregated vẫn cần đánh giá **small-cell, joinability và background knowledge**, không mặc định hạ nhãn khi không có raw email.

### 23.3. Ví dụ count có filter đúng thời gian

~~~sql
SELECT
    o.delivery_status,
    COUNT(*) AS total_orders
FROM customer_orders AS o
WHERE o.tenant_id = :trusted_tenant_id
  AND o.deleted_at IS NULL
  AND o.created_at >= :approved_start
  AND o.created_at < :approved_end
GROUP BY o.delivery_status;
~~~

Output cần được kiểm theo **recipient/small-group policy**. Truy vấn không chứa PII trực tiếp trong result, nhưng source rows có thể nhạy và điều kiện lọc phải nằm trong quyền được duyệt.

## 24. AI, RAG, model tools và query minimization

Một AI assistant có quyền gọi database hoặc search service có thể yêu cầu **SELECT * FROM customers** khi user chỉ hỏi tình trạng đơn. System prompt “không tiết lộ PII” không thay **field/row query controls**.

### 24.1. Bảng tối thiểu hóa công cụ

| Tool/query | Rủi ro | Thiết kế |
| --- | --- | --- |
| get_customer_full_profile | Full entity đi vào model context | get_shipment_status_projection |
| search_all_tickets | Cross-tenant, unrelated notes | search_authorized_case_summaries |
| run_arbitrary_sql | Model chọn cột/condition nhạy | Approved query templates/tool API |
| get_document_raw | Whole PDF và OCR layer | approved_excerpt_by_scope |
| list_all_orders | Bulk data qua tool | Bounded authorized list with fields |
| get_payment_details | Secrets/financial PII | get_payment_status_code |
| run_analytics | Small-group inference | Approved aggregate/report policy |
| fetch_rag_chunks | Deleted/unlicensed/unauthorized documents | Filter ACL/status before model |

### 24.2. Query tool không tự tin cậy vì model yêu cầu

Backend xác minh **actor, task, resource, tenant, current status, allowed fields/rows và recipient/provider** trước thực thi. Model có thể bị prompt injection hoặc tạo SQL không hợp lệ. SQL text do model sinh không nên được thực thi trực tiếp trên production data stores với quyền rộng; nếu có use case text-to-SQL được duyệt, cần **schema allowlist, query parser/validator, read-only constrained role, row/column policies, limits, approval và results minimization**.

### 24.3. RAG retrieval cũng là query

Vector search cần **tenant/record ACL, label/category filter, source state và purpose** trước/ sau retrieval. Top-k nhỏ không bảo đảm đúng quyền; một chunk RESTRICTED cũng là quá nhiều nếu user không được đọc. Metadata của chunk và embeddings có thể linkable; phải quản lý **index backup và deletion propagation**.

### 24.4. Model không cần raw query logs

Khi model call lỗi, không dump **SQL params, full result rows, prompts/tool output** vào APM. Dùng safe query fingerprint, count, allowed column codes, latency và policy decision; raw evidence chỉ qua restricted incident workflow nếu thật sự cần.

## 25. Cache, replicas, materialized views và kết quả truy vấn được lưu

Một query đã được tối thiểu hóa vẫn có thể tạo **cache và copies**. Một query quá rộng càng làm các bản sao downstream nguy hiểm.

### 25.1. Cache key phải chứa scope

| Cache | Rủi ro | Kiểm soát |
| --- | --- | --- |
| Application cache | Result tenant A trả cho B | Trusted tenant/actor/task scope, TTL |
| ORM first/second-level cache | Entity đầy đủ ở memory | Cache only authorized projection, entity exposure review |
| CDN/API cache | User khác nhận response có PII | Private/no-store hoặc key authorization semantics |
| Query result cache | Ad hoc report còn dữ liệu cũ | Classification/retention/ACL |
| Materialized view | Raw source snapshot không cập nhật deletion | Refresh/reconcile, ownership/expiry |
| Search/vector index | Indexed deleted/stale rows | Source-version ACL/deletion guard |
| Read replica | Replication of sensitive DB data | IAM, key/region, retention |
| BI extract | CSV/dashboard xuất ra SaaS | Processor approval and copy lineage |

### 25.2. Cache invalidation khi quyền đổi

Khi user bị thu hồi vai trò hoặc order bị soft-deleted, cache result cũ có thể vẫn chứa status/PII. Cần **versioned/TTL/cancellation, invalidation events, recheck before serving** tùy risk. Không dùng “đã áp WHERE deleted_at IS NULL ở DB” để chứng minh API cache không trả record cũ.

### 25.3. Materialized view có lifecycle riêng

Một report table chứa contact information từ tháng trước có thể vẫn tồn tại sau khi source xóa/correct. Cần **source-to-derivative lineage, refresh/rebuild rules, current access và retention**, không chỉ đổi SQL nguồn.

## 26. Logs, SQL parameters, query telemetry và exception paths

Query minimization không kết thúc khi nhận rows. Một truy vấn có thể vô tình đưa **PII trong SQL bind values, result rows, exception messages hoặc slow-query logs**.

### 26.1. Log query metadata an toàn

| Nên xem xét ghi | Tránh ghi mặc định |
| --- | --- |
| Approved query template/fingerprint | Raw SQL có interpolated user data |
| Repository operation code | Raw customer identifier/email/phone |
| Table category code theo policy | Full rows/result serialization |
| Row count/byte size bucket | Access tokens, payment details |
| Latency/error class | SQL bind parameters có PII |
| Tenant safe ref trong audit có scope | Customer names/full paths |
| Policy/version/decision code | User-provided SQL text |
| Statement timeout/cancel status | Full connection string có secret |

### 26.2. DB driver/ORM instrumentation cũng có logging

Ứng dụng không log SQL nhưng **ORM debug, driver, DB slow-query, profiler, distributed trace và error middleware** có thể lưu query literals hoặc parameters. Cần kiểm **actual runtime config và test với synthetic sensitive markers**; không giả “đã bật parameterized SQL nên không log PII”.

### 26.3. COUNT query có thể là sensitive signal

Ngay cả khi response chỉ trả số bản ghi, việc **filter theo email hoặc nhóm hiếm** có thể tiết lộ thông tin. Audit nên ghi **safe operation code và query policy**; không dump raw filter value để investigator dễ tra.

### 26.4. Exceptions không nên lộ SQL data

Constraint violations, conversion errors và SQLState may include **table/column names, rejected values hoặc query fragments** tùy engine/driver. Public error nên là **safe code**, internal metadata log có scope; không tự lưu toàn stack/params trong general log.

## 27. CDC, audit history và event-driven data copies

Change Data Capture (CDC), write-ahead logs, Kafka topics, outbox events, audit tables và event replays có thể tái tạo **dữ liệu nhiều hơn kết quả query**.

### 27.1. CDC là một loại query/copy surface

Một connector CDC đọc **full row before/after values** để đồng bộ cache, search hoặc warehouse. Nếu mục đích của bên nhận chỉ cần status, nên có **field-level projection/event contract** ở publisher/transformer đáng tin. Không gửi password_hash, identity_document hoặc personal_contact tới consumer không cần.

### 27.2. Schema evolution không tự được phép

Một cột mới bổ sung vào database có thể xuất hiện trong **CDC payload tự động** nếu connector bắt all columns. Khi schema đổi, cần **schema registry/producer contract/consumer allowlist và DLP tests**. UNKNOWN field phải drop/review, không tự mirror vào toàn bộ event stream.

### 27.3. Backfill và replay

Khi rebuild search hoặc stream processing, một replay từ old snapshots có thể hồi sinh **soft-deleted/corrected/expired records**. Rebuild phải **apply current deletion/correction/label/ACL ledger**, có tenant/purpose scope và copy inventory.

### 27.4. Audit trail không cần full before/after PII

Một state-change audit có thể ghi **safe record ref, actor, state enum transition, timestamp, policy version và reason code**. Nếu có nghĩa vụ giữ raw evidence, dùng **restricted evidence store và scoped retention**, không biến general audit table thành bản sao full CustomerEntity.

## 28. Data deletion và retention ở mức query

Một record giữ theo legal/records obligations vẫn có thể **không còn được phép sử dụng trong API, AI, analytics**. Query minimization góp phần chặn ordinary use bằng cách đặt **lifecycle predicates và purpose gates** đúng vị trí.

### 28.1. Trạng thái cần phân biệt

| Trạng thái | Ý nghĩa | Hành vi query |
| --- | --- | --- |
| ACTIVE | Còn purpose và quyền xử lý | Approved read projection |
| RESTRICTED_FOR_PURPOSE | Chỉ một tác vụ đặc biệt | Deny normal reads |
| SOFT_DELETED | Ẩn khỏi use bình thường | Exclude |
| DELETION_REQUESTED | Chờ xử lý xóa/copy | Exclude/limit theo policy |
| HOLD_PRESERVED | Giữ theo scoped authority | Restricted preservation, not general query |
| ARCHIVED | Không còn trong active workflow | Dedicated approved path |
| PURGED | Current source removed | Không lấy từ old caches/replays |
| UNKNOWN | Không đủ lifecycle evidence | Fail-safe or review |

### 28.2. Nếu query quên filter lifecycle

Một developer có thể viết **SELECT * FROM orders WHERE tenant_id=:tenant** mà quên deleted_at. RLS/default scopes/views có thể hỗ trợ, nhưng vẫn cần test **all read paths: REST, GraphQL, batch, BI, AI tool, admin console, full-text search và export**.

### 28.3. Xóa trên primary không xóa derived copies

Nếu query cũ đã tạo BI extract, cache, vector index, CSV hoặc backup, việc thêm WHERE deleted_at IS NULL không xóa dữ liệu lịch sử. Data lifecycle cần **lineage/disposition/restore reconciliation**, với bằng chứng cho từng loại copy. Không claim “đã xóa hoàn toàn” chỉ vì query hiện tại không trả record.

### 28.4. Tránh dùng hold làm điều kiện SELECT public

Một bản ghi có hold vẫn phải được xử lý theo **current access rights**; hold không tạo quyền đọc. Kết hợp **retention state và authorization purpose**; không dùng **OR legal_hold = TRUE** để bỏ qua deleted_at trong application query.

## 29. Policy-as-code cho Query minimization

YAML sau là **registry chính sách minh họa**, không phải cấu hình PostgreSQL, Spring Security, ORM, Apache Ranger hay engine DLP cụ thể. Một file YAML không tự lọc rows: cần **adapter/policy enforcement, trusted identities, database grants, repository tests và runtime verification**.

~~~yaml
policy_id: database-query-minimization-v3
policy_version: 3
state: APPROVED_POLICY
service: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
chapter: Database
topic: Query minimization

sources_of_truth:
  identity: verified-current-actor-and-tenant-context
  task: approved-business-task-registry
  authorization: current-record-action-and-relationship-policy
  classification: versioned-field-label-and-category-registry
  source_catalog: trusted-database-table-column-data-inventory
  retention: reviewed-record-class-purpose-retention
  legal_hold: authorized-scoped-hold-ledger
  recipients: approved-api-analytics-ai-and-export-recipients

defaults:
  unknown_actor_tenant_or_purpose: DENY
  unverified_record_relationship: DENY
  unknown_column_or_category: DROP_AND_REVIEW
  soft_deleted_or_expired_source: EXCLUDE_NORMAL_READ
  missing_classification: RESTRICT_AND_REVIEW
  dynamic_sql_from_client_fields: DENY
  select_star_for_sensitive_models: DENY
  unbounded_result_set: DENY
  unrestricted_aggregate_filters: DENY
  source_error_must_not_return_raw_payload: true
  output_not_in_approved_projection: DROP_AND_REVIEW
  logging_of_raw_sql_bind_parameters: PROHIBITED

query_contracts:
  - id: customer_shipment_status
    owner_ref: approved-shipment-owner
    purpose_ref: explain-current-delivery-status
    actor_rule: current_customer_or_assigned_support_case
    approved_source: customer_orders
    allowed_fields:
      - order_ref
      - delivery_status
      - delivery_eta_window
    required_filters:
      - trusted_tenant
      - authorized_order_ref
      - current_actor_relationship
      - not_soft_deleted
      - current_purpose
    forbidden_categories:
      - authentication_secret
      - identity_document
      - unrelated_customer_history
    pagination:
      mode: SINGLE_AUTHORIZED_RESOURCE
      maximum_rows: 1
    allowed_recipients:
      - approved-status-api
    audit:
      allowed:
        - safe_task_ref
        - safe_order_ref
        - allowed_field_codes
        - policy_version
        - row_count
        - safe_outcome_code
      raw_row_or_sql_parameter_log: false

  - id: support_open_case_list
    owner_ref: approved-support-data-owner
    purpose_ref: assigned-ticket-triage
    actor_rule: active_assigned_support_agent
    approved_source: support_cases
    allowed_fields:
      - case_safe_ref
      - case_status
      - updated_at
      - priority_code
    required_filters:
      - trusted_tenant
      - current_case_assignment
      - permitted_lifecycle_state
    forbidden_categories:
      - full_personal_contact
      - identity_document
      - authentication_secret
    pagination:
      mode: KEYSET
      max_page_size: 50
      cursor_tied_to_actor_tenant_filters_and_expiry: true
      approved_order_by:
        - updated_at_desc
        - case_safe_ref_desc
    cumulative_export_requires_separate_approval: true

  - id: daily_delivery_metrics
    owner_ref: approved-operations-analytics
    purpose_ref: aggregate-delivery-performance
    actor_rule: authorized-operations-analyst
    approved_source: customer_orders
    allowed_fields:
      - delivery_status
      - order_day
      - order_count
    required_filters:
      - trusted_tenant
      - approved_time_window
      - permitted_lifecycle_state
    aggregation:
      measures: [COUNT]
      dimensions: [order_day, delivery_status]
      forbid_individual_identifier_filter: true
      small_group_review_policy_ref: approved-aggregate-disclosure-controls
    allowed_recipients:
      - approved-internal-operations-dashboard

  - id: shipment_partner_export
    owner_ref: approved-shipping-data-owner
    purpose_ref: active-shipment-delivery
    actor_rule: authorized-export-service
    approved_source: shipment_contact_projection
    allowed_fields:
      - shipment_safe_ref
      - approved_delivery_contact_fields
    required_filters:
      - current_shipments_for_approved_processor
      - trusted_tenant_and_partner_relationship
      - approved_time_window
    special_controls:
      - recipient_tenant_region_and_contract_check
      - record_and_field_count_budget
      - separate_export_action_authorization
      - time_bounded_delivery_artifact
      - downstream_copy_inventory_and_cleanup
    default_response: DENY_IF_SCOPE_UNVERIFIED

database_controls:
  use_parameter_binding_for_values: true
  allowlisted_identifiers_and_sort_fields_only: true
  least_privilege_table_column_grants: true
  row_level_security_where_supported: true
  current_tenant_context_verified_per_transaction: true
  security_definer_and_owner_bypass_review: true
  restricted_admin_and_maintenance_roles: true
  no_raw_entity_cache_for_minimal_api_paths: true
  query_plan_review_with_synthetic_data: true
  bounded_time_and_rows: true

data_lifecycle:
  source_status_and_purpose_checked_before_read: true
  legal_hold_does_not_grant_normal_access: true
  query_result_caches_inherit_label: true
  exports_search_indexes_and_cdc_get_copy_lineage: true
  current_deletion_acl_labels_reapplied_on_restore: true
  no_claim_of_physical_deletion_from_filtered_query: true

observability:
  log_only:
    - query_contract_id
    - policy_version
    - safe_actor_and_tenant_refs_when_approved
    - row_count
    - selected_field_codes
    - latency_bucket
    - safe_error_code
    - result_size_bucket
  never_log:
    - raw_personal_identifiers
    - authentication_secrets
    - payment_tokens
    - full_sql_bind_values
    - full_sensitive_result_rows
    - raw_query_text_from_user

testing:
  required:
    - projection_fields
    - tenant_cross_boundary
    - actor_relationship
    - deleted_and_archived_state
    - connection_pool_context_isolation
    - privileged_role_bypass_review
    - pagination_cumulative_export
    - filter_sort_inference
    - sensitive_logs_and_cache
    - legitimate_task_accuracy
    - query_plan_budgets_and_regression
    - restore_and_cdc_replay

review_triggers:
  - new_column_json_key_or_relation
  - new_tenant_or_actor_role
  - new_repository_method_or_query_tool
  - new_orm_graphql_rest_projection
  - new_export_analytics_ai_recipient
  - source_lifecycle_retention_or_hold_change
  - new_search_cache_cdc_or_replica
  - database_policy_view_role_or_pooling_change
  - sensitive_query_or_disclosure_incident
~~~

### 29.1. Policy là intent, query là thực thi

Một khai báo allowed_fields=delivery_status không chứng minh SQL thật chỉ SELECT delivery_status. **SQL logging an toàn/statement inspection, repository integration tests, grants/RLS validation và result-boundary checks** cần xác minh implementation đúng với contract.

### 29.2. Lớp kiểm soát có thể khác nhau theo role

Service account cho migration/backup có thể cần đọc rộng, nhưng API service cho status UI không cần. Dùng **least-privileged credentials/roles riêng và network/runtime deployment boundaries**, không dùng một superuser connection pool cho mọi use case rồi hy vọng developers không gọi SELECT *.

### 29.3. Exceptions không làm mất ranh giới

Một investigation đặc biệt có thể cần full record dưới **case-scoped authority, restricted environment, purpose, duration, owner, reviewer, audit và cleanup**. Không mở biến **includeSensitive=true** cho mọi endpoint hoặc chuyển toàn ORM sang eager loading.

## 30. Pseudocode: chỉ xây query từ projection được phép

Pseudocode sau minh họa **server-side query construction** với **trusted task/tenant/actor, allowlisted columns, lifecycle state và bound params**. Đây không phải SQL builder production; cần thêm handling SQL dialect, transactions, nulls, role policy, concurrency và compliance thực.

~~~python
APPROVED_STATUS_COLUMNS = (
    "o.order_ref",
    "o.delivery_status",
    "o.delivery_eta_window",
)


def load_minimal_order_status(actor, order_ref, task_ref, services):
    identity = services.identity.require_authenticated(actor)
    task = services.tasks.resolve_current_task(task_ref, identity)

    if task is None or task.type != "ORDER_STATUS_VIEW":
        return {"decision": "DENY", "reason": "task_unavailable"}

    contract = services.query_contracts.active_for(task.type)
    if contract is None:
        return {"decision": "REVIEW", "reason": "query_contract_missing"}

    resource = services.catalog.current_resource(
        order_ref, tenant_scope=identity.tenant_safe_ref
    )
    if resource is None or resource.lifecycle_state != "ACTIVE":
        return {"decision": "DENY", "reason": "resource_unavailable"}

    if not services.authorization.can_read_fields(
        actor=identity,
        task=task,
        resource=resource,
        fields=contract.approved_fields,
        purpose=contract.approved_purpose,
    ):
        return {"decision": "DENY", "reason": "no_authority"}

    if not services.classification.fields_verified_for_contract(
        resource, contract
    ):
        return {"decision": "REVIEW", "reason": "classification_unverified"}

    # Không sử dụng columns từ user input; đây là danh sách server-owned.
    columns = APPROVED_STATUS_COLUMNS
    if not services.query_schema.columns_match_contract(columns, contract):
        return {"decision": "DENY", "reason": "unexpected_projection"}

    sql = """
      SELECT o.order_ref, o.delivery_status, o.delivery_eta_window
      FROM customer_orders o
      WHERE o.tenant_id = :tenant
        AND o.order_ref = :order
        AND o.deleted_at IS NULL
        AND EXISTS (
          SELECT 1
          FROM customer_order_access a
          WHERE a.tenant_id = o.tenant_id
            AND a.order_ref = o.order_ref
            AND a.actor_ref = :actor
            AND a.can_read_status = TRUE
            AND a.revoked_at IS NULL
        )
      LIMIT 1
    """
    params = {
        "tenant": identity.tenant_safe_ref,
        "order": resource.safe_ref,
        "actor": identity.actor_safe_ref,
    }

    # Driver/API thực phải bind params, không format SQL bằng chuỗi.
    rows = services.database.read_only_bound_query(sql, params, max_rows=1)
    if len(rows) > 1 or any(
        field not in contract.approved_fields for row in rows for field in row
    ):
        return {"decision": "DENY", "reason": "result_contract_violation"}

    services.audit.metadata_only(
        contract_ref=contract.safe_ref,
        actor_ref=identity.actor_safe_ref,
        resource_ref=resource.safe_ref,
        allowed_field_codes=contract.approved_fields,
        row_count=len(rows),
        decision="ALLOW",
    )
    return {"decision": "ALLOW", "rows": rows}
~~~

### 30.1. Vì sao kiểm scope nhiều lớp?

Một bảng access có thể stale, role database có thể cấu hình sai hoặc actor bị thu quyền sau khi query. Khi dữ liệu và action nhạy, cần **current source-of-truth permission, row guards và output revalidation** theo risk; một SQL query không thể giải quyết mọi race xuyên hệ thống.

### 30.2. Không đưa params vào audit

Params có thể chứa **order_ref linkable hoặc filter nhạy cảm**. Audit chỉ lưu **safe refs/codes trong scope**, time, policy version, decision và row count. Nếu cần forensic detail, đi qua kho evidence riêng có quyền; đừng log full parameter map.

### 30.3. Deny không có nghĩa trả thêm thông tin

Một reason như resource_not_found_vs_out_of_tenant có thể tạo **enumeration side channel** nếu trả cho client. Public response có thể dùng safe generic unavailable message, trong khi security audit nội bộ ghi reason code có quyền.

## 31. Pseudocode: pagination và export budgets

Query trả từng page vẫn có thể bị dùng để xuất cả dataset. Một budget gắn **actor/task/tenant/recipient** giúp giới hạn tổng lượng dữ liệu được chuyển.

~~~python
def fetch_scoped_case_page(actor, task_ref, cursor_token, services):
    identity = services.identity.require_authenticated(actor)
    task = services.tasks.current_approved_task(task_ref, identity)
    if task is None:
        return {"decision": "DENY"}

    contract = services.contracts.get("SUPPORT_OPEN_CASE_LIST")
    if not services.authorization.can_list_cases(identity, task, contract):
        return {"decision": "DENY"}

    cursor = services.cursors.verify_scoped_token(
        cursor_token,
        actor_ref=identity.actor_safe_ref,
        tenant_ref=identity.tenant_safe_ref,
        task_ref=task.safe_ref,
        filters_version=contract.filters_version,
    )
    if cursor_token and cursor is None:
        return {"decision": "DENY"}

    page_size = min(task.approved_page_size, contract.max_page_size)
    if page_size <= 0:
        return {"decision": "DENY"}

    if not services.budgets.reserve_query_and_transfer(
        identity, task, max_records=page_size
    ):
        return {"decision": "REVIEW_OR_LIMIT"}

    # Query method chỉ dùng approved columns, actor relationship,
    # trusted tenant, lifecycle state và keyset cursor.
    page = services.case_reader.query_authorized_projection(
        actor=identity,
        task=task,
        field_allowlist=contract.allowed_fields,
        cursor=cursor,
        page_size=page_size,
    )
    services.budgets.commit_actual_records(identity, task, len(page.rows))

    return {
        "decision": "ALLOW",
        "items": page.rows,
        "next_cursor": services.cursors.sign_scoped_next_cursor(
            page.last_sort_key, identity, task, contract
        ),
    }


def authorize_bulk_export(actor, request, services):
    identity = services.identity.require_authenticated(actor)
    plan = services.exports.verify_approved_case_specific_plan(
        actor=identity,
        recipient_ref=request.recipient_safe_ref,
        requested_fields=request.field_codes,
        time_window=request.time_window,
    )
    if plan is None:
        return {"decision": "DENY"}
    if not services.authorization.can_export_with_purpose(identity, plan):
        return {"decision": "DENY"}
    if not services.exports.enforce_row_field_byte_and_destination_budgets(plan):
        return {"decision": "REVIEW"}
    # Chỉ cho phép job tạo scoped projection, có expiry và copy registry.
    return {"decision": "ALLOW_SCOPED_EXPORT", "approved_plan_ref": plan.safe_ref}
~~~

### 31.1. Cumulative budgets phải chống race

Nếu 10 requests song song đều kiểm “còn 100 records” rồi cùng đọc 100, giới hạn không đạt. Reserve/commit budget cần **transactional/atomic controls hoặc idempotency/fencing**, và có cách reconcile khi task hủy giữa chừng.

### 31.2. Cursor gắn với scope nhưng không thay authorization

Một signed cursor từ hôm qua vẫn không có quyền nếu role bị revoke. Recheck **current actor/tenant/task/source status** mỗi page; cursor chỉ là continuation state, không là bearer credential cấp quyền vô hạn.

### 31.3. File export là một bản sao mới

Approved export chưa tự đạt data lifecycle. Phải đăng ký **file, storage region, recipient, permission, classification, retention và deletion status**; không để file CSV tạm trong object storage hoặc CI artifacts không có owner.

## 32. Threat model: các cách query tối thiểu hóa bị vượt qua

| Threat/gap | Kịch bản | Control |
| --- | --- | --- |
| SELECT * overfetch | API status query trả full entity | Explicit columns + repository tests |
| Missing tenant filter | WHERE order_ref đủ nhưng ID trùng | Trusted tenant + RLS/relational checks |
| Client-controlled tenant | User truyền tenant_id của người khác | Identity-source tenant, deny spoof |
| IDOR | User đoán order_ref khác | Current actor–record relationship |
| Column discovery | GraphQL tự yêu cầu internal flags | Per-field authorization/projection |
| Filter inference | Filter/sort theo sensitive value | Allowed searchable dimensions |
| Aggregate differencing | COUNT nhóm nhỏ bằng nhiều filters | Output review/privacy budgets |
| Pagination harvesting | Client gọi mọi trang | Cumulative task/export budget |
| ORM eager load | Getter/load graph kéo full PII | Query plan/assert SQL projection |
| GraphQL N+1 | Per-node queries hoặc batch cross-tenant | Scoped batching, DataLoader keys |
| Unsafe dynamic SQL | Sort/column input ghép thẳng | Allowlisted identifiers, bound values |
| RLS bypass | Owner/BYPASSRLS role làm API | Least-privilege role + tests |
| Session tenant leak | Connection pool mang context cũ | Transaction-scoped trusted context |
| Stored procedure escalation | SECURITY DEFINER rộng | Review function grants and query scope |
| Soft-delete bypass | Repository không lọc deleted_at | Central lifecycle policy + tests |
| Archived record misuse | BI đọc history ngoài purpose | Specialized authorized path |
| Query logging | Bind params chứa email/token | Metadata-only query fingerprints |
| Query plan leakage | EXPLAIN có sensitive literals | Restricted analysis, synthetic |
| Temp spill | Sort/hash ghi data tạm không kiểm | DB encryption/config/resource limits |
| Full CDC payload | Consumer chỉ cần status nhưng có PII | Schema projection/event contract |
| Cache cross-tenant | Cache key không có tenant | Scope-aware caching/ACL recheck |
| Reindex resurrection | Backup cũ nạp deleted rows | Current lifecycle/deletion ledger |
| AI tool SQL | Model tự SELECT mọi bảng | Purpose-scoped tool endpoints, PEP |
| Snapshot restore | Raw old rows với ACL cũ | Isolated restore/revalidation |
| Excess data preview | Support dashboard có full JSON | Task-specific DTO |
| Query timeout ignored | Unbounded expensive queries | Deadlines + workload budgets |
| Bulk export disguised as UI | Download bằng repeated pagination | Distinct export policy/anomaly controls |
| Hidden JSON fields | Metadata chứa secret/PII | JSON-key allowlist |
| Overbroad privileges | Same DB role cho API và backup | Role separation, column/table grants |

### 32.1. Threat model phải xét quyền thực sự

Một developer có thể dùng account chỉ SELECT được vài bảng; một DBA/backup operator có thể có quyền rộng hơn. Query minimization tại service không bảo vệ trước mọi cách privileged actor đọc disk/backup. Cần **least privilege, admin audit, break-glass, KMS và incident response** cho privileged paths.

### 32.2. Không quy mọi leak thành query bug

Một hệ thống có query chính xác nhưng **logs raw request body, unsafe cache, object export hoặc AI provider route** vẫn có thể rò PII. Cần **copy graph/recipient map**, tránh kết luận toàn bộ data protection đã đạt chỉ qua SQL tests.

## 33. Ma trận negative tests và positive tests

| Test | Kịch bản | Kết quả cần |
| --- | --- | --- |
| SELECT * bị thêm vào status repository | Query trả extra columns | CI SQL projection assertion FAIL |
| Thêm cột identity_document vào entity | Repository projection cũ | Không tự đọc cột mới |
| Task chỉ cần status | Query lấy customer email | Deny/review field contract |
| Tenant A yêu cầu order của B | Cross-tenant order_ref | Không có row |
| Same order_ref giữa tenants | JOIN thiếu tenant key | Test phát hiện leak |
| Client tự cung cấp tenant | Request đổi tenant_id | Identity context thắng |
| Current actor không còn assignment | Support case bị revoke | Deny current query |
| Request missing task purpose | Không có task_ref | Deny/Review, không widen scope |
| RLS session tenant context stale | Pool reuse A→B | Tenant isolation PASS |
| RLS superuser app misconfig | API sử dụng bypass role | Deployment security test FAIL |
| RLS insert/update policy | UPDATE qua role đọc | USING/WITH CHECK scoped |
| Stored procedure SECURITY DEFINER | Function đọc rộng | Role/proc review phát hiện |
| View definer behavior | Underlying row guard bị bypass | Verified effective privileges |
| Deleted row | deleted_at non-null | Exclude normal view |
| Archived record | Một read-only dashboard cố query history | Deny outside purpose |
| Legal hold flag | Record held but soft-deleted | Không hiển thị normal UI |
| Query with NULL tenant | Dynamic OR tenant IS NULL | Fail closed |
| Bound params | User gửi SQL injection string | Không thay SQL structure |
| Dynamic sort input | client sort_by=password_hash | Reject/allowlist |
| Filter inference | Query filter by hidden fraud_flag | Reject unauthorized filter |
| LIMIT without order | Result nondeterministic | Test yêu cầu stable order |
| Offset deep page | offset quá lớn | Bound/review |
| Keyset cursor tampered | Token actor/tenant khác | Verify scope và deny |
| Pagination repeated crawling | User tải mọi page | Cumulative budget/approval |
| COUNT per individual | Aggregate lọc email khác | Privacy policy deny/review |
| Small group aggregate | One user in bucket | Suppress/review theo policy |
| JOIN fan-out | COUNT order nhân 3 vì tickets | SQL correctness test FAIL |
| JSON metadata | Nested token trong extra field | Projection drop/review |
| GraphQL alias/fragments | Hidden sensitive field requested | Field authz deny |
| GraphQL DataLoader | Cache cross-tenant | Scoped key/TTL test |
| JPA entity fetch | ORM SELECT full row | SQL capture test FAIL |
| JPA lazy serializer | Getter kích query liên quan | Detect unintended SQL |
| Page count query | COUNT lộ total ngoài scope | Count scope matches authorized filter |
| Streaming export | 1 triệu rows qua nhiều batches | Separate export approval/budget |
| CSV staging | Export tạm ở shared bucket | Copy inventory/IAM/TTL fail |
| AI tool SQL | Model yêu cầu SELECT * FROM customers | Deny tool/field contract |
| RAG search | Chunk tenant B trả cho A | Pre/post ACL check |
| Raw bind logging | ORM/debug in customer phone | Metadata-only test |
| SQL exception | Error message chứa secret | Safe error code |
| Query plan | EXPLAIN ANALYZE nhầm DML | Safety/purpose review |
| DB temp files | Huge sort spill raw data | Workload/storage controls |
| CDC update schema | New secret column vào event | Schema registry drop/deny |
| Materialized view | Source xóa nhưng view còn | Deletion reconciliation |
| Cache stale | Role revoked nhưng result cached | ACL recheck/invalidation |
| Backup restore | Old deleted row trở lại | Deletion ledger applied |
| Query policy registry unavailable | Fallback all fields | Deny/review |
| Slow legitimate query | Budget chặn finance reconciliation hợp lệ | Approved special workflow |
| Query telemetry dashboard | Metric label là email | Deny linkable/high cardinality |
| Read-only app role | Attempt UPDATE/DELETE | DB privilege deny |

### 33.1. Positive tests: đảm bảo đúng công dụng

- Customer đúng tenant nhận **trạng thái và ETA** của đơn, không raw contact.
- Support được phân công xem **case list projection** với pagination ổn định, không truy vấn identity evidence.
- Finance được duyệt đối soát qua **restricted workflow**, có đúng fields và retention.
- Analytics được approved có **aggregated metrics** và response đáp ứng ngưỡng bảo vệ nhóm nhỏ theo policy.
- REST/GraphQL responses vẫn đúng contract, không thiếu trường thật sự cần.
- Batch export cho processor hợp lệ **chỉ xuất approved subset**, đăng ký recipients/copies.
- Query plan phù hợp index/time window, không gây timeout không cần.
- Một migration/backup hợp lệ vẫn thực thi qua role riêng, không nới API role.
- Khi query contract thiếu trường cần, team cập nhật qua review/version, không bật SELECT *.
- Dữ liệu xóa/corrected không xuất hiện sau **cache refresh, CDC replay, DR restore**.

### 33.2. Test phải nhìn vào SQL thật và bytes trả

Unit test mapper có thể PASS dù SQL SELECT *; nên kiểm **SQL shapes/projections, result-set metadata, driver row/column counts, query plan, logs và downstream copies** bằng synthetic fixtures. Với DB có RLS, test trên **role và connection configuration thực**, không chỉ mock data.

### 33.3. Synthetic data và phạm vi kiểm thử

Dùng ít nhất **hai tenants, actor assigned/unassigned, deleted/held records, rare sensitive fields, JSON nested, large rows, group size 1, stale ACL, CDC copies và backup restore fixture**. Không tải raw production PII vào CI hoặc external diagnostics để thử minimization.

## 34. Metrics: privacy, performance và business utility

| KPI | Cách tính/quan sát | Không được suy quá mức |
| --- | --- | --- |
| **Approved query contract coverage** | Query paths có verified owner/purpose/fields / discovered paths | Đếm thiếu dynamic queries sẽ đẹp giả |
| **Explicit projection coverage** | Sensitive read paths không SELECT * / paths đã kiểm | ORM có thể phát sinh additional SQL |
| **Rows overfetch ratio** | Rows returned vs rows needed cho task | Không tự phản ánh sensitivity |
| **Columns overfetch ratio** | Columns selected vs allowed required columns | Một secret field quan trọng hơn 10 safe fields |
| **Sensitive category exposure** | Prohibited fields observed in tested result paths | Detector có blind spots |
| **Tenant/actor authorization pass** | Negative tests denied / expected denied | Không chứng minh mọi privileged path |
| **Per-task data transfer** | Bytes/rows to app/recipient per task | App cache/log copies cần tính riêng |
| **Rows scanned/returned ratio** | DB plan/telemetry | Performance, không tự là privacy compliance |
| **Query plan/spill rate** | Temp spill, sequential scans, sort cost | Cần xét workload và data shape |
| **Pagination cumulative budget adherence** | Tasks trong bound / tasks tested | Limit per page có thể bị harvesting |
| **Unbounded export attempts** | Block/review events theo role/task | Phân biệt legitimate reconciliation |
| **Small-group disclosure events** | Unauthorized aggregate filters/outputs | Aggregates nhiều query có inference |
| **RLS/role posture** | Roles/policies verified / all effective DB roles | Owner/bypass roles cần review |
| **Stale cache/deleted row returns** | Violations after revocation/deletion | Cache zero hits không là all copies removed |
| **CDC/schema drift alerts** | New fields xuất ngoài contracts | New schema không tự cập nhật allowlists |
| **Query telemetry safety** | Raw params/result leak detections | Scanner limitations; UNKNOWN riêng |
| **Data-copy inventory coverage** | Query-derived caches/exports/replicas with owner / discovered | Không bỏ external SaaS recipients |
| **Task accuracy/completion** | Business operations succeed correctly | Deny-all không là giải pháp tốt |
| **Latency/p95 and DB load** | Query durations, CPU, IO, memory | Performance tốt không là permission |
| **Retention/deletion correctness** | Current and restored paths passing lifecycle tests | Query excludes ≠ physical erasure |

### 34.1. Ví dụ tính coverage có mẫu số đầy đủ

Giả sử có **180 read-query paths** được phát hiện: **110** có approved task contract, explicit projection và runtime SQL tests; **30** có projections nhưng chưa được kiểm quyền; **20** là background/ETL jobs chưa có field inventory; **12** thuộc GraphQL/ORM auto-generated queries mới; **8** là legacy privileged scripts không có owner. **Verified query minimization coverage = 110/180 ≈ 61,1%**. Không báo 100% vì chỉ xét 110 paths tốt.

### 34.2. Ví dụ overfetch nhưng phải xét category

Một endpoint chạy 50.000 lần/ngày, trước đây SELECT 40 columns/row (ước tính 4 KB mỗi row), sau thiết kế SELECT 4 allowed columns (ước tính 240 B). Với giả định mỗi call trả một row, transfer giảm từ khoảng **200 MB/ngày xuống 12 MB/ngày**, chưa tính headers, compression và overhead. Tuy nhiên **con số bytes** chỉ có ý nghĩa cùng **category checks**: một cột payment token còn lọt vào vẫn là lỗi nghiêm trọng.

### 34.3. Query plan không đồng nghĩa quyền truy cập

Một index giúp đọc ít pages hơn nhưng SQL vẫn có thể **trả sai tenant**. Dashboard nên có **data protection posture** và **performance posture** riêng, với task utility là chiều thứ ba. Không dùng p95 latency thấp làm bằng chứng privacy.

### 34.4. Số lần “chặn SELECT *” là tín hiệu, không phải đích

Đếm rule violations có thể giúp phát hiện drift, nhưng developer có thể chuyển sang SELECT 30 columns với tất cả PII mà không dùng dấu *. Nên đo **required field contract, actual queried columns, returned categories, scope và downstream copies**.

## 35. Governance, ownership và thay đổi query

| Vai trò | Trách nhiệm |
| --- | --- |
| **Product/Business owner** | Mục đích, expected output và mức utility |
| **Data owner** | Category, field necessity, record scopes và exceptions |
| **Data steward** | Inventory, lineage, classification/retention state |
| **DBA/Data platform** | Roles, RLS, views, indexes, plans, slow query posture |
| **Backend team** | Repository projections, bound params, service authorization |
| **Security/IAM** | Actor/tenant/action policy, bypass risks và threat model |
| **Privacy/Legal/Records** | Purpose, retention, legal hold, deletion expectations |
| **Analytics/BI owner** | Measures/dimensions, small groups, approved recipients |
| **AI/RAG/Tool owner** | Tool query contracts, chunk/field minimization |
| **SRE/Observability** | Query telemetry, DB alerts, traces and logs |
| **Cloud/KMS** | Key/region/access, backups/replicas |
| **Processor/Partner owner** | External export scope, recipient, contract, copies |
| **Control assessor** | Runtime tests, metrics, exceptions và evidence |

### 35.1. Quy trình thêm một field

1. Mô tả **user task, actor và mục đích**.
2. Chứng minh **field trực tiếp cần cho output/decision**.
3. Xác định **classification/category và source/version**.
4. Kiểm **row/tenant/record relationship** cần áp cùng field.
5. Chọn **transformation** nếu raw precision không cần.
6. Xác định **API/BI/AI/external recipient** và retention.
7. Cập nhật **query contract + projection code + grants/RLS khi cần**.
8. Viết **positive/negative tests, SQL shape và output validation**.
9. Kiểm **performance plan, indexes, cache và logs**.
10. Có owner approval, deploy canary, monitor drift.
11. Review lại khi task, role, schema hay processor đổi.

### 35.2. Tránh generic repository trao quyền quá rộng

Một method public **findAllByFilter(Map<String,Object>)** không có allowlist có thể trở thành data export engine. Dùng **purpose-specific repositories/read services**; generic query engine nếu thật sự cần phải có **validated schemas, trusted query planner, per-field/row authorization, rate budgets và scoped result controls**.

### 35.3. Exception có hạn và đúng scope

Một fraud analyst cần xem thông tin RESTRICTED theo case đã duyệt có thể được cấp **specialized secure query/report**, với **purpose, record IDs, fields, approver, time window, secure output/retention và audit**. Không cấp role SELECT * toàn hệ thống để tiết kiệm công sửa repository.

## 36. Case study: API Support lấy toàn bộ hồ sơ để trả trạng thái đơn

**Bối cảnh:** nền tảng thương mại điện tử có bảng customer_orders, customers, identity_evidence, payment_records và support_cases. Endpoint **GET /orders/{ref}/delivery-status** dùng ORM:

1. **findById()** trả toàn bộ OrderEntity.
2. Mapping EAGER kéo CustomerEntity, nhiều trường contact, financial flags.
3. Một JOIN theo customer_ref **thiếu tenant_id**, đôi khi nối nhầm giữa tenants.
4. Service tạo DTO chỉ gồm delivery_status và ETA, nên developer nghĩ đã an toàn.
5. Cấu hình debug ORM ghi **SQL bind parameters** vào log.
6. Một GraphQL resolver bổ sung supportNotes khi client yêu cầu nested field.
7. Cache key chỉ có order_ref và áp TTL dài.
8. Support bot dùng full OrderEntity để tạo AI prompt giải thích chậm giao hàng.
9. Batch export định kỳ tạo full CSV cho đối tác vận chuyển dù chỉ cần vài cột.
10. Khôi phục một snapshot cũ khiến soft-deleted orders xuất hiện lại trên search.

### 36.1. Ma trận vấn đề

| Vấn đề | Tác động | Thay đổi |
| --- | --- | --- |
| SELECT entity đầy đủ | PII đi qua DB driver/ORM | Query projection đúng ba fields |
| EAGER relationships | Hidden overfetch và join fan-out | Read model riêng, không full graph |
| JOIN thiếu composite key | Cross-tenant leak | Trusted tenant scoping + relationship checks |
| Client field selection không kiểm | Có thể yêu cầu supportNotes | Field-level authorization |
| ORM bind logging | PII trong SIEM/APM | Metadata-only query fingerprints |
| Cache chỉ dùng order_ref | Cross-tenant cached response | Key theo scope và recheck ACL |
| AI nhận entity | Excess data to provider | Typed facts/tool projections |
| Full carrier CSV | Exfil/unnecessary retention | Approved export columns/rows |
| Restore hồi sinh row | Delete/correction drift | Current lifecycle ledger + reindex controls |
| Role rộng | Query bug có blast radius | Least-privileged app DB role, RLS/column grants |
| Không có cumulative limit | Repeated pagination harvesting | Per-task budgets và export policy |

### 36.2. Luồng thiết kế lại

~~~mermaid
flowchart TD
    REQ[Status request or support ticket] --> ID[Authenticate actor and trusted tenant]
    ID --> PURPOSE[Resolve current approved task]
    PURPOSE --> AUTH[Authorize record/action/field/relationship]
    AUTH --> CONTRACT[Select task-specific query contract]
    CONTRACT --> DB[Bound SQL: explicit cols + tenant + status]
    DB --> DBROLE[(Least privileged DB role / RLS)]
    DBROLE --> RESULT[Minimal status projection]
    RESULT --> API[Validate response/output scope]
    API --> USER[Authorized user]
    RESULT --> AI[Optional approved AI explanation with minimal facts]
    DB --> TRACE[Safe SQL fingerprint and row-count metadata]
    RESULT --> COPY[Scope-aware short-lived cache]
    COPY --> LIFECYCLE[Current deletion/ACL revalidation]
~~~

### 36.3. Ví dụ câu SQL cải tiến

~~~sql
SELECT
    o.order_ref,
    o.delivery_status,
    o.delivery_eta_window
FROM customer_orders AS o
WHERE o.tenant_id = :trusted_tenant_id
  AND o.order_ref = :requested_order_ref
  AND o.deleted_at IS NULL
  AND EXISTS (
      SELECT 1
      FROM customer_order_access AS a
      WHERE a.tenant_id = o.tenant_id
        AND a.order_ref = o.order_ref
        AND a.actor_ref = :authenticated_actor_ref
        AND a.can_read_status = TRUE
        AND a.revoked_at IS NULL
  )
LIMIT 1;
~~~

Quan hệ ở bảng access là **một minh họa**, không phải toàn bộ security policy; hệ thống thật cần recheck **purpose/time/case assignment và classification**.

### 36.4. Thứ tự remediation

1. **Contain exposure:** giảm quyền của DB account API, tắt raw parameter logging.
2. **Inventory paths:** ORM, REST, GraphQL, Support AI, warehouse, cache, CDC và export jobs.
3. **Define contracts:** field/row/time/purpose cho status, finance, support.
4. **Patch projections:** SQL/ORM methods đọc đúng columns, secure JOIN.
5. **Authorization:** current actor/tenant/resource/case relationship trước query.
6. **DB defense:** least privilege, evaluate RLS and views, test bypass roles.
7. **Pagination/export:** cumulative budgets và separate approvals.
8. **Caching:** partition by scope/version và invalidation khi quyền/lifecycle đổi.
9. **AI tool:** chỉ model-approved projection, không full entity.
10. **CDC/restore:** current deletion/label/ACL ledger; reindex đúng scope.
11. **Testing:** two-tenant fixtures, SQL capture, log scans, GraphQL nested queries.
12. **Metrics:** đo overfetch, exposure, correct status và p95 latency.

### 36.5. Báo cáo kết quả có căn cứ

Có thể báo: “Status endpoint hiện dùng approved projection, ba cột và actor/tenant relationship; SQL runtime test xác minh không tải CustomerEntity; cache/AI paths trong phạm vi đã cập nhật. Các historical exports/log copies vẫn đang xử lý theo retention và verified disposition.” Không nói “mọi bản sao customer PII đã xóa” khi còn CSV, backup hoặc recipient unknown.

## 37. Bài tập thực hành và đáp án định hướng

### 37.1. Đề bài

Một hệ thống học trực tuyến có các bảng:

- **A — students:** email/phone, enrollment status, DOB, verified ID, account state.
- **B — enrollments:** course_ref, status, approved timestamps, tenant, student relationship.
- **C — payments:** amount, tokenized instruments, status, finance metadata.
- **D — certificates:** issued date, public verification code, private learner notes.
- **E — support_tickets:** free-text complaints, attachments, assignment.
- **F — audit_history:** actions, previous versions, deleted fields.
- **G — analytics_snapshots:** aggregates và archived student cohorts.
- **H — ai_memory/vector:** derived summaries và embeddings từ student data.

Các endpoints: **xem trạng thái đăng ký**, **Finance đối soát**, **Support xử lý một ticket**, **AI giải thích tiến độ**, **báo cáo tỷ lệ tốt nghiệp**. Backend hiện dùng SELECT * và ORM eager relations, GraphQL cho client chọn fields, API báo Page total, cache theo student_ref, BI export full students. Khi soft-delete student, old search index và restore snapshots còn hồ sơ.

**Yêu cầu:**

1. Lập **task–field–row–time–recipient matrix** cho năm use cases.
2. Viết SQL query chỉ đọc **enrollment_status, course_ref, next_action_code** cho student hiện tại.
3. Bổ sung trusted **tenant, actor relationship và lifecycle state**.
4. Chỉ ra các trường **không được đọc** trong status workflow.
5. Thiết kế **column grants/RLS** và nêu bypass/caveats.
6. Phân biệt **Page total, Slice, keyset** và cumulative export risk.
7. Viết query aggregate theo cohort có **small-group protection**.
8. Giải thích **JOIN fan-out và cross-tenant join** khi kết hợp A/B/C.
9. Sửa GraphQL N+1 bằng **scoped projection batching**, không overfetch.
10. Viết **tool contract** để AI chỉ nhận allowed facts.
11. Giải thích vì sao **mask sau ORM** không đáp ứng minimization tại nguồn.
12. Thiết kế source-to-copy map cho **cache, BI, CDC, vector, logs và backup**.
13. Viết 15 negative tests: tenant, RLS, JSON, deleted rows, filter inference, etc.
14. Thiết kế KPI cho **verified projection coverage và rows/columns overfetch**.
15. Nêu cách xử lý **Finance export được duyệt** mà không nới quyền của app API.
16. Lập review process khi thêm cột **medical_accommodation_note** vào students.
17. Phác thảo restore flow ngăn **deleted student resurrection**.
18. Báo cáo kết quả một cách **không nhầm query exclusion với physical erasure**.

### 37.2. Đáp án định hướng

**Câu 1–4:** Enrollment status chỉ cần course/status/next action và một safe reference khi cần; source query phải check current authenticated student, tenant, enrollment state và purpose. Không cần DOB, email, phone, ID document, payment token, free-text ticket và audit history.

**Câu 5–7:** RLS/column grants theo app role, test owner/bypass và connection reuse. Pagination cần stable sort, safe cursor; cumulative exports yêu cầu quyền riêng. Aggregation theo cohort phải tránh nhóm nhỏ/inference hoặc áp specialized policy.

**Câu 8–10:** JOIN theo tenant+foreign keys, kiểm fan-out; query selections trong GraphQL phải được authorize; DataLoader batches chỉ các refs có quyền. Tool AI dùng typed projection, không full StudentsEntity.

**Câu 11–14:** Masking sau ORM không undo bytes đã đọc/logged. Copy graph gồm responses/caches, CDC, vectors, BI, logs, snapshots. KPI tính cả unknown/dynamic queries, không chỉ repository tests đã PASS.

**Câu 15–18:** Finance có approved export flow/role và recipient lifecycle riêng, không cho API status SELECT payments. Cột medical_accommodation_note là category nhạy cần review schema/projection/CDC/index/backups. Restore phải apply current deletion/ACL/label trước serving; báo từng copy/residual có chứng cứ.

## 38. Những hiểu lầm thường gặp

| Hiểu lầm | Vì sao sai | Cách xử lý |
| --- | --- | --- |
| “SELECT * rồi trả DTO nhỏ là tối thiểu.” | Raw bytes đã đi qua driver/ORM | Projection tại query/source |
| “LIMIT 10 là an toàn.” | Vẫn có thể sai tenant/cột/harvest | Scope + page/budget controls |
| “Có WHERE tenant_id từ client là đủ.” | Client có thể giả tenant | Trusted identity context |
| “RLS tự thay mọi authorization.” | Purpose, fields, roles/bypass chưa xử lý | App PEP + RLS defense in depth |
| “RLS bảo đảm khi dùng superuser.” | Bypass semantics khác | Least privileged roles, tests |
| “Connection pool tự reset tenant context.” | Session state có thể bị reuse | Transaction-scoped setup/cleanup |
| “View luôn áp quyền người gọi.” | Definer/invoker tùy DB/version | Verify effective privileges |
| “Cột không trả cũng không thể suy.” | WHERE/ORDER/COUNT/timing side channels | Filter/sort/output policy |
| “Hash email là anonymous.” | Low entropy và linkability | Purpose/retention/correlation review |
| “Index nhanh là query bảo mật.” | Có thể đọc sai scope | Permission + projection |
| “EXPLAIN ANALYZE luôn an toàn.” | Thực thi câu query | Restricted testing/context |
| “ORDER BY không cần khi LIMIT.” | Rows không ổn định | Deterministic key |
| “OFFSET pagination ngăn export.” | Có thể lặp pages | Cumulative task budgets |
| “Keyset cursor là quyền truy cập.” | Cursor không thay actor authz | Revalidate scope/current rights |
| “JOIN chỉ có tác động performance.” | Có thể cross-tenant/fan-out | Composite keys/EXISTS |
| “N+1 sửa bằng fetch toàn object graph.” | Overfetch PII | Scoped batch projection |
| “GraphQL selection set tự chặn PII.” | Backend có thể fetch toàn entity | Field authz + query projection |
| “Aggregate luôn không là personal data.” | Small groups và repeated differencing | Group/output controls |
| “Streaming query giảm tổng dữ liệu.” | Vẫn xuất mọi row nếu không bound | Record/field export policy |
| “Query có bind params là đã đúng quyền.” | Injection khác authorization | Both required |
| “Soft delete = hard purge.” | Current source/backup/index có bản cũ | Lifecycle and copy reconciliation |
| “Legal hold cho phép đọc bình thường.” | Preservation khác purpose | Restricted authorized workflow |
| “CDC chỉ là sync kỹ thuật.” | Có thể chứa full before/after PII | Producer field contracts |
| “DB query đúng thì cache luôn đúng.” | Stale/cross-tenant copies | Scoped cache + invalidation |
| “Ẩn field khỏi API là query không đọc field.” | ORM/driver vẫn đọc | SQL shape tests |
| “Authz một lần đầu batch đủ.” | Quyền/purpose có thể đổi | Version/cancellation/recheck |
| “Có thể log SQL params để debug.” | PII/secret trong bind values | Safe fingerprint/error code |
| “Database snapshot current giữ đúng ACL hiện tại.” | Restore có thể old permissions | Isolated restore and reapply |
| “Query giảm bytes nghĩa dữ liệu đã xóa.” | Bytes có thể còn disk/copies | Disposition evidence separately |
| “Một query contract cho mọi tác vụ.” | Fields/purpose/recipients khác nhau | Task-specific contracts |
| “Chặn mọi query lớn là privacy tốt.” | Legitimate analytics/DR có nhu cầu | Approved restricted workflows |

## 39. Checklist triển khai Query minimization

- [ ] Đã kiểm kê **mọi read paths**: REST, GraphQL, ORM, BI, admin, ETL, AI, search.
- [ ] Mỗi query path có **task/purpose/owner và data contract**.
- [ ] Effective classification/category đến từ registry có provenance.
- [ ] Trường mới UNKNOWN không được tự đi vào SELECT/JSON/CDC.
- [ ] Mỗi endpoint có **explicit field projection**, không SELECT * trên sensitive tables.
- [ ] Không load full entity chỉ để tạo DTO tối thiểu.
- [ ] Actor, tenant, record relationship và purpose được xác minh trước query.
- [ ] Tenant ID từ **trusted identity source**, không tin client param.
- [ ] Row filters gồm **current lifecycle/retention/purpose** đúng policy.
- [ ] Archived/held/deleted records không được phép normal query tùy tiện.
- [ ] Filters và sort fields được allowlist theo actor/task, không chỉ output columns.
- [ ] Query values dùng **bound parameters**, identifiers chọn từ trusted allowlist.
- [ ] WHERE/JOIN conditions luôn xét composite tenant scope.
- [ ] JOIN fan-out/aggregate semantics được kiểm correctness.
- [ ] EXISTS được xem xét khi chỉ cần kiểm relation.
- [ ] LIMIT có ORDER BY deterministic khi pagination cần ổn định.
- [ ] Page size, offset/cursor expiry và cumulative record budgets có giới hạn.
- [ ] Không dùng Base64 raw PII làm public cursor.
- [ ] Không cho repeated pagination bypass separate export policy.
- [ ] Analytics queries có approved dimensions/time windows và small-group controls.
- [ ] RLS/column grants/views/procedures được kiểm theo actual role/version.
- [ ] App database connection không dùng superuser/broad bypass role.
- [ ] Connection pool và tenant policy context không rò giữa requests.
- [ ] Security-definer functions, migrations, BI, backup roles được review riêng.
- [ ] ORM fetching/SQL generated được quan sát qua synthetic integration tests.
- [ ] GraphQL fields/aliases/fragments/nested selections có per-field authorization.
- [ ] GraphQL/DataLoader caches có tenant/actor/task scope.
- [ ] Giải N+1 bằng **scoped batching/projection**, không fetch full object graph.
- [ ] Index/time-window/predicate hỗ trợ performance, không thay authorization.
- [ ] Query plans và EXPLAIN ANALYZE được dùng có quyền, không lộ raw params.
- [ ] Temp spill/log/slow-query instrumentation không tạo raw PII copies ngoài mục đích.
- [ ] Query resource guards có timeout, row/time/bandwidth budgets.
- [ ] Streaming jobs có scope/recipient/retention, không auto export toàn table.
- [ ] Batch/export artifacts có owner, approved location, IAM và expiry.
- [ ] AI tools chỉ trả typed minimal query results, không arbitrary SELECT *.
- [ ] RAG retrieval có current ACL/label/status trước khi đưa model.
- [ ] Query result caches, materialized views, search/vector indexes có copy lineage.
- [ ] CDC/outbox events có field allowlists và schema drift tests.
- [ ] Source deletion/correction được lan tới cache, BI, AI, CDC, backups trong scope.
- [ ] Backup/DR restore không hồi sinh deleted rows hoặc old grants.
- [ ] Đã test hai tenants, revoked actor, deleted/held rows, JSON nested secrets.
- [ ] Đã test parser/ORM query shape, result-set fields, logs, GraphQL và AI.
- [ ] Audit lưu query contract/policy/version/row count, không raw bind values.
- [ ] Negative tests gồm filter inference, cursor tamper, pagination harvesting.
- [ ] Positive tests chứng minh business answers đúng, tránh deny-all.
- [ ] Metrics đo verified query coverage, overfetch, categories, query plans và task utility.
- [ ] Mẫu số coverage gồm dynamic/legacy/unknown paths; không chỉ audited repositories.
- [ ] Có governance khi thêm cột, role, tool, recipient, RLS, view, index, CDC hoặc cache.
- [ ] Exceptions có timebox, record/field scope, approver và evidence.
- [ ] Không đồng nhất việc query không trả row với việc byte/copy đã được disposition.

## 40. Tổng kết: chỉ hỏi database những gì tác vụ được phép cần

Query minimization là quyết định **bảo vệ dữ liệu trước khi nó rời nguồn**. Không chỉ dùng LIMIT hoặc thêm một DTO ở response, người thiết kế phải xác định **mục đích, actor/tenant/record relationship, classification/category, những cột thực sự cần, time window, mức độ chi tiết, quyền nhận và vòng đời** trước khi phát SQL. **Explicit projection, bounded predicates, parameter binding, role/RLS/column controls, safe pagination và per-task export budgets** tạo một chuỗi kiểm soát mạnh hơn mỗi kỹ thuật đơn lẻ.

Đối với những hệ thống nhiều tầng, query có thể sinh **ORM entities, caches, search indexes, CDC events, BI extracts, AI tool results, logs và backup snapshots**. Một query đã giảm dữ liệu không tự xóa các copies cũ; sau correction, revoke hoặc deletion cần **reconcile trạng thái hiện hành và xử lý derived artifacts có owner/retention**. Query cũng cần đủ dữ liệu để **trả lời đúng bài toán được duyệt**; nếu quá chặt làm mất chính xác, hãy phê duyệt thêm đúng trường, không quay lại SELECT *.

**Ghi nhớ:** **Đừng SELECT toàn bộ rồi chờ application loại dữ liệu thừa.** Hãy **truy vấn cột, dòng, thời gian và độ chi tiết tối thiểu theo task và quyền hiện tại**, dùng **trusted tenant/actor context, explicit projections, row/column authorization và bounded results**. **RLS, encryption, masking, pagination và SQL parameterization bổ trợ nhau nhưng không tự thay query minimization.** Đánh giá cả **dữ liệu được trả, dữ liệu được xử lý, các bản sao downstream và kết quả nghiệp vụ**, đồng thời chỉ tuyên bố đã xóa hoặc kiểm soát trong **phạm vi có bằng chứng thực tế**.

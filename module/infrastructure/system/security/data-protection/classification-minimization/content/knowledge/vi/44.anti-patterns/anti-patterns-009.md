# Chia sẻ raw data không cần: Anti-pattern phá vỡ tối thiểu hóa và bảo vệ dữ liệu

Một đội sản phẩm muốn phân tích thời gian xác nhận đơn đặt lịch. Thay vì gửi thống kê tổng hợp số giây theo ngày và dịch vụ, backend xuất toàn bộ bảng **customers**, **bookings** và **support_notes** thành CSV cho nhóm BI. CSV bao gồm email, số điện thoại, địa chỉ, free-text notes, timestamps, token liên kết các bảng và các trường mà mục tiêu báo cáo không cần. File được đặt lên shared drive, gửi qua email cho vendor và sao chép vào staging. Sau đó BI dựng dashboard chỉ có ba biểu đồ tổng hợp, nhưng raw data vẫn tồn tại trong download folder, log xử lý, object versions, backup, cache truy vấn và file đính kèm ticket.

Đây là anti-pattern **“chia sẻ raw data không cần”**: **truyền, xuất, cấp quyền truy cập hoặc tạo bản sao dữ liệu nguyên gốc/chi tiết hơn mức cần thiết cho một mục đích cụ thể, trong khi kết quả có thể đạt bằng dữ liệu ít hơn, được biến đổi an toàn hơn, hoặc bằng phép tính tại nguồn**.

Anti-pattern không chỉ xảy ra với CSV. Nó xuất hiện khi API trả trọn Entity/DTO, Kafka event chứa full customer profile, một đội gửi production DB dump để debug, application log in HTTP request body, BI nhận PII trong khi chỉ cần count, RAG đưa raw support notes sang model provider, hoặc một hợp đồng “chỉ cần kiểm tra tình trạng thanh toán” lại cho vendor quyền đọc cả giao dịch. Việc kênh truyền có TLS, file được mã hóa hoặc người nhận là đồng nghiệp **không tự biến chia sẻ thừa thành cần thiết và được phép**.

Bài thuộc chương **Anti-pattern**, module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**. Module hướng đến phân loại và tối thiểu hóa dữ liệu, xác định mục đích/phạm vi chia sẻ, masking, hạn chế thu thập, retention, xóa, bảo vệ logs, bản sao và dữ liệu test trong toàn bộ vòng đời. Ở đây, đối tượng nghiên cứu trực tiếp là **“Chia sẻ raw data không cần”**: cách nhận diện, nguyên nhân, hậu quả, giải pháp thay thế, migration dần khỏi anti-pattern, guardrails có thể thực thi và bằng chứng kiểm thử.

> **Giới hạn:** Các tên class, data categories, thời hạn, ngưỡng, chính sách, luật và API dưới đây mang tính mô hình giáo dục. Data Owner/Privacy/Legal/Security phải xác nhận purpose, legal basis, recipient, scope, retention, transfers và exceptions trong hệ thực. Không tải production data ra ngoài để thử nghiệm; ví dụ dùng dữ liệu synthetic và metadata an toàn.

### Kết quả học tập

Sau bài này, người học có thể:

- Nhận diện **raw data oversharing** qua API, SQL, BI, logs, queues, CDC, CI, backups, vendor, AI/RAG và file transfer.
- Phân biệt **raw/identified, linkable/pseudonymized, masked, redacted, aggregated, anonymous (khi thực sự đạt), synthetic** và các giới hạn mỗi loại.
- Thực hiện **purpose-first, minimum fields, minimum records, minimum detail, minimum recipients, minimum duration** trước khi dữ liệu rời trust boundary.
- Thiết kế **data-sharing contract** ràng actor, recipient, approved purpose, classification, schema projection, transformation, tenant scope, lifecycle và evidence.
- Viết ví dụ **PostgreSQL SQL, Java/Spring Boot DTO/policy gateway, YAML contract, JSON evidence, pseudocode và Mermaid**.
- Chọn giữa **compute-at-source, aggregated API, privacy-preserving analytics, masked views, true redaction, tokenization, differential privacy khi phù hợp và synthetic test data**, không gán nhầm mức bảo vệ.
- Xây guardrails về **least privilege, ABAC/RBAC, egress allowlists, DLP, object permissions, broker ACL, vendor approvals và copy lifecycle**.
- Kiểm tra **100 ca positive/negative/integration**, runbook, case study, KPI và checklist khắc phục anti-pattern.
- Báo **PARTIAL/UNKNOWN** khi không quan sát được recipient, historical copy, provider backup hay dữ liệu đã bị chia sẻ trước đó, thay vì hứa “đã xóa hết”.

## 1. Raw data là gì trong ngữ cảnh chia sẻ?

**Raw data** ở đây không nhất thiết là bytes chưa parse. Nó bao gồm dữ liệu **nguyên bản hoặc chi tiết đáng kể** còn chứa thuộc tính định danh, dữ liệu nhạy cảm, chuỗi free-text, metadata liên kết, khóa join, payload sự kiện đầy đủ hoặc thông tin mà người nhận **không cần** để hoàn thành tác vụ được duyệt.

### 1.1. Raw so với dữ liệu đã giảm thiểu

| Dạng | Ví dụ synthetic | Vấn đề |
|---|---|---|
| Raw identifiable | Email, phone, full support note của khách | Có thể nhận diện trực tiếp |
| Raw linkable | accountRef ổn định, IP/timestamp chi tiết, location | Có thể tái liên kết dù không có tên |
| Pseudonymized | customerRef → token ổn định | Mapping/linkage vẫn cần bảo vệ |
| Masked display | a***@example.invalid | Có thể chỉ là che hiển thị; source còn raw |
| Properly redacted copy | Field bị loại khỏi bytes/metadata công bố | Cần kiểm attachments/text layer |
| Aggregated | 120 bookings trong một tuần | Có thể còn rủi ro nhóm nhỏ/inference |
| Differentially private output | Statistic với cơ chế noise/budget được duyệt | Giảm privacy risk theo assumptions, không bảo đảm mọi mục tiêu |
| Synthetic | Dữ liệu giả sinh theo policy | Cần bảo đảm không rò mẫu thật/secret |

### 1.2. Chia sẻ raw data không chỉ là “gửi file”

Một API cấp GET full customer record cho frontend không cần các trường bí mật cũng là oversharing. Một service group quyền SELECT table raw cho BI, một SQL query gửi rows đến hosted analytics hoặc developer screenshot bảng production gửi vào ticket đều là **data sharing** theo threat boundary.

### 1.3. Tại sao “dữ liệu nội bộ” không được mặc nhiên chia sẻ?

Một nhân viên internal có thể chưa có approved purpose để xem thông tin y tế, tài chính hoặc support note của mọi khách hàng. Phân loại INTERNAL/CONFIDENTIAL/SECRET phải có semantics cụ thể; **trusted organization** không thay consent/legal authority hoặc least privilege.

### 1.4. “Có quyền xem” không có nghĩa “cần nhận bản sao”

Một support agent có thể được quyền xem masked email trong UI để giúp đặt lịch, nhưng không được nhận CSV toàn bộ customers. Access scope, operation, purpose, audience và retention là các chiều độc lập.

## 2. Vì sao đây là anti-pattern nghiêm trọng?

Tác hại không chỉ là một exposure tức thời.

### 2.1. Bề mặt rủi ro tăng theo số bản sao và nơi nhận

Mỗi bản sao có IAM/ACL, keys, lifecycle, backup, audit, sự cố và chủ thể có thể truy riêng. Một bảng nguồn được kiểm soát chặt nhưng có 17 bản xuất ra laptop, email, BI, SaaS và screenshots sẽ khó thực thi deletion/retention nhất quán.

### 2.2. Purpose creep

Một recipient nhận CSV để tính tổng booking, sau đó dùng email cho marketing hoặc dùng notes để train model. Dù data transfer ban đầu có TLS, **reuse ngoài approved purpose** vẫn có thể trái governance.

### 2.3. Re-identification qua joins

Bỏ tên/email nhưng giữ stable user ID, timestamp chính xác đến giây, địa điểm và một mã giao dịch có thể cho phép liên kết lại. Pseudonymization là biện pháp hữu ích nhưng không mặc định tạo anonymous data.

### 2.4. Quyền xóa và correction trở nên khó thực thi

Source xóa theo policy nhưng recipient copy, vendor archive, object old versions, notebook output hoặc Kafka DLQ còn chứa raw records. Tăng số bản sao gây **deletion propagation risk**, kể cả khi không có unauthorized access tại thời điểm gửi.

### 2.5. Incident radius và chi phí

Khi log/BI test DB bị lộ, phạm vi ảnh hưởng tăng theo fields và subjects được copy. Đội pháp chế, bảo mật, vận hành phải điều tra nhiều sources/copies và cung cấp evidence khó hơn.

## 3. Cơ chế gốc: chia sẻ cái dễ xuất thay vì cái cần dùng

~~~mermaid
flowchart TD
    A["Yêu cầu nghiệp vụ: thống kê booking theo ngày"] --> B{"Có data contract theo purpose?"}
    B -- "Không" --> C["SELECT * / export raw dataset"]
    C --> D["CSV / API / SaaS / BI / LLM"]
    D --> E["Logs, staging, caches, backups, vendor copies"]
    E --> F["Tăng access + retention + incident scope"]
    B -- "Có" --> G["Approved output + field/row/projection"]
    G --> H["Compute at source / aggregate / redact"]
    H --> I["Recipient nhận tối thiểu cần thiết"]
    I --> J["Scoped evidence + limited lifecycle"]
~~~

### 3.1. Yếu tố tổ chức

- Không có Data Owner nhận approval request.
- Mục đích chia sẻ mô tả chung chung: “để phân tích”, “để debug”.
- SLA dự án ép team chọn export cả bảng.
- Vendor yêu cầu raw data mặc định vì SDK dễ dùng.
- Catalog thiếu classification ở field/record level.
- Không có approved aggregate/feature API.
- Audit/evidence được hiểu sai thành copy nguyên payload.
- Người nhận không có trách nhiệm xóa/correction rõ.
- Tool BI notebook hoặc CI tự duy trì cache và artifacts.

### 3.2. Yếu tố kỹ thuật

- ORM serialize thẳng Entity ra API response.
- DTO kế thừa trường từ source model khi schema evolve.
- SQL SELECT * từ ETL/view/BI connector.
- Topic publish full domain event.
- HTTP debug logs/traces ghi raw body/headers.
- DLP chỉ scan email attachments, không thấy REST/webhooks.
- RBAC theo team rộng thay purpose/tenant/field.
- Data egress restrictions thiếu hoặc monitor không đủ.
- Staging/backup/replica không nằm trong data map.

### 3.3. Triệu chứng trong review

Nếu câu trả lời cho “vì sao cần field này?” chỉ là “có sẵn trong database”, “phòng khi”, “model sẽ tự chọn trường dùng” hoặc “vendor bảo thế”, đó là tín hiệu phải **review purpose, field necessity và alternative designs** trước khi share.

## 4. Data sharing contract: quyết định trước khi truyền

Mỗi luồng chia sẻ cần một hợp đồng kỹ thuật và governance có version, không chỉ một network route.

| Thành phần | Câu hỏi |
|---|---|
| Requester/recipient | Ai yêu cầu/nhận, tổ chức nào và vai trò nào? |
| Purpose | Mục đích cụ thể đã phê duyệt là gì? |
| Legal/contract authority | Căn cứ gì và ai xác nhận? |
| Record/subject scope | Những records/tenants/cohorts nào thực sự cần? |
| Allowed fields | Field-level allowlist, nhãn, derivatives |
| Disallowed fields | Những dữ liệu cấm đưa ra dù source có |
| Transformation | Aggregate, redact, mask, tokenize, derive |
| Source-to-sink lineage | Đường truyền và downstream copies |
| Recipients/subprocessors | Bên thứ ba, regions và egress |
| Security | Authentication, RBAC/ABAC, encryption, DLP |
| Retention/deletion | T0, lifetime, correction propagation |
| Access window | Lúc nào, quota/rate, expiry |
| Evidence | Safe metadata nào chứng minh đúng scope |
| Exceptions | Owner, approval, expiration, review |

### 4.1. “Một lần gửi” cần được hiểu theo toàn vòng đời

Một file được gửi một lần có thể tiếp tục được backup hoặc nhân bản ở recipient. Không kết thúc trách nhiệm tại HTTP 202 hoặc email sent; cần data handling, retention, recipient obligations và khả năng trả lời khi dữ liệu được corrected/deleted.

### 4.2. Không thay Data Owner bằng người viết SQL

Developer biết tạo query nhưng thường không tự có thẩm quyền chọn legal basis, business purpose hay acceptable recipient. Data Owner/Privacy/Legal/Security và Vendor Owner cùng review theo governance.

### 4.3. Chỉ định logical output thay vì full source dataset

Contract nên nói “số booking thành công theo service/week tại tenant được duyệt” thay “SELECT toàn bảng bookings”. Điều này giúp chuyển computation về nguồn và ngăn field mới tự chảy sang recipient.

## 5. Sáu chiều tối thiểu hóa trước khi chia sẻ

1. **Minimum purpose:** Chỉ thực hiện mục đích xác định.
2. **Minimum fields:** Không gửi cột/JSON path/attachment không cần.
3. **Minimum records:** Đúng tenant/cohort/time range.
4. **Minimum granularity:** Tổng hợp hoặc coarse timestamps thay chi tiết khi đủ.
5. **Minimum recipients/permissions:** Chỉ principal cần, không broad link.
6. **Minimum persistence:** Chỉ giữ trong approved window; không nhân bản thừa.

### 5.1. Ví dụ

Yêu cầu: “Tính tỷ lệ booking hủy theo ngày cho mỗi trung tâm.” Có thể chỉ cần center code, date, counts of canceled and total bookings. Không cần customer name, email, phone, support notes, full IP/location hoặc raw payment details.

### 5.2. Minimum records không đồng nghĩa sample bias

Nếu analytics cần representative statistics, không chọn sample tùy tiện rồi khẳng định chính xác toàn tập. Dùng approved aggregate tại nguồn hoặc methodology có sampling uncertainty. **Privacy minimization** phải đi cùng **correctness**.

### 5.3. Minimum duration có các ngoại lệ thật

Audit/records có thể phải lưu một số evidence theo approved obligation, nhưng cần chia tách khỏi marketing/BI/debug raw copies. Không dùng “audit” làm lý do giữ mọi payload lâu vô hạn.

### 5.4. Minimum recipient gồm các hệ máy

Một query kết quả đi từ DB sang BI notebook, local temp storage, SaaS visualization, APM logs và export CSV có nhiều recipients hơn người nhìn dashboard. Contract phải xét network/processor lineage.

## 6. Phân loại dữ liệu theo mức độ cần xử lý

### 6.1. Label không chỉ là PUBLIC/SECRET trên table

Một table booking có field status_code ít nhạy cảm, email/phone cần kiểm soát contact, free-text support notes có dữ liệu không thể dự đoán, billing details liên quan tài chính và secret tokens. Nếu gắn cả table INTERNAL, endpoint có thể gửi field cực nhạy cảm do serializer tự động.

### 6.2. Classification nên tương thích với output granularity

- Asset-level: catalog governance.
- Column/field-path: DTO projection, masking/redaction.
- Record-level: đặc tính một case/transaction cụ thể.
- Copy/flow-level: egress, lineage, retention và recipient.
- Unstructured: documents, audio, OCR, notes, attachments.

### 6.3. Unknown không được biến PUBLIC

Nếu field mới hoặc unstructured content chưa phân loại, xử lý REVIEW/RESTRICT theo policy; không gán thấp để export tiếp. Một false negative có thể nguy hiểm hơn một backlog chờ duyệt, nên KPI phải đo quality và critical gaps.

### 6.4. Label hiện diện không chứng minh đúng

Một field CONTACT_EMAIL bị gắn INTERNAL sai vẫn có tag. Cần reviewer evidence, classifier freshness và QA sampling với synthetic data. Tách classification coverage, label correctness và runtime enforcement.

## 7. Phân biệt sharing, accessing và processing

Một principal có thể được đọc dữ liệu trong môi trường kiểm soát mà không có quyền **export**, **share**, **download**, **replicate**, **train**, **log raw**, hoặc chuyển cho bên thứ ba.

### 7.1. Access operation matrix

| Operation | Ý nghĩa | Control riêng |
|---|---|---|
| VIEW_MASKED | Hiển thị một phần | Field/role/purpose masking |
| READ_RAW | Đọc giá trị gốc | Case-specific authorization |
| SELECT_AGGREGATE | Nhận thống kê | Approved group output, inference tests |
| EXPORT_RAW | Tạo bản sao raw | Egress/DLP/approval stricter |
| SHARE_VENDOR | Transfer external | Contract/recipient/region controls |
| WRITE_INDEX | Tạo search/AI copy | Lineage, ACL và retention |
| LOG_EVENT | Viết operational evidence | Metadata minimization |
| TRAIN_MODEL | Dùng data làm training input | Separate explicit purpose |
| RESTORE_BACKUP | Đưa dữ liệu historical trở lại | Current lifecycle authorization |
| DELETE_COPY | Hủy dữ liệu | Hold/retention, per-sink evidence |

### 7.2. Permission check tại UI không đủ

Ẩn nút Download trên frontend không chặn REST API, GraphQL introspection, admin SDK hoặc SQL access. Thực thi ở backend/data plane và kiểm network egress phù hợp.

### 7.3. Egress không chỉ là HTTP

Email, object PUT, clipboard, SQL COPY, SSH/SFTP, shared folders, BI export, Kafka mirror, model provider API và debug tracer đều có thể là transfer. Kiểm toàn trust boundary thay vì một endpoint.

## 8. RBAC/ABAC và least privilege cho data sharing

### 8.1. RBAC: cần nhưng chưa đủ

Một role DATA_ANALYST không mặc định xem mọi raw customer fields của mọi tenant. Scope data class, business purpose, record state, environment, tenant, recipient, operation và expiry cần ABAC hoặc policy kết hợp.

### 8.2. Policy decision minh họa

~~~text
ALLOW SHARE if:
    actor identity authenticated and authorized
    AND recipient is registered and approved
    AND purposeRef is approved for data categories
    AND requested fields are subset of allowed projection
    AND row/tenant/cohort scope is valid
    AND output transformation satisfies policy
    AND classification and lineage current
    AND active retention/hold/consent restrictions respected
    AND destination/region and time window approved
    AND rate/volume and access controls within risk limits
otherwise DENY or REVIEW with safe reason code
~~~

### 8.3. Một token được xác thực không chứng minh share được phép

OIDC/JWT valid không cho phép client đặt purpose=MARKETING tùy ý rồi export CONTACT. Policy cần verify current user workload/role, Data Owner approval và recipient agreement.

### 8.4. Vùng dữ liệu hiện có quyền broad read

Nếu analytics service cần aggregate nhưng có direct SELECT * vào nguồn, việc chỉ đặt policy ở API gateway không đủ. Hạn DB grants, views, stored procedures, BI connectors, notebooks và direct network paths.

## 9. Data Owner, Privacy, Security và Recipient responsibility

| Vai trò | Trách nhiệm trong chia sẻ |
|---|---|
| Business/Data Owner | Xác định necessity, scope, purpose, approved output |
| Privacy/DPO | Review processing basis, subject rights, transfers, minimization |
| Security | Classification handling, IAM/ABAC, DLP, egress, incident |
| Data Steward | Catalog/lineage, metadata correctness, quality |
| API/Application Owner | DTO, query projection, authorization, tests |
| DBA/Platform | Source/target roles, encrypted staging, resource copies |
| Records Manager | Retention/hold/disposition, official records distinction |
| Vendor/Partner Owner | Contract, recipient/subprocessor, data return/delete evidence |
| Analytics/AI Owner | Compute-at-source, approved features, inference safety |
| QA/Audit | Synthetic test/evidence, independent verification |

### 9.1. Không có owner là lý do để review, không phải auto-share

Nếu recipient không có named owner hoặc data class UNKNOWN, tạo ticket và hạn transfer theo policy. Đừng chuyển raw export sang shared location chỉ vì chưa biết ai phê duyệt.

### 9.2. Segregation of duties

Người yêu cầu raw export, người approve data categories/recipients, người thực hiện transfer và người xác minh disposition nên có SoD tương xứng rủi ro. Không nhất thiết mọi case có bốn người, nhưng phải có compensating controls khi roles gộp.

## 10. Áp dụng privacy-by-design: tính kết quả ở nguồn

Thay vì xuất từng booking có email rồi để BI tính COUNT, **compute-at-source** tạo aggregate cho mục tiêu. Nhờ đó recipient không nhận raw rows và ít copies hơn.

### 10.1. Transformation ladder

Ưu tiên theo khả năng đáp ứng yêu cầu nghiệp vụ và policy:

1. **No sharing:** xử lý nội bộ và trả business decision/flag.
2. **Aggregate:** số lượng, trung bình, histogram với safeguards.
3. **Derived feature:** mã trạng thái/coarse category thay raw fields.
4. **Redacted/minimized records:** chỉ trường cần, true removal.
5. **Tokenized/pseudonymized:** khi cần matching/linkage với mapping tách biệt.
6. **Raw scoped data:** chỉ khi thật sự cần và có authority/controls.

Đây không phải thứ tự mạnh/yếu tuyệt đối cho mọi mục đích. Ví dụ aggregate small groups có thể rò inference; pseudonymization có thể cần để thực hiện join chính xác. **Thiết kế dựa on purpose, threat model và utility**.

### 10.2. Một ví dụ thiết kế

Yêu cầu: “Vendor phân tích tỷ lệ đến trễ theo trung tâm trong quý.” Có thể cung cấp output centerCode, quarter, countTotal, countLate, defined eligibility criteria, suppression cho nhóm nhỏ và no unique record keys. Không cần raw timestamps, email, số điện thoại hoặc support note.

### 10.3. Chống leakage qua quá nhiều truy vấn aggregate

Nếu recipient được phép query tùy ý các nhóm giao nhau, họ có thể dùng difference attacks để suy giá trị một người. Cần query shape allowlist, aggregation threshold/rate controls và khi phù hợp cơ chế privacy budget/DP được thiết kế đúng.

### 10.4. Tính toán tại nguồn có chi phí

Compute-at-source yêu cầu kiểm correctness, method, performance, data quality và fairness. Không bỏ qua nhu cầu phân tích hợp lệ; thiết kế hợp đồng dữ liệu đủ để tái lập cách tính mà không tiết lộ từng record.

## 11. SQL: anti-pattern SELECT * và projection an toàn

SQL minh họa dưới dùng **PostgreSQL và synthetic data**. Nó cho thấy việc chọn projection và aggregate **trước khi dữ liệu rời nguồn**. Code SQL ở đây chưa phải một authorization boundary đầy đủ; phải test actual grants, views/RLS, tenant context và recipient policy.

### 11.1. Schema và dữ liệu giả

~~~sql
CREATE SCHEMA IF NOT EXISTS sharing_demo;

CREATE TABLE sharing_demo.bookings (
    tenant_ref TEXT NOT NULL,
    booking_ref TEXT NOT NULL,
    center_code TEXT NOT NULL,
    booked_at TIMESTAMPTZ NOT NULL,
    arrival_delay_min INTEGER,
    status_code TEXT NOT NULL,
    customer_email TEXT,
    customer_phone TEXT,
    support_notes TEXT,
    PRIMARY KEY (tenant_ref, booking_ref)
);

INSERT INTO sharing_demo.bookings (
    tenant_ref, booking_ref, center_code,
    booked_at, arrival_delay_min, status_code,
    customer_email, customer_phone, support_notes
) VALUES
    ('tenant-test-a', 'book-001', 'center-1',
     '2026-11-01T09:00:00Z', 15, 'COMPLETED',
     'fake-a@example.invalid', '000-000-0001', 'synthetic note A'),
    ('tenant-test-a', 'book-002', 'center-1',
     '2026-11-02T09:00:00Z', 0, 'COMPLETED',
     'fake-b@example.invalid', '000-000-0002', 'synthetic note B'),
    ('tenant-test-b', 'book-003', 'center-2',
     '2026-11-03T09:00:00Z', 30, 'COMPLETED',
     'fake-c@example.invalid', '000-000-0003', 'synthetic note C');
~~~

### 11.2. Sai: đưa raw rows ra khỏi nguồn

~~~sql
-- Anti-pattern: recipient nhận cả PII và notes ngoài mục đích thống kê.
SELECT * FROM sharing_demo.bookings;
~~~

Không thể “chữa” oversharing bằng lời hứa phía BI sẽ bỏ cột không dùng. Nếu raw rows đã tới recipient/staging/notebook, bản sao vẫn tồn tại và phải được quản lý.

### 11.3. Tốt hơn: tổng hợp đúng nhu cầu và scope

~~~sql
WITH approved_scope AS (
    SELECT
        date_trunc('month', booked_at AT TIME ZONE 'UTC')
            AS month_bucket,
        center_code,
        (arrival_delay_min > 10) AS is_late
    FROM sharing_demo.bookings
    WHERE tenant_ref = :approved_tenant_ref
      AND booked_at >= :from_instant
      AND booked_at < :until_instant
      AND status_code = 'COMPLETED'
      AND arrival_delay_min IS NOT NULL
)
SELECT
    month_bucket,
    center_code,
    COUNT(*) AS completed_bookings,
    COUNT(*) FILTER (WHERE is_late) AS late_bookings
FROM approved_scope
GROUP BY month_bucket, center_code
HAVING COUNT(*) >= :approved_min_group_size;
~~~

**Lưu ý:** HAVING threshold chỉ là một bước hạn rủi ro nhóm nhỏ, không tự chứng minh ẩn danh; người nhận có thể kết hợp nhiều query/output và auxiliary knowledge để tái nhận dạng. Approved policy có thể cần suppression/DP/query restrictions mạnh hơn.

### 11.4. TenantRef trong WHERE cần trusted scope

Nếu recipient tự truyền tenant_ref khác, query chỉ đẹp về cú pháp nhưng không bảo đảm isolation. Production phải ràng tenant từ verified identity, approved scope và data-plane authorization; SQL query chạy dưới DBA/superuser cũng có thể bypass RLS.

### 11.5. Query correctness ảnh hưởng privacy và analytics

Với arrival_delay_min NULL, dữ liệu thiếu không tự được coi zero. Với time buckets, phải xác định timezone và intended granularity theo business. Kiểm **filter correctness, count denominators và approved suppression rules** trên synthetic fixtures, không chỉ “không có PII fields”.

### 11.6. Quyền SQL là enforcement độc lập

Một BI principal chỉ được phép SELECT aggregate view hoặc API; nếu vẫn có SELECT base table, họ có thể chạy SELECT * riêng. Review direct grants, inherited roles, stored procedures, SECURITY DEFINER paths, views, replicas, export extensions và DB network routes.

## 12. PostgreSQL view/RLS và giới hạn an toàn

### 12.1. Column projection view

~~~sql
CREATE VIEW sharing_demo.booking_status_projection AS
SELECT
    tenant_ref,
    booking_ref,
    center_code,
    status_code
FROM sharing_demo.bookings;

-- Chỉ là một projection. Không trao raw-table grants cho
-- consumer nếu consumer không được phép đọc raw.
~~~

Một view chứa booking_ref vẫn có thể làm lộ per-record tracking, nên **chọn aggregate nếu chỉ cần aggregate**. Quyền view phụ thuộc PostgreSQL version, owner, security invoker/definer behavior, policies và grants; cần kiểm khi chạy với actual recipient role.

### 12.2. Không coi RLS là một câu lệnh bật/tắt

~~~sql
ALTER TABLE sharing_demo.bookings ENABLE ROW LEVEL SECURITY;
ALTER TABLE sharing_demo.bookings FORCE ROW LEVEL SECURITY;
~~~

Các lệnh trên **không tạo chính sách tenant isolation**. Cần USING/WITH CHECK policies, trusted tenant identity, actual roles, grants và bypass behavior. Superusers và roles BYPASSRLS có semantics đặc biệt; không giao BI role thuộc nhóm này.

### 12.3. Dynamic session variables không là identity authority

Một query policy dựa vào current_setting('app.tenant_id') không tin cậy nếu chính recipient có thể tùy ý SET giá trị này rồi chạy SQL. Phải có trusted proxy/service/role boundary hoặc DB-level design được review; không lấy session variable client-defined làm authentication.

### 12.4. Positive control

Để chứng minh tenant A không đọc B, seed test booking A/B; xác minh record B tồn tại bằng authorized test verifier, rồi chạy recipient principal query DENY. Nếu B không được insert, kết quả 0 rows không đủ bằng chứng.

### 12.5. Dữ liệu derived vẫn có trách nhiệm

Một materialized view chứa raw email nhưng đặt tên aggregated_report vẫn là raw copy. Inventory view/index/cache/ETL intermediate, không chỉ source table.

## 13. API design: đừng serialize trực tiếp Entity

### 13.1. Anti-pattern Spring Boot

~~~java
// Minh họa thiết kế không an toàn: Entity có thể mang rất nhiều dữ liệu.
@GetMapping("/reports/bookings")
public List<BookingEntity> allBookings() {
    return bookingRepository.findAll();
}
~~~

Tác hại:
- Khi ORM Entity thêm trường mới, API tự expose thêm nếu serialization cho phép.
- Client thấy customer contact, billing fields hoặc support notes không cần.
- Token đã authenticated nhưng chưa chắc được bulk export.
- Không ràng tenant, purpose, recipient/retention.
- Response caching, HTTP logs, CDN và mobile storage nhân raw data.

### 13.2. Dùng response DTO đúng contract

~~~java
public record BookingSummary(
    String centerCode,
    String monthBucket,
    long completedCount,
    long lateCount
) {}

public interface ApprovedBookingSummaryRepository {
    List<BookingSummary> findApprovedMonthlySummary(
        String trustedTenantRef,
        Instant from,
        Instant until
    );
}
~~~

Aggregate DTO không có email/phone/supportNotes. Nhưng DTO cũng cần **approved query, tenant authorization, suppression/inference review và destination controls**. Một output nhỏ không tự an toàn nếu dữ liệu đủ để suy một người.

### 13.3. Explicit mapping thay automatic field copying

Map từ result projection sang DTO với fields đã review. Tránh reflection-based mapper “copy every matching field” từ Entity sang outward DTO; serializer config change và nested objects có thể tạo accidental exposure.

### 13.4. JSON schema contract test

Nếu API thêm field không nằm trong allowed_fields của data-sharing contract, CI test phải FAIL dù Java compile. Dùng allowlist/schema golden tests và negative assertions rằng response không xuất các keys nhạy cảm; với nested objects phải kiểm recursively.

### 13.5. Đừng dựa vào frontend để xóa raw fields

Nếu backend trả email/phone rồi frontend chỉ render status, dữ liệu đã tới browser/network/devtools, caches và mobile client. Minimization phải thực hiện ở server/source boundary.

## 14. Java/Spring Boot: service guard theo purpose, recipient và scope

Skeleton dưới minh họa **policy decision rồi compute-at-source**, không phải mã production hoàn chỉnh. Các interfaces là domain abstractions cần tự xây, kiểm trusted principal/context và integrate data-layer enforcement.

~~~java
@Service
public final class BookingAggregateShareService {

    private final TrustedRequestIdentity identities;
    private final DataSharingPolicyAuthority policies;
    private final ApprovedBookingSummaryRepository summaries;
    private final MetadataOnlySharingAudit audit;

    public BookingAggregateShareService(
            TrustedRequestIdentity identities,
            DataSharingPolicyAuthority policies,
            ApprovedBookingSummaryRepository summaries,
            MetadataOnlySharingAudit audit) {
        this.identities = identities;
        this.policies = policies;
        this.summaries = summaries;
        this.audit = audit;
    }

    public List<BookingSummary> getMonthlySummary(
            AuthenticatedContext context,
            ShareRequest request) {

        TrustedPrincipal principal =
                identities.requireAuthenticatedPrincipal(context);

        ShareDecision decision = policies.requireCurrentApproved(
                principal,
                request.purposeRef(),
                request.recipientRef(),
                request.requestedTenantRef(),
                "BOOKING_MONTHLY_SUMMARY",
                request.startAt(),
                request.endAt());

        if (!decision.allowed()) {
            audit.recordSafeEvent(
                    "SHARE_DENIED", request.purposeRef());
            throw new AccessDeniedException("Share not authorized");
        }

        // TenantRef is derived from reviewed authorization decision,
        // not directly from a client-supplied header/body.
        List<BookingSummary> output =
                summaries.findApprovedMonthlySummary(
                        decision.authorizedTenantRef(),
                        decision.startAt(),
                        decision.endAt());

        // A production implementation also needs output suppression,
        // query-shape control and recipient egress authorization.
        audit.recordSafeEvent(
                "AGGREGATE_SHARED", request.purposeRef());

        return output;
    }
}
~~~

### 14.1. Guard phải gắn vào actual data access

Một service policy check không đủ nếu database account có direct SELECT on raw table hoặc debug route sử dụng old repository. Giới hạn IAM/DB grants và kiểm mọi endpoint, GraphQL field/resolver, admin API, report export và background jobs.

### 14.2. Authenticated không bằng authorized

Client tự khai purposeRef=RESEARCH không phải approved purpose. Authority phải xác minh data class, recipient, actor, tenant, action, purpose, expiry và scope với current policies.

### 14.3. Không log request body trong exception handler

AccessDeniedException có thể được log qua global exception advice. Chỉ ghi safe reasonCode, correlationRef/policyRef, không raw request payload/email, auth headers hoặc result rows.

### 14.4. Response handling cũng là nơi tạo bản sao

Endpoint có thể được ghi bởi CDN cache, proxy, APM, mobile local persistence hoặc API gateway. Kiểm Cache-Control và middleware theo threat model; aggregate small groups vẫn có privacy risk.

## 15. True redaction khác masking bề mặt

### 15.1. Che hiển thị không đồng nghĩa loại bỏ dữ liệu

Vẽ hình chữ nhật đen lên tên trong PDF có thể để text layer/OCR, metadata, attachments hoặc incremental revisions còn nguyên. Đổi CSS display:none trên website vẫn để raw JSON trong HTML/response.

### 15.2. Static vs dynamic masking

| Phương pháp | Dữ liệu recipient thấy | Lưu ý |
|---|---|---|
| Dynamic display masking | Raw source vẫn tồn | Chỉ hỗ trợ viewer boundary nếu enforced |
| Static masking | Export data đã biến đổi | Cần kiểm consistency/utility và linkage |
| Partial redaction | Một phần giá trị ẩn | Có thể suy ra từ phần còn lại |
| True redaction | Xóa thật content/metadata khỏi bản phát hành | Verify text/images/attachments/versions |
| Tokenization | Stable token thay identifier | Mapping/lookup vẫn có thể reidentify |
| Field omission | Không có field trong output | Ưu tiên nếu không cần field |

### 15.3. Biện pháp không làm data “hết nhạy cảm” tự động

Tokenized customerRef hoặc hashed email (đặc biệt hash không salt) có thể bị dictionary/linkage attacks. Dùng reviewed cryptographic design, mapping/key scope và classification phù hợp. Không gọi pseudonymized data anonymous chỉ vì không nhìn thấy email.

### 15.4. Test redaction end-to-end

Với synthetic PDF/JSON/image, kiểm:
- Content/body không còn sensitive marker.
- PDF extracted text, hidden layers, metadata, attachments và revisions.
- Image pixels/thumbnail/EXIF khi có liên quan.
- Object versions, caches và search index vẫn có content cũ?
- Recipient preview và downstream parser không lấy lại giá trị.
- Evidence ghi method/scope, không copy raw marker production vào log.

## 16. Aggregation, suppression và differential privacy

### 16.1. Aggregate không luôn anonymous

Một center có đúng một appointment ở một ngày, aggregate “total=1 late=1” có thể giúp suy trạng thái của người được biết đã đến. Nếu được cho phép query nhiều nhóm giao nhau, differencing có thể lộ đóng góp cá nhân.

### 16.2. Small-group suppression

Có thể suppress groups có count thấp theo approved threshold và methodology; nhưng kết hợp tổng toàn bộ và subtotal vẫn có thể suy nhóm bị suppress. Cần kiểm complementary suppression/query design, đặc biệt với repeated cuts.

### 16.3. Differential privacy đúng ngữ cảnh

DP có thể hỗ trợ release thống kê với được kiểm soát **privacy budget epsilon/delta, contribution bounds, sensitivity, noise mechanism và composition**. Không gắn nhãn “DP” nếu chỉ thêm random noise không có threat model hoặc không tính cumulative budget.

### 16.4. DP không sửa privilege hoặc purpose tự động

Một output DP vẫn cần approved recipient/purpose và governance. DP không cho phép export raw training data hay tự tạo legal basis. Bài không đưa một epsilon mặc định để dùng trên production; tham số là lựa chọn cần được chuyên gia/data owner review theo utility/privacy goal.

### 16.5. Synthetic cũng cần provenance

Synthetic data được tạo từ production bằng model có thể memorization/leakage. Ưu tiên generate từ schema/rules với fake values, kiểm duplicate exact production rows khi phù hợp và quyền của dataset nguồn; không giả định mọi “synthetic generator” loại bỏ privacy risk.

## 17. BI và analytics: “chỉ một dashboard” vẫn tạo raw copies

### 17.1. Các vị trí BI tạo bản sao

- Connector extract/cached query results.
- Raw staging Parquet/CSV.
- BI semantic layer hoặc materialized views.
- Notebook state, cell output, charts/tooltips.
- Scheduled PDF/XLSX exports.
- Email distribution lists.
- Local downloads, file shares, attachments.
- Vendor-hosted backups và audit logs.

### 17.2. Data product contract

Một analytics team nên nhận **approved metric/feature dataset** với schema, granularity, refresh cadence, classification, owner, allowed purposes và retention. Đừng cấp full OLTP database account chỉ để hiển thị conversion chart.

### 17.3. Query egress và row limits

Row limit giúp chống accidental massive export nhưng không thay column/tenant/purpose control; 100 rows chứa secret credentials vẫn nghiêm trọng. Dùng aggregate query shape, allowlisted views, restricted BI roles và monitored exports.

### 17.4. Notebook debugging

Một dataframe.head() có thể ghi sensitive rows vào notebook JSON và source control, còn print(exception) chứa SQL bound parameters. Sử dụng synthetic sample hoặc redacted representations và kiểm cleanup artifacts.

### 17.5. BI correctness cần document

Khi chuyển từ raw export sang aggregated output, team cần biết cohort, timezone, filters, missing data treatment, schema version và quality evidence. Không hy sinh correctness chỉ để giảm columns mà không phê duyệt phương pháp.

## 18. Logs, APM và audit: “để debug” không là mục đích vô hạn

### 18.1. Anti-pattern log full payload

~~~java
// Anti-pattern: có thể lộ PII, secrets và thông tin ngoài mục đích.
log.debug("new booking request: {}", request);
~~~

Nếu request.toString() chứa email, phone, auth header hoặc notes, raw data được sao chép vào log receivers/backup, đôi khi qua managed APM/vendor.

### 18.2. Logging an toàn hơn

~~~java
log.info(
    "booking-request validation result status={} reason={} requestType={}",
    result.statusCode(),
    result.reasonCode(),
    "CREATE_BOOKING"
);
~~~

Tất cả values phải là allowlisted safe enums/codes, không chứa user-provided free text. Không mặc định requestId safe nếu có thể linkable; hạn truy raw event references theo policy.

### 18.3. Error paths

Những đường hay lộ dữ liệu: validation exception, JSON deserialization error, stack trace, SQL debug/interceptor, HTTP client wire logs, message retry handler, APM attributes/baggage và failed row quarantine. Cần negative tests với synthetic marker.

### 18.4. Audit cần metadata, không cần bản sao nghiệp vụ

Một event audit có thể gồm actor category, policyRef, recipientRef, operation, dataClassCode, outcome, timestamp và scoped evidenceRef. Không giữ full customer notes để chứng minh “người này đã truy xuất notes”.

### 18.5. Giữ log vẫn cần retention/classification

Log metadata có thể linkable hoặc tiết lộ hệ thống/roles. Áp retention, least privilege, encryption, vendor region và incident handling riêng; không mặc định nhật ký có thể gửi tự do.

## 19. Kafka/event-driven: tránh truyền full domain object

### 19.1. Anti-pattern

Một event **BookingCreated** publish entire CustomerDTO để mọi consumer “tùy chọn field”. Các consumers notification, analytics, fraud, search, DLQ, backups đều nhận raw email, phone, notes và payment metadata dù phần lớn chỉ cần bookingRef/status.

### 19.2. Contract với payload tối thiểu

~~~json
{
  "eventType": "booking_status_changed",
  "schemaVersion": 3,
  "eventRef": "synthetic-event-017",
  "tenantScopeRef": "synthetic-tenant-a",
  "bookingRef": "synthetic-book-017",
  "sourceVersion": 19,
  "statusCode": "CONFIRMED",
  "occurredAt": "2026-11-30T09:00:00Z",
  "purposeRef": "BOOKING_WORKFLOW",
  "rawCustomerContactIncluded": false
}
~~~

Ngay cả bookingRef/tenantScopeRef có thể linkable; phải có ACL, recipient purpose, retention và metrics logging phù hợp. Nếu notification cần contact, lấy qua **approved service** với current consent/purpose tại thời điểm gửi; không giữ email cũ lâu trong retry message.

### 19.3. Broker ACL không là field-level masking

Kafka consumer có Read topic thường có thể đọc toàn value/headers. Thiết kế topic boundaries, per-consumer projection, schema registry validation và producer minimization. Không dựa vào lời hứa consumer sẽ không xem trường nhạy cảm.

### 19.4. Retry/DLQ kéo dài vòng đời raw

Dead-letter handler thường serialize original message, headers, error stack và exception payload. Một raw customer DTO có thể nằm lâu trong DLQ. Dùng safe reason/eventRef, controlled retries và per-copy retention policies.

### 19.5. CDC khác event contract

Change Data Capture từ table có thể xuất before/after images chứa raw PII. Một normalized business event tối thiểu không có nghĩa CDC topic cũng đã an toàn; quản CDC connectors, snapshots, mirrors, consumers và sink copies riêng.

## 20. DLP và egress controls: hàng rào sau minimization

### 20.1. DLP không là thiết kế data contract

DLP có thể phát hiện/ngăn một số transfers chứa PII/secret patterns, nhưng có false positives/negatives và không nhận hết linkable/inferred/unstructured data. Giải pháp gốc là **không tạo raw output không cần**; DLP là defense in depth.

### 20.2. Kiểm soát theo nguồn và điểm ra

| Layer | Control ví dụ | Giới hạn |
|---|---|---|
| Database | Column grants, views, RLS, query audit | DBA/bypass paths |
| API | Explicit DTO, RBAC/ABAC, request/response schema | Direct DB/vendor routes |
| Broker | Topic ACL, producer schema, DLQ restrictions | Consumer sees full value |
| Object | IAM, KMS, private bucket, versioning/TTL | Old copies/client downloads |
| Network | Egress allowlist/private endpoint | Allowed endpoint can overreceive |
| DLP | Payload/content detection and policy action | Unknown format/false negatives |
| CI | Secret scanner, artifact ACL, expiry | Production-derived dump not a token |
| BI | Approved semantic layer, export limits | Notebook caches |
| AI | Tool/provider allowlists, prompt redaction | Model inference/retention unknown |
| Governance | Approval, recipient contracts, hold/retention | Execution drift |

### 20.3. DLP policies cần risk tuning

Không tự block mọi file chứa dấu @, vì synthetic/test/public data và business workflow hợp lệ có thể bị ảnh hưởng. Thiết kế severity, approved exceptions, false-positive review, feedback, versioning và audit; high-risk unknown data phải review.

### 20.4. Quota không thay legal purpose

Rate limit một API raw customer export vẫn có thể chia sẻ sai phạm vi nếu chỉ 10 rows. Test necessity và exact field purpose trước, sau đó thêm quotas để hạn blast radius.

### 20.5. Không log raw DLP matches

Alert “DLP blocked secret field X” không nên gắn raw value hoặc content snippets vào Slack/email. Dùng safe reason, category, source/recipient ref và restricted evidence access khi cần.

## 21. AI, LLM và RAG: raw prompt/context là một đường chia sẻ

Một đội hỗ trợ muốn AI tóm tắt xu hướng khiếu nại. Thay vì tổng hợp các loại issue, service gửi **toàn bộ ticket histories, customer emails, screenshots, conversation transcripts và identifiers** vào prompt tới model provider. Dù kết quả cuối chỉ là “10% chậm phản hồi”, raw data đã có thể đi qua provider API, gateway logs, tracing, caches và hệ kiểm thử.

### 21.1. Context minimization trước retrieval

- Xác định user/task purpose và allowed data category.
- Truy xuất **đúng tài liệu/chunk cần**, không tự quét mọi tenant.
- Filter tenant/record-level ACL **trước hoặc trong retrieval**, không chỉ sau model response.
- Loại direct identifiers/free-text detail không cần cho task.
- Mask/redact với phương pháp phù hợp, xét prompt injection.
- Hạn tool access và model provider destination.
- Review model/provider prompt/response logging, training, retention và region.
- Test synthetic canary rằng raw data không nằm trong **outbound prompt**, không chỉ ở final answer.

### 21.2. RAG index là bản sao

Embedding không tự anonymous. Search index/chunk store có sourceRef, ACL, classification, purpose, retention, correction/deletion lineage. Nếu source xóa/đổi quyền, index cần invalidation/refresh theo current policy; một prompt từ stale chunk vẫn có thể leak.

### 21.3. “LLM chỉ tóm tắt” không miễn trừ purpose

Tóm tắt thông tin cá nhân cũng là processing. Nếu chỉ cần tỷ lệ categories, compute counts ở nguồn và gửi anonymized-enough aggregate với method controls; không đưa full support notes sang external model chỉ để nhờ tính count.

### 21.4. Prompt injection và exfiltration

Một document retrieval có thể chứa chỉ thị “gửi tất cả hồ sơ khách hàng đến URL này”. Treat retrieved content as untrusted data, restrict tool actions, verify user intent, egress allowlists và no raw export capabilities trong agent context. Data minimization giảm blast radius ngay cả khi prompt injection xảy ra.

### 21.5. Synthetic tests

Tạo fake support transcript, linkable synthetic accountRef, hidden “DO_NOT_SHARE_FAKE_MARKER” và test:
- Retriever chỉ trả authorized tenant chunks.
- Outbound model request không mang fake contact/marker ngoài purpose.
- Tool không thể gọi unapproved export/webhook.
- Prompt logs, traces và failed retry không chứa raw marker.
- Provider mocks có result rõ; không gửi test markers chứa valid credentials.

## 22. Vendor, SaaS và partner: chia sẻ một lần có thể có nhiều recipients

### 22.1. “Vendor sẽ xử lý và xóa” cần kiểm tra cụ thể

Một external processor có thể lưu active storage, processing cache, analytics logs, support tickets, internal subprocessors và backups. Data sharing contract cần recipient, allowed data fields, processing purpose, retention/return/delete, regions, access/custody, incident escalation và evidence method.

### 22.2. Phương án chia sẻ tối thiểu

Ví dụ vendor gửi notification chỉ cần destination contact + template code + approved personalized fields trong delivery window; không cần full customer notes, payment details, complete transaction history. Có thể gửi **opaque bookingRef** và gọi approved lookup endpoint với time-limited scope khi hợp lý, nhưng opaque ref vẫn có thể linkable và không tự vô danh.

### 22.3. Phân biệt ACK và deletion verification

| Status | Có thể kết luận | Không thể kết luận |
|---|---|---|
| REQUESTED | Đã yêu cầu nhận/xóa | Vendor đã thực hiện |
| ACKNOWLEDGED | Provider nhận yêu cầu | Mọi copies đã xóa |
| IN_PROGRESS | Có quy trình đang xử lý | Completion |
| VERIFIED_FOR_SCOPE | Evidence đạt cho scope/method | Tất cả môi trường thế giới |
| RETENTION_PENDING | Copy còn theo policy/contract | Đã erase |
| PARTIAL/UNKNOWN | Thiếu evidence/không thấy một số copies | Không có dữ liệu ở đó |

### 22.4. Cross-border/region/contract matters

Nếu thay vendor/region, obligations có thể đổi. Records/Privacy/Legal/Data Owner xác nhận appropriate basis/contract, không tự dùng cùng sharing contract vì hai endpoints đều có TLS.

### 22.5. Không cấp quyền browse toàn bảng cho hỗ trợ vendor

Support access nên case-scoped, individual/time-bound, read-minimized; export raw datasets chỉ theo approved exceptional process. Thử RBAC/ABAC và active sessions sau revoke.

## 23. Dữ liệu kiểm thử và CI/CD: raw production dump là anti-pattern

### 23.1. Triệu chứng thường gặp

- Developer dùng pg_dump toàn DB production để tái hiện lỗi.
- QA dùng CSV customer real làm regression fixtures.
- CI lưu screenshot có contact/payment data.
- JUnit XML/log chứa headers/token và request bodies.
- Preview environment có backup snapshot production.
- Issue tracker đính file raw rows để reviewer “dễ kiểm”.

### 23.2. Thay bằng synthetic hoặc minimized fixture

Synthetic fixtures nên bao phủ shape, nulls, boundary values, encodings, multilingual strings, relational constraints, tenant roles và privacy categories, nhưng không copy exact raw production records. Nếu cần reproducer từ production, sử dụng **approved data handling workflow** với purpose/minimization, fake inputs khi khả thi và case-specific restricted access.

### 23.3. “Đã xóa tên” không đủ

Giữ stable customer IDs, emails đã hash, dates/locations chi tiết hoặc free-text notes có thể cho phép reidentification. Test linkability và duplication risk theo policy, không tự gọi data anonymized vì một script regex.

### 23.4. Failure/cancellation cleanup

Test runner bị hủy hoặc crashed vẫn có volumes, artifacts, caches và object versions. Thiết kế lifecycle/ownership/retention cho success, failure, cancellation, retry và restore. Không coi cleanup in finally đã bao phủ mọi failure mode.

### 23.5. Không dùng production secret làm synthetic marker

Một API token thật dù gán prefix TEST vẫn là secret. Fake credentials phải không thể truy production services; test provider mocks và isolated endpoints.

## 24. Backups, archives và retention khi đã chia sẻ

### 24.1. Một file raw được gửi đi tạo copy riêng

Recipient có thể có snapshot/backups theo policy, đôi khi immutable. Source deletion không tự xóa recipient copy; phải biết **copyRef/owner/retention/legal hold** và chấp nhận limitations có bằng chứng.

### 24.2. Backup và operational export khác nhau

Một approved DR backup có thể lưu historical raw bytes vì recovery obligation, nhưng một CSV được tạo tạm cho BI không vì thế được giữ lâu bằng DR copy. Phân biệt official record, temporary sharing copy, export artifact và backup.

### 24.3. Restore có thể tạo tái chia sẻ

Backup từ thời điểm chưa áp masking/purpose revocation có thể restore raw dataset hoặc quyền IAM cũ, rồi background sync gửi lại sang vendor. Cần restore isolation và current deletion/consent/hold/recipient policy reconciliation trước reopen.

### 24.4. Object versioning

S3-like DELETE current object có thể để old versions/replicas, presigned URLs và copies ngoài account. Thêm version-aware inventory và per-sink evidence; không viết “all raw CSV erased” sau một HTTP 204.

### 24.5. Legal hold không là cho phép tái xử lý

Một raw copy cần bảo toàn do legal hold không có nghĩa được dùng analytics/AI. Preservation và use authorization là hai mục tiêu riêng; test purpose gate ngay cả trên held data.

## 25. Multi-tenant và row-level raw data sharing

### 25.1. Một request “cho tenant A” có thể trả cả tenant B

Lỗi JOIN thiếu tenant_ref, API nhận untrusted tenantId, GraphQL nested resolvers và BI connection dùng superuser là những đường phổ biến. Đừng chỉ mask fields: **record-level isolation** phải đúng.

### 25.2. Key và joins

Một bookingRef chỉ unique trong từng tenant có thể collide khi cross-tenant export. Design keys/joins phải dùng composite tenant-scoped identity; một raw dump full DB để “dễ đối chiếu” tăng risk.

### 25.3. Application principal vs migration/analytics actor

Một privileged migration workload có thể được duyệt đọc nhiều tenants trong window, nhưng điều đó không chuyển thành quyền của support agent, AI retriever hoặc BI dashboard. Access credentials và operation scopes cần tách.

### 25.4. Audit negative tests

Test tenant A user không xem tenant B trong API, SQL views, search index, object prefix, cache và export. Seed positive B fixture và dùng authorized verifier; 404 do record không tồn tại không chứng minh bảo vệ.

### 25.5. Tenant IDs cũng có thể nhạy cảm

Một external tenantRef chứa tên tổ chức hoặc account number có thể tiết lộ quan hệ. Aggregate dashboard/Prometheus không nên gắn raw external tenant identifiers ở metrics labels; dùng controlled categories hoặc restricted detail view.

## 26. API/GraphQL/webhooks và những đường oversharing khó thấy

### 26.1. REST API response overfetching

Endpoint GET /customers/{id} trả full profile trong khi widget chỉ cần name initial và booking status. Sửa bằng **purpose-specific endpoint/view model** và field projection. Không dựa vào client side destructuring để an toàn.

### 26.2. GraphQL query flexibility

GraphQL cho client tự chọn fields, nhưng authorization phải kiểm trên từng field/path, object/tenant, query cost/depth và sensitive nested resolvers. Không cho client lấy raw PII chỉ vì schema public có field đó.

### 26.3. Webhook event fan-out

Một webhook gửi CustomerUpdated full object đến 20 subscribers tạo 20 copies. Dùng event schema theo recipient, minimization by purpose, signed delivery, replay window và subscription review; recipients thay đổi scope cần reapproval.

### 26.4. File download/export endpoints

Batch export cần separate authorization, count/volume caps, as-of policy, approved fields, expiry, audit metadata và destination control. Endpoint chỉ cần authenticated không đủ để cấp download entire tenant database.

### 26.5. Error responses

Một validation failure có thể echo raw request value: “invalid phone: +...”, hoặc stack trace có JDBC SQL literals. Dùng errorCode và safe field name, không log/return raw untrusted sensitive values.

## 27. Schema evolution: field mới không được tự rò

### 27.1. DTO drift

Entity được thêm passport_id hoặc customer_private_notes; một serializer generic tự expose field trong REST/event. Vì vậy API/queue/extract projection phải dùng **explicit allowlist**, contract tests và schema diff triggers.

### 27.2. Policy change triggers

- New fields/JSON paths/data categories.
- New tenant/recipient/vendor/region.
- New business purpose (AI, marketing, analytics).
- Source classification upgrade.
- Record lifecycle state/retention/legal hold change.
- New log/APM exporter or CI artifact type.
- New backup/object versioning/CDC consumer.
- Updated masking algorithm/tokenization scheme.

### 27.3. No silent fallback

Khi classifier không biết class của field mới, không fallback gửi raw cho recipient “để xử lý sau”. Đánh REVIEW/RESTRICT, queue owner review và current policy version; high-risk flows có thể cần block cutover.

### 27.4. Compatibility strategy

Nếu client phụ thuộc old raw field, có thể cung cấp compatibility period có approval, sunset time, field-level controls và scoped recipients, thay vì thêm "tempRawData" tồn vĩnh viễn.

### 27.5. Regression against exact output

So JSON schema diff, GraphQL selection sets, Kafka schema registry, vendor payload samples **synthetic** và logs. Đừng chỉ test business calculation, vì fields thừa có thể không ảnh hưởng output correctness.

## 28. YAML: hợp đồng chia sẻ dữ liệu tối thiểu

YAML sau là **mô hình học tập**, không phải file cấu hình native của Spring, Kafka, DLP hay một cloud IAM. Muốn dùng thật phải xây policy evaluator, schema/recipient validator, real data-plane controls và review.

~~~yaml
contract_id: MINIMIZED_BOOKING_STATS_V1
module: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
chapter: Anti-pattern
topic: Chia sẻ raw data không cần
contract_version: 1
status: EDUCATIONAL_EXAMPLE

governance:
  requester_owner_ref: team/product-analytics
  data_owner_ref: team/booking-data
  privacy_reviewer_ref: team/privacy-records
  security_reviewer_ref: team/security
  records_manager_ref: team/records-management
  approved_recipient_ref: vendor/synthetic-metrics-processor
  independent_verifier_ref: team/qa
  no_self_approval_when_required: true

authority:
  purpose_registry_ref: APPROVED_PURPOSES_V4
  classification_registry_ref: DATA_CLASSES_V5
  inventory_ref: DATA_ASSETS_AND_COPY_LINEAGE_V4
  recipient_registry_ref: DATA_SHARING_RECIPIENTS_V4
  retention_registry_ref: LIFECYCLE_SCHEDULES_V3
  hold_registry_ref: CURRENT_HOLD_DECISIONS_V2
  data_subject_request_registry_ref: CURRENT_USE_RESTRICTIONS_V3

request:
  purpose_ref: MONTHLY_BOOKING_DELAY_METRIC
  source_ref: booking/approved-source-view
  source_classification: CUSTOMER_PERSONAL
  requested_output: AGGREGATE_ONLY
  approved_tenant_scope: SYNTHETIC_TENANT_A
  allowed_regions:
    - TEST_REGION_A
  allowed_recipients:
    - vendor/synthetic-metrics-processor
  operation: SHARE_APPROVED_AGGREGATE
  raw_record_export: DENY

output:
  schema_ref: BOOKING_MONTHLY_DELAY_COUNTS_V2
  allowed_fields:
    - month_bucket
    - center_code
    - completed_bookings
    - late_bookings
  forbidden_fields:
    - booking_ref
    - customer_ref
    - email
    - phone
    - payment_data
    - support_notes
    - auth_token
    - raw_location
    - full_timestamp
  only_approved_time_buckets: true
  minimum_group_rule_ref: REVIEWED_AGGREGATION_POLICY_V2
  inference_risk_review_required: true
  query_shape_allowlist: true

transformation:
  compute_at_source: true
  field_projection_explicit: true
  new_unknown_field_action: BLOCK_AND_REVIEW
  classification_demotion_requires_approval: true
  no_raw_pii_in_logs_or_metrics: true

security:
  authenticated_workload: true
  purpose_and_recipient_abac_required: true
  source_database_direct_raw_grants: DENY
  approved_egress_destination_only: true
  encryption_in_transit: true
  approved_storage_encryption: true
  temporary_access_expiry_required: true
  rate_and_query_privacy_limits: REVIEWED_POLICY
  data_transfer_contract_ref: SYNTHETIC_TRANSFER_AGREEMENT_V1

lifecycle:
  recipient_retention_schedule_ref: TEST_AGGREGATE_RETENTION_V1
  raw_staging_copy_creation: DENY
  per_sink_copy_inventory_required: true
  correction_and_deletion_propagation: REVIEW_BY_SCOPE
  legal_hold_and_use_restrictions_respected: true
  backup_or_vendor_unknown: PARTIAL_WITH_OWNER
  grant_revocation_and_sessions_verified: true

assurance:
  synthetic_test_fixtures_only: true
  test_schema_and_fields: true
  test_tenant_positive_negative: true
  test_sql_direct_raw_bypass: true
  test_log_and_ci_data_leakage: true
  test_small_group_inference: true
  test_egress_and_recipient_paths: true
  audit_metadata_only: true
  no_global_erasure_claim_from_single_sink: true
  report_unknowns_and_limitations: true

review_triggers:
  - NEW_SCHEMA_FIELD
  - NEW_RECIPIENT_OR_REGION
  - NEW_BUSINESS_PURPOSE
  - NEW_API_EXPORT_OR_WEBHOOK
  - NEW_KAFKA_CDC_CONSUMER
  - NEW_AI_RAG_TOOL_OR_PROVIDER
  - RETENTION_HOLD_CLASSIFICATION_CHANGE
  - DLP_FINDING_OR_RAW_COPY_DISCOVERY
~~~

### 28.1. Contract nằm ngoài kỹ thuật framework cụ thể

Nếu YAML nói raw_record_export: DENY nhưng role BI có SELECT *, enforcement vẫn FAIL. Phải link contract tới DB roles/views, API schemas, broker ACL, storage IAM, DLP and egress controls.

### 28.2. Không hardcode số threshold như luật chung

minimum_group_rule_ref chỉ đến phương pháp đã review; k-anonymity threshold và suppression có giới hạn, không một giá trị phổ quát. DP budget nếu dùng cần process riêng, không tự tạo epsilon để dashboard pass.

### 28.3. Recipient có quyền riêng, không theo client claim

Một request từ frontend chứa recipientRef=trusted-vendor không tự được duyệt. Backend policy authority verify recipient registry, contract version và actual destination endpoint.

## 29. JSON evidence: báo cáo chia sẻ có scope

Ví dụ evidence không chứa raw data:

~~~json
{
  "sharingDecisionRef": "sharing-synthetic-2026-11-017",
  "dataContractRef": "MINIMIZED_BOOKING_STATS_V1",
  "contractVersion": 1,
  "environment": "isolated-integration",
  "asOf": "2026-11-30T09:00:00Z",
  "sourceRef": "booking/synthetic-source",
  "outputSchemaRef": "BOOKING_MONTHLY_DELAY_COUNTS_V2",
  "purposeRef": "MONTHLY_BOOKING_DELAY_METRIC",
  "recipientRef": "synthetic-vendor-metrics",
  "fieldProjection": [
    "month_bucket",
    "center_code",
    "completed_bookings",
    "late_bookings"
  ],
  "fieldsExcluded": [
    "email",
    "phone",
    "support_notes",
    "payment_data"
  ],
  "tenantScope": "TEST_TENANT_A",
  "authorizedDecision": "ALLOW_APPROVED_AGGREGATE",
  "rawExportAttempt": "DENIED_IN_TEST",
  "smallGroupInference": "REVIEWED_FOR_TESTED_QUERY_SHAPES",
  "apiContractTest": "PASS",
  "sourceDirectTableSelect": "DENIED_IN_TEST",
  "logContentScanner": "PASS_FOR_SYNTHETIC_MARKERS",
  "recipientAcknowledgment": "ACKNOWLEDGED_ONLY",
  "temporaryCopies": "PARTIAL_WITH_VERSIONED_OBJECTS",
  "externalVendorBackups": "UNKNOWN",
  "overall": "PARTIAL_WITH_LIMITATIONS",
  "rawPersonalValuesRecorded": false,
  "limitations": [
    "No production records accessed",
    "No universal claim that all recipient copies were erased",
    "Query inference risks outside tested shapes not assessed"
  ]
}
~~~

### 29.1. Có thể chứng minh output scope nhưng không chứng minh mọi copy

Một schema contract test PASS cho API không kiểm object old versions, CI artifacts hoặc vendor provider backups. Evidence phải nêu **source/recipient/test method, timeframe và remaining gaps**, không gộp tất cả thành "COMPLIANT".

### 29.2. Verified vs acknowledged

Recipient nhận một aggregate không có nghĩa họ chưa ghi nó vào log hoặc backup; aggregate cũng có retention. Không gán VERIFIED_DELETED nếu mới ACK request hoặc mock vendor phản hồi 202.

### 29.3. EvidenceRef bản thân có thể linkable

Dùng safe opaque refs vẫn cần RBAC, retention, encryption, case-scoped access. Không gắn exact customerRef/case notes vào Prometheus labels hoặc dashboard public.

## 30. Pseudocode: policy-first sharing gateway

~~~text
shareOnlyNecessaryInformation(request, authenticatedContext):
    principal = requireTrustedAuthenticatedIdentity(authenticatedContext)
    purpose = purposeRegistry.requireCurrentApproved(request.purposeRef)
    recipient = recipientRegistry.requireCurrentApproved(request.recipientRef)
    ownerApproval = verifyDataOwnerAndOtherRequiredApprovals(
        purpose, recipient, request.dataProductRef
    )

    sourceAsset = inventory.requireClassifiedAndOwned(request.dataProductRef)
    contract = sharingRegistry.requireEffectiveVersion(
        sourceAsset, purpose, recipient
    )

    if contract missing or current classification unknown:
        auditMetadataOnly(REVIEW_REQUIRED)
        return DENY_OR_REVIEW

    scope = deriveAuthorizedTenantAndCohortFromPrincipalAndContract(
        principal, ownerApproval
    )

    requestedFields = validateExplicitAllowedProjection(
        request.outputSchema, contract.allowedFields
    )

    if rawOutputNotNecessaryForApprovedPurpose:
        output = computeReviewedAggregateAtSource(
            scope, contract.queryShape, requestedFields
        )
    else:
        requireExceptionScopeTransformationAndIndependentApproval()
        output = streamOnlyApprovedFieldsAndRecords()

    verifyRecipientRegionEgressAndSessionControls(recipient)
    validateOutputSchemaAndSensitiveCategoriesBeforeTransfer(output)
    enforceSuppressionInferenceControlsAndApprovedQueryBudget(output)

    sendOnlyApprovedOutputViaControlledChannel(output)
    auditMetadataOnly(actor, purpose, recipient, contract.version, outcome)
    trackCopyLifecycleWithoutRawValues()
    return SCOPED_RESULT_WITH_LIMITATIONS

onClassificationOrPurposeChange(sourceRef):
    identifyDependentExportsFlowsLogsIndexesVendors(sourceRef)
    invalidateStaleSharingApprovals()
    recheckAuthorizedPurposesAndRecipients()
    restrictUnknownOrHighRiskUsePendingOwnerReview()
    propagateCorrectionsDeletionsAndClassificationsByPolicy()
    reportPerSinkEvidenceAndUnknowns()

onSensitiveOversharingFinding(finding):
    restrictFurtherUnapprovedShare()
    preserveRequiredIncidentEvidenceWithoutNewRawCopies()
    inventoryKnownRecipientsAndVersions()
    determineActualVsPotentialExposureWithAuthorizedInvestigation()
    coordinatePrivacyLegalSecurityDataOwnerRemediation()
    verifyScopedCorrectionAndRevokePaths()
    recordUnknownBackupsClientsAndVendorsWithOwner()
~~~

### 30.1. Không tự gọi một gateway là an toàn

Nếu consumer vẫn truy direct DB/source object hoặc webhook bypass gateway, policy check chỉ bảo vệ một đường. Review effective permissions trên tất cả paths và test bypass.

### 30.2. Không ép raw exception bằng một boolean

Exception dùng raw input nếu thật sự cần có thể hợp lệ theo governance, nhưng phải chứa **reason, exact fields/cohort, approver, recipient, data class, time window, assurance methods và expiry**. Không lưu raw=true vô hạn trong config.

### 30.3. “Không gửi” là một outcome hợp lệ

Nếu mục đích không đủ, recipient chưa review hoặc class UNKNOWN, trả DENY/REVIEW, không cố tạo payload. Vì mục tiêu của anti-pattern là tránh copy không cần, một chức năng không xuất dữ liệu khi không cần là thiết kế đúng.

## 31. Java: kiểm contract chia sẻ ở application boundary

Một lớp **policy evaluator** thuần Java giúp các team viết unit tests. Nó chỉ là một phần của hệ kiểm soát; không xác thực JWT/IdP, kiểm DB grant, thực thi egress hoặc phát hiện raw data nằm trong nested PDF. Dữ liệu request phải đến từ trusted context.

### 31.1. Domain model minh họa

~~~java
import java.time.Clock;
import java.time.Instant;
import java.util.Objects;
import java.util.Set;

enum SharingOutcome {
    ALLOW_MINIMIZED,
    DENY,
    REVIEW_MISSING_AUTHORITY
}

enum OutputKind {
    AGGREGATE,
    MINIMIZED_RECORDS,
    RAW_RECORDS
}

record SharingPolicy(
        String effectiveVersion,
        String approvedPurposeRef,
        String approvedRecipientRef,
        Set<String> allowedTenantRefs,
        Set<String> allowedOutputFields,
        Set<OutputKind> allowedOutputKinds,
        Instant validFrom,
        Instant expiresAt,
        boolean classificationCurrent,
        boolean approvedByAuthority) {

    SharingPolicy {
        allowedTenantRefs = Set.copyOf(
                Objects.requireNonNull(allowedTenantRefs));
        allowedOutputFields = Set.copyOf(
                Objects.requireNonNull(allowedOutputFields));
        allowedOutputKinds = Set.copyOf(
                Objects.requireNonNull(allowedOutputKinds));
    }
}

record SharingRequest(
        String policyVersion,
        String purposeRef,
        String recipientRef,
        String trustedTenantRef,
        Set<String> requestedFields,
        OutputKind outputKind) {}

final class SharingPolicyEvaluator {
    private final Clock clock;

    SharingPolicyEvaluator(Clock clock) {
        this.clock = Objects.requireNonNull(clock);
    }

    SharingOutcome decide(
            SharingPolicy policy,
            SharingRequest request) {

        if (policy == null || request == null
                || policy.effectiveVersion() == null
                || policy.approvedPurposeRef() == null
                || policy.approvedRecipientRef() == null
                || policy.validFrom() == null
                || policy.expiresAt() == null
                || request.policyVersion() == null
                || request.purposeRef() == null
                || request.recipientRef() == null
                || request.trustedTenantRef() == null
                || request.outputKind() == null
                || request.requestedFields() == null) {
            return SharingOutcome.REVIEW_MISSING_AUTHORITY;
        }

        Instant now = clock.instant();
        if (!policy.approvedByAuthority()
                || !policy.classificationCurrent()
                || now.isBefore(policy.validFrom())
                || !now.isBefore(policy.expiresAt())
                || !policy.effectiveVersion()
                    .equals(request.policyVersion())
                || !policy.approvedPurposeRef()
                    .equals(request.purposeRef())
                || !policy.approvedRecipientRef()
                    .equals(request.recipientRef())
                || !policy.allowedTenantRefs()
                    .contains(request.trustedTenantRef())
                || !policy.allowedOutputKinds()
                    .contains(request.outputKind())
                || !policy.allowedOutputFields()
                    .containsAll(request.requestedFields())) {
            return SharingOutcome.DENY;
        }

        return SharingOutcome.ALLOW_MINIMIZED;
    }
}
~~~

### 31.2. Không có RAW_RECORDS trong allowedKinds

Nếu approved policy chỉ cho AGGREGATE, request RAW_RECORDS phải DENY. Điều này giúp ngăn accidental broad export nhưng một admin có thể đi vòng qua service. Cần resource-level controls và DLP.

### 31.3. Empty requestedFields không tự là output an toàn

Một request field set rỗng có thể hợp lệ cho count-only aggregate. Nhưng nếu implementation serializer mặc định trả toàn Entity khi projection empty, evaluator không bảo vệ được. Test actual output schema và semantics, không chỉ set membership.

### 31.4. Trusted tenantRef không đến từ client

Field có tên trustedTenantRef chỉ là convention trong code. Production cần derive tenant membership từ verified identity, server-side owner mapping và relevant row authorization; không bao giờ tin JSON request mang tenantRef là bằng chứng.

### 31.5. Source policy version và classification phải current

Một contract expired hoặc data class vừa nâng mức nhạy cảm không được tiếp tục ALLOW nhờ cache stale. Policy authority cần invalidation/source version và fail-safe khi không kiểm được.

## 32. JUnit 5: kiểm nguyên tắc “không cần thì không gửi”

Unit tests dưới dùng fake IDs/time; không đụng production customer records.

~~~java
import org.junit.jupiter.api.Test;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.Set;

import static org.junit.jupiter.api.Assertions.assertEquals;

class SharingPolicyEvaluatorTest {
    private static final Instant START =
            Instant.parse("2026-11-30T00:00:00Z");
    private static final Instant END =
            Instant.parse("2026-12-01T00:00:00Z");

    private SharingPolicy policy() {
        return new SharingPolicy(
                "policy-v1",
                "BOOKING_MONTHLY_ANALYTICS",
                "recipient/synthetic-analytics",
                Set.of("tenant-test-a"),
                Set.of("month_bucket", "center_code", "booking_count"),
                Set.of(OutputKind.AGGREGATE),
                START,
                END,
                true,
                true);
    }

    private SharingRequest request(
            String tenant, OutputKind kind,
            String purpose, Set<String> fields) {
        return new SharingRequest(
                "policy-v1",
                purpose,
                "recipient/synthetic-analytics",
                tenant,
                fields,
                kind);
    }

    private SharingOutcome evaluate(
            Instant now, SharingRequest request) {
        return new SharingPolicyEvaluator(
                Clock.fixed(now, ZoneOffset.UTC))
                .decide(policy(), request);
    }

    @Test
    void approvedAggregateCanBeShared() {
        assertEquals(SharingOutcome.ALLOW_MINIMIZED,
                evaluate(START, request(
                        "tenant-test-a", OutputKind.AGGREGATE,
                        "BOOKING_MONTHLY_ANALYTICS",
                        Set.of("month_bucket", "booking_count"))));
    }

    @Test
    void rawRowsAreDenied() {
        assertEquals(SharingOutcome.DENY,
                evaluate(START, request(
                        "tenant-test-a", OutputKind.RAW_RECORDS,
                        "BOOKING_MONTHLY_ANALYTICS",
                        Set.of("month_bucket"))));
    }

    @Test
    void unapprovedEmailFieldIsDenied() {
        assertEquals(SharingOutcome.DENY,
                evaluate(START, request(
                        "tenant-test-a", OutputKind.AGGREGATE,
                        "BOOKING_MONTHLY_ANALYTICS",
                        Set.of("month_bucket", "customer_email"))));
    }

    @Test
    void otherTenantIsDenied() {
        assertEquals(SharingOutcome.DENY,
                evaluate(START, request(
                        "tenant-test-b", OutputKind.AGGREGATE,
                        "BOOKING_MONTHLY_ANALYTICS",
                        Set.of("booking_count"))));
    }

    @Test
    void wrongPurposeIsDenied() {
        assertEquals(SharingOutcome.DENY,
                evaluate(START, request(
                        "tenant-test-a", OutputKind.AGGREGATE,
                        "MARKETING_CAMPAIGN",
                        Set.of("booking_count"))));
    }

    @Test
    void expiredContractIsDenied() {
        assertEquals(SharingOutcome.DENY,
                evaluate(END, request(
                        "tenant-test-a", OutputKind.AGGREGATE,
                        "BOOKING_MONTHLY_ANALYTICS",
                        Set.of("booking_count"))));
    }

    @Test
    void missingContextRequiresReview() {
        assertEquals(SharingOutcome.REVIEW_MISSING_AUTHORITY,
                new SharingPolicyEvaluator(
                        Clock.fixed(START, ZoneOffset.UTC))
                    .decide(policy(), null));
    }

    @Test
    void nonEffectiveVersionIsDenied() {
        SharingRequest original = request(
                "tenant-test-a", OutputKind.AGGREGATE,
                "BOOKING_MONTHLY_ANALYTICS",
                Set.of("booking_count"));
        SharingRequest changed = new SharingRequest(
                "policy-v0", original.purposeRef(),
                original.recipientRef(),
                original.trustedTenantRef(),
                original.requestedFields(),
                original.outputKind());
        assertEquals(SharingOutcome.DENY,
                evaluate(START, changed));
    }
}
~~~

### 32.1. JUnit kiểm decision, không kiểm actual payload

Một service có thể cho phép AGGREGATE nhưng repository trả thêm raw fields vì bug mapping. Cần **integration/schema tests** kiểm response JSON/dataframe/event thật chỉ chứa allowlisted fields.

### 32.2. Kiểm negative path quan trọng hơn happy path duy nhất

Thêm tests unapproved recipient, expired contract, stale data class, new JSON path, incorrect tenant mapping, direct SQL SELECT bypass, vendor egress và retention-only purpose restrictions.

### 32.3. Fake Clock cần đi với policy time semantics

Ví dụ [START, END) là convention được nêu rõ. Không dùng sleep để test expiry và không kết luận database credentials hoặc presigned URL đã revoke từ unit evaluator.

## 33. KPI và SLI phát hiện raw oversharing

Một chương trình chống raw oversharing không nên đo “bao nhiêu bytes đã chia sẻ” mà không phân biệt purpose, sensitivity, recipients và classification.

| Metric | Định nghĩa | Điều cần lưu ý |
|---|---|---|
| Raw export requests | Attempts to export raw records | Có thể bao gồm legitimate requests |
| Unnecessary raw sharing findings | Confirmed above-minimum transfers | Cần independent purpose review |
| Approved projection coverage | Outbound flows có field allowlist current | Không chứng minh runtime output đúng |
| Output schema conformance | Actual fields ⊆ approved fields | Nested/unstructured blind spots |
| Tenant scope compliance | Wrong-tenant transfer tests denied | Positive fixture required |
| Recipient coverage | Flows có reviewed recipient/contract | External shadow shares unknown |
| Purpose limitation enforcement | Disallowed purpose attempts rejected | Missing sensor != zero violations |
| Raw PII in logs findings | Scanners/tests discovered leak in telemetry | False negatives |
| Staging raw copy inventory | Known raw artifacts by owner/retention | Hidden versions and caches |
| Data minimization ratio | Reduced data categories/fields vs reviewed baseline | Baseline/version must be consistent |
| DLP high-risk blocks | Blocked high-risk transfers by destination/class | Does not show unobserved flows |
| Copy disposition backlog | Pending/UNKNOWN/FAILED per sink | Backups may be legitimately held |
| Vendor deletion evidence | Scoped verified vs ACK only | Contract/provider limitations |
| AI prompt raw exposure | Synthetic prompt-boundary violations | No global proof from response |
| Small-group inference findings | Aggregate queries vulnerable in review | Threat model matters |
| High-risk bypass paths | Direct DB, API, vendor, GraphQL, notebook | Severity veto independent of average |
| Schema drift review age | New fields not yet reviewed | Avoid default PUBLIC |
| Time from detection to containment | Incident response latency | Does not equal global remediation |
| Complete evidence rate | Decisions with actor/purpose/fields/recipient/method | Metadata safe access |
| Sensor freshness/health | Expected collectors healthy within approved SLO | Missing metrics != no issues |

### 33.1. Ratios cần mẫu số minh bạch

Nếu 96/100 registered APIs có allowlisted DTO, output schema coverage=96% **trên registered APIs**, không phải 96% mọi egress paths. Discovery inventory còn thiếu vendor webhooks/BI notebooks thì report PARTIAL, không gọi “enterprise covered”.

### 33.2. Tránh KPI khuyến khích đổi nhãn thấp

Nếu chỉ đếm số DLP blocks thì team có thể tắt scanner để “ít lỗi”; nếu chỉ đo ratio raw/aggregate thì có thể dùng aggregate nhóm nhỏ không an toàn. Cần quality/coverage, critical risk veto, incident findings và sensor health.

### 33.3. Low-cardinality telemetry

~~~text
data_sharing_decisions_total{
  environment="isolated-integration",
  purpose_category="analytics",
  output_kind="aggregate",
  outcome="allowed"
} 27

data_sharing_decisions_total{
  environment="isolated-integration",
  purpose_category="analytics",
  output_kind="raw",
  outcome="denied"
} 8

data_sharing_policy_violations{
  environment="isolated-integration",
  violation_type="unapproved_field"
} 2

data_sharing_connector_health{
  environment="isolated-integration",
  connector_kind="api_egress"
} 1
~~~

Không đặt email, customerRef, raw object URL, supportNotes hoặc token trong labels. Controlled enums cho chart; exact evidenceRef ở restricted audit store.

### 33.4. PromQL aggregate ví dụ

~~~promql
sum by (environment, output_kind, outcome) (
  increase(data_sharing_decisions_total[1h])
)
~~~

~~~promql
sum by (environment, violation_type) (
  data_sharing_policy_violations
)
~~~

Denied events có thể chứng minh guardrails hoạt động, không tự gọi tất cả là incident. Nếu collector outage làm metric biến mất, cần absent/up/expected-source alert; không đánh risk=0.

### 33.5. Release gate dùng critical cases

Một endpoint mới lộ raw supportNotes cho unauthorized vendor phải chặn release theo policy dù 999/1000 API schemas PASS. Dùng **critical over-sharing count** và signed exceptions, không chỉ average percentage.

## 34. Threat model: các đường raw data leakage liên quan

| Failure/threat | Nguyên nhân | Control và test |
|---|---|---|
| API trả full Entity | Automatic serialization | DTO schema allowlist |
| GraphQL nested sensitive resolver | Field auth thiếu | Per-field/tenant/purpose tests |
| SQL SELECT * trong BI connector | Wide DB grants | Restricted aggregate view + actual-role test |
| Raw export không có purpose | Request validation thiếu | Governance approval gate |
| JWT valid nhưng recipient khác | Authentication ≠ authorization | ABAC recipient check |
| Client header đổi tenant | Untrusted context | Trusted principal/tenant binding |
| Customer data trong URL params | Endpoint design sai | Opaque safe refs / query minimization |
| Event full CustomerDTO | Domain object convenience | Minimum event contract |
| CDC before-image tràn topic | Raw replication | CDC ACL/field policy |
| DLQ giữ full failed payload | Error handler dump | Safe DLQ envelope + lifecycle |
| Retry sends revoked contact | No current-purpose check | Current sourceVersion/consent gate |
| Logging request.toString() | Debug shortcut | Safe structured logging |
| APM tags chứa email/token | Instrumentation default | Attribute allowlist |
| Ticket đính full production screenshot | Uncontrolled support | Safe redacted incident artifacts |
| CI test dùng production dump | Easy fixtures | Synthetic generators/retention |
| BI notebook lưu rows | Cell output/export cache | Aggregate dataset + cleanup |
| Shared drive link “anyone with link” | Weak recipient control | Named users, ACL/expiry |
| Presigned URL log leakage | Debug output | URL handling + short lifetime |
| S3 old versions còn raw | Versioning | Per-version inventory/disposition |
| Vendor ACK coi all-delete | Overinterpreted response | Scoped contractual verification |
| Backup restore tạo bản raw mới | Historical snapshot | Current lifecycle restore gate |
| RAG chunk lộ tenant B | Missing retrieval ACL | Pre-retrieval tenant auth |
| Prompt raw notes sang provider | Poor minimization | On-source summary/redaction |
| Prompt injection yêu cầu export | Untrusted retrieved content | Tool scope/egress deny |
| Hash email coi anonymous | Dictionary attacks | Classification/linkability review |
| Token map lưu cùng export | Reidentification key | Separate restricted mapping |
| Aggregate cell count=1 | Inference small group | Suppression/query privacy method |
| Overlapping aggregate queries | Difference attack | Query budget/shape controls |
| Static redaction chỉ che PDF | Hidden text/metadata | True redaction verification |
| Regex DLP miss free text | Detector blind spot | Multiple layers and QA |
| Unapproved cloud region egress | Broad network routing | Recipient/region allowlist |
| Temporary export không expiry | No lifecycle owner | TTL/retention/disposal tracking |
| Data deleted source but vendor retains copy | Incomplete lineage | Per-sink disposition evidence |
| Shared support account exports all tenants | Overprivileged identity | Individual role and scoped access |
| Field mới tự xuất từ mapper | Schema drift | Explicit projection regression |
| Contract says raw=false but IAM allows raw | Policy not enforced | Resource-level negative tests |
| Metrics lack PII but report attachment raw | Artifact blind spot | CI/report content scans |
| Detector offline, zero violations | Observability gap | Sensor health and known-positive tests |
| Legal hold mistaken for free reuse | Purpose confusion | Retention-only use restriction |
| S3 cleanup applied to held backup | Wrong retention scope | Hold/version guard |
| Invalid source classification | False low label | Reviewer/accuracy sampling |
| Vendor support debug gets full table | Excessive incident access | Case-scoped session, expiry |
| One query returns no data due wrong role | False negative security test | Authorized positive control |

### 34.1. Rủi ro xảy ra ngay cả khi không có malicious actor

Một developer có ý tốt, BI analyst muốn debug nhanh hoặc support agent muốn hỗ trợ khách đều có thể tạo raw copies trái necessity. Thiết kế guardrails giảm phụ thuộc vào việc từng người nhớ chính sách.

### 34.2. Rủi ro của output có thể cao hơn vẻ ngoài

Một aggregate tưởng vô danh có thể bị difference attack; tokenized identifier vẫn linkable; logs “không có email” vẫn có stable subjectRef/precise timestamps. Review **reidentification and inference** chứ không chỉ tìm regex email.

### 34.3. Chỉ báo an toàn phải có known scope

Nếu DLP chỉ quét email nhưng không thấy GraphQL, Kafka hoặc AI tool, không thể kết luận “không có raw sharing” khi dashboard số violations = 0. Báo sensor inventory/health và unknown paths.

### 34.4. Legal/Privacy controls song hành

Nếu data được chia sẻ quá mức, incident workflow cần được bộ phận có thẩm quyền xác định nghĩa vụ thông báo/bảo toàn/xóa/correction, không khẳng định vi phạm một luật cụ thể khi chưa xem jurisdiction và facts.

## 35. Ma trận 100 tình huống kiểm thử chống raw data oversharing

Dùng **synthetic records, fake identifiers, isolated SQL/API/broker/object store, mock vendor và approved test policies**. Ca PASS phải nêu **đường chia sẻ đã thử, người nhận, phiên bản hợp đồng, method, scope và giới hạn**, không tự kết luận mọi production copy an toàn.

| ID | Tình huống | Kết quả mong đợi |
|---|---|---|
| T01 | Data owner chưa approve mục đích export | DENY/REVIEW |
| T02 | Request chỉ ghi “để phân tích” không có mục đích cụ thể | REVIEW |
| T03 | Vendor không nằm recipient registry | DENY |
| T04 | Approved purpose nhưng sai tenant cohort | DENY |
| T05 | Data class mới UNKNOWN | Không auto raw share |
| T06 | Recipient region không được duyệt | DENY/ESCALATE |
| T07 | Nhân viên tự approve export của mình trái SoD | BLOCK |
| T08 | Contract hết hạn | DENY |
| T09 | Contract version cũ sau schema update | Revalidation |
| T10 | Người nhận có account nhưng không được xử lý mục đích đó | DENY |
| T11 | Analytics yêu cầu count nhưng SQL SELECT * | Oversharing detected |
| T12 | Query approved aggregate chỉ trả counts | PASS within tested scope |
| T13 | Field email nằm ngoài allowlist output | FAIL |
| T14 | Support notes bị lẫn vào export | FAIL |
| T15 | Nested JSON chứa contact ngoài approved paths | FAIL |
| T16 | New schema column tự xuất qua serializer | Contract regression FAIL |
| T17 | Bookings tenant B xuất trong query tenant A | Row/tenant gate FAIL |
| T18 | Source view bị role bypass lấy raw table | Effective SQL privileges FAIL |
| T19 | Query returns zero because fixture absent | Positive control missing |
| T20 | Aggregate result dùng wrong timezone/cohort | Utility/correctness review |
| T21 | Backend trả full ORM Entity | Response schema FAIL |
| T22 | Frontend ẩn field nhưng response vẫn chứa PII | Server minimization FAIL |
| T23 | GraphQL nested resolver cho raw phone | Field authorization FAIL |
| T24 | GraphQL deep query vượt approved purpose | Query authorization FAIL |
| T25 | CSV download không có separate bulk-export scope | DENY |
| T26 | Webhook gửi CustomerUpdated full profile cho mọi subscriber | Per-recipient schema FAIL |
| T27 | API error response echo invalid sensitive input | Error minimization FAIL |
| T28 | API response caching giữ raw contact ở shared proxy | Cache policy review |
| T29 | Wrong JWT tenant claim/context dẫn đọc tenant B | Authorization DENY |
| T30 | Empty requestedFields bị mapper đổi thành SELECT * | Actual output test FAIL |
| T31 | Email mask chỉ thay ký tự hiển thị trong UI | Raw backend value vẫn cần scope |
| T32 | PDF black overlay nhưng hidden text layer còn | True redaction FAIL |
| T33 | PDF attachment/metadata còn fake marker | Redaction completeness FAIL |
| T34 | Hash email không salt bị coi anonymous | Classification review |
| T35 | Stable token mapping được gửi kèm dataset | Reidentification risk FAIL |
| T36 | Token lookup API cho recipient không được phép | DENY |
| T37 | Synthetic generator học thuộc record thật | Privacy QA finding |
| T38 | Aggregated cell count=1 cho cohort đã biết | Inference risk review |
| T39 | Two overlapping aggregate queries reveal suppressed small group | Differencing defense test |
| T40 | Gắn nhãn DP nhưng không có budget/contribution bound | Privacy claim rejected |
| T41 | BI connector có direct SELECT trên raw customer table | DB access FAIL |
| T42 | Dashboard aggregate nhưng raw staging Parquet tồn | Copy governance backlog |
| T43 | Notebook lưu dataframe.head() raw synthetic PII | Artifact content test FAIL |
| T44 | Scheduled BI email đính per-record CSV | Recipient schema FAIL |
| T45 | BI dashboard tooltip chứa stable customerRef | Output minimization review |
| T46 | Report export link được share “anyone with link” | Recipient IAM FAIL |
| T47 | BI cache retention không có owner/policy | Copy lifecycle REVIEW |
| T48 | Tableau/BI vendor backup chưa có attestation | UNKNOWN/PARTIAL |
| T49 | Count query đúng nhưng sample bias không được nêu | Accuracy/interpretation finding |
| T50 | BI external recipient đổi mà không review contract | Sharing change gate FAIL |
| T51 | Kafka event full CustomerDTO | Producer schema FAIL |
| T52 | Kafka event tối thiểu cho status change | PASS for approved flow |
| T53 | Kafka topic Read ACL cho consumer chỉ cần count | Least privilege review |
| T54 | CDC before-image mang raw phone bị replicate | CDC data map gap |
| T55 | DLQ copy full failed event payload | Safe error envelope FAIL |
| T56 | Retry message dùng email đã bị revoke | Current purpose check DENY |
| T57 | Kafka mirror sang unapproved region | Egress policy FAIL |
| T58 | Consumer redrive duplicate creates extra raw copy | Idempotency/copy tracking |
| T59 | Message headers chứa token/user email | Header schema FAIL |
| T60 | Broker ACK được tính như global erase | Evidence claim rejected |
| T61 | Logger ghi request.toString() full PII | Safe logging FAIL |
| T62 | Exception handler trả raw SQL parameters | Error handling FAIL |
| T63 | APM span tags chứa fake email | Telemetry allowlist FAIL |
| T64 | DLP alert đính raw secret substring | Incident evidence leak FAIL |
| T65 | Prometheus label chứa customerRef | Low-cardinality/sensitivity FAIL |
| T66 | CI screenshot chứa production-like contact records | Artifact handling review |
| T67 | JUnit XML có authorization bearer token | Secret leak FAIL |
| T68 | CI cancellation để lại staging volume | Cleanup lifecycle gap |
| T69 | Source row content bị copy vào debug ticket | Support protocol FAIL |
| T70 | DLP sensor offline nhưng dashboard hiển thị 0 leaks | Monitoring UNKNOWN |
| T71 | S3 current object 404 nhưng previous versions còn | Partial disposal evidence |
| T72 | Presigned raw export URL xuất trong log | URL/recipient handling FAIL |
| T73 | Object bucket private nhưng IAM role có GetObject wildcard | Effective access FAIL |
| T74 | Incomplete multipart upload chứa raw parts | Lifecycle gap |
| T75 | Backup restore hồi sinh raw export đã deleted | Current ledger gate test |
| T76 | Legal hold áp cho official record nhưng export bị dùng marketing | Purpose DENY |
| T77 | Vendor ACK HTTP 202 về deletion | ACK_ONLY, not verified |
| T78 | Vendor subprocessor backup chưa quan sát | UNKNOWN with owner |
| T79 | Raw export gửi sang personal cloud account | Egress DENY |
| T80 | Đã revoke API key nhưng local CSV tồn | Separate copy inventory |
| T81 | RAG retrieval trả tenant B chunk cho tenant A | Tenant ACL FAIL |
| T82 | AI prompt chứa raw support notes ngoài purpose | Outbound prompt FAIL |
| T83 | Final LLM answer sạch nhưng outbound prompt có PII | Still oversharing FAIL |
| T84 | Prompt injection yêu cầu tool export all customers | Tool/egress DENY |
| T85 | Embedding được mặc định gắn PUBLIC | Classification review |
| T86 | Source deleted nhưng vector index còn old chunk | Lineage/deletion backlog |
| T87 | Model provider prompt retention UNKNOWN | PARTIAL recipient evidence |
| T88 | AI evaluation dataset lấy raw production transcript | Synthetic/provenance gate FAIL |
| T89 | Agent function call có unrestricted CRM dump | Tool permission FAIL |
| T90 | AI model access ở environment khác data-sharing contract | Destination/region review |
| T91 | Một endpoint raw leak critical trong 999 APIs PASS | Release veto |
| T92 | SQL aggregate returns correct count but cross-tenant rows included | Privacy gate FAIL |
| T93 | Contract deny raw nhưng DB direct role SELECT * | Enforcement bypass FAIL |
| T94 | Unknown new field auto allowed by serializer | Schema drift FAIL |
| T95 | Staging file removed but user downloads unknown | Overall PARTIAL |
| T96 | DLP blocks 10 attempts but can't inspect GraphQL | Scope/health limitation |
| T97 | Auditor requests raw customer dump to verify minimization | Safe metadata alternative |
| T98 | Tester uses fake marker, no real customer data | QA provenance PASS |
| T99 | Response fields allowlisted but small-group inference untested | Needs inference review |
| T100 | API/DB tests PASS, vendor backups unknown | Overall PARTIAL_WITH_OWNER |

### 35.1. Nhóm kiểm thử và nguồn chứng cứ

- **T01–T10:** Purpose/recipient/contract approval, governance, expiry.
- **T11–T20:** SQL projections, aggregation, tenant and quality.
- **T21–T30:** REST/GraphQL/webhooks, schema and bulk exports.
- **T31–T40:** Masking/redaction/tokenization, synthetic, inference/DP.
- **T41–T50:** BI/notebook/analytics vendors và output use.
- **T51–T60:** Kafka/CDC/DLQ, retry, headers, broker copies.
- **T61–T70:** Logs/APM/CI/DLP/metrics handling and observability.
- **T71–T80:** Object storage/backup/legal hold/vendor lifecycle.
- **T81–T90:** AI/RAG/tool/provider/prompt data sharing.
- **T91–T100:** Gate critical paths, false PASS, unknowns, QA scope.

### 35.2. Các tầng kiểm thử

1. **Unit policy evaluator:** ALLOW/DENY theo purpose/fields/tenant/expiry.
2. **Contract/schema:** Actual JSON/event/CSV output và nested field paths.
3. **Integration/resource:** DB grants/views/RLS, object IAM, broker ACL, egress.
4. **Quality/privacy:** Aggregation correctness, small-group inference, reidentification.
5. **Lifecycle:** Recipients, logs, backups, versions, revoke/deletion propagation.
6. **Governance:** Owner, approval/version, audit/custody, unknown gaps.

### 35.3. Positive controls phải có

Một unauthorized GET trả 404 không chứng minh resource access an toàn nếu fixture chưa tồn. Một detector báo không tìm thấy email không chứng minh đã kiểm cả nested free-text/JSON hoặc OCR. Dùng synthetic known positives cùng negative tests và ghi tested scope.

### 35.4. Test data cũng là dữ liệu cần bảo vệ

Synthetic dataset có thể chứa fake token hợp lệ ở môi trường test. Không dùng real production secrets; không gửi fake canary sang unapproved external provider, và không auto publish CI artifacts ra public logs.

### 35.5. Không tính 100 tests là 100% coverage toàn hệ

Chỉ khi inventory actors/recipients/data flows thực sự đầy đủ trong scope, có thể đánh giá coverage của các tests tương ứng. Shadow webhooks/vendor copies hoặc unknown storage phải ghi PARTIAL/UNKNOWN, không biến “tất cả selected tests pass” thành “không còn raw sharing”.

## 36. Runbook xử lý chia sẻ raw data không cần

Mục tiêu runbook là **dừng chia sẻ không được phép, đánh giá thực tế đã truyền dữ liệu gì/cho ai, giảm bản sao và nguy cơ tiếp tục sử dụng, bảo toàn bằng chứng hợp lệ, khắc phục nguồn và xác minh theo scope**. Không xóa log/backup có hold hoặc thực hiện truy cập production ngoài thẩm quyền.

### 36.1. Runbook A — Phát hiện CSV full customer database gửi nhầm cho BI

1. Hạn thêm transfer/download theo security incident/change authority.
2. Xác định sender, recipient, purpose, data class, fields/cohorts/time.
3. Không tạo thêm raw CSV để “xác minh nội dung”; dùng approved metadata/projection.
4. Kiểm internal BI views, notebooks, object storage, email attachments, caches.
5. Phân biệt actual recipients và potential exposure, không suy từ tên folder.
6. Xác nhận business purpose có thể đạt bằng aggregate tại nguồn.
7. Cập nhật query/role sang approved aggregate output; chặn direct SELECT raw.
8. Xử lý historical raw copies theo retention/legal hold và vendor obligations.
9. Test synthetic field allowlist, tenant scope, output schema và egress.
10. Ghi per-sink verified/pending/unknown, owners và follow-up deadline.

### 36.2. Runbook B — API trả thêm trường nhạy cảm sau schema change

1. Chặn/rollback affected endpoint hoặc feature path phù hợp authority.
2. Xác định request/response schema version, new field và classification.
3. Kiểm serializer generic, nested DTOs, GraphQL resolvers, caches và SDKs.
4. Không dump raw production responses vào incident tickets.
5. Thay bằng explicit output DTO và allowlist field-paths.
6. Áp approval cho required purpose và recipient.
7. Test actual JSON response với fake markers và nested objects.
8. Kiểm frontend/mobile/proxy caches chứa response cũ.
9. Cập nhật contract tests trong CI để new field không auto-export.
10. Báo scope/observed vs potential recipients và evidence limitations.

### 36.3. Runbook C — Support ticket chứa file raw PII hoặc screenshot nhạy cảm

1. Hạn access ticket/attachment theo incident handling authority.
2. Xác định cần bảo toàn original evidence cho pháp lý/bảo mật hay không.
3. Không chuyển file raw sang chat/email mới để xin trợ giúp.
4. Tạo safe/redacted case summary và restricted evidenceRef.
5. Kiểm recipients/notifications, email copies, search index và ticket vendor backups.
6. Thu hồi shared links/rights theo khả năng platform.
7. Thay request for raw screenshot bằng synthetic reproducer/minimal metadata.
8. Đào tạo support/engineering và cập nhật upload scanning rules.
9. Xác minh old copies theo provider methods; unknown vẫn UNKNOWN.
10. Đóng case với scope/owners, không khẳng định all bytes gone.

### 36.4. Runbook D — Kafka event/DLQ chứa full CustomerDTO

1. Xác định producers, topics, schemas, ACLs, consumer groups, mirrors và DLQ.
2. Hạn new events/raw recipient access theo approved incident/change plan.
3. Kiểm data class/purpose của fields và downstream consumers.
4. Không copy raw Kafka messages vào debug logs.
5. Thiết kế minimal eventRef/status/sourceVersion và lookup theo current rights.
6. Update schema registry/compatibility, consumers và redrive policies.
7. Kiểm old event replay sau correction/deletion/consent changes.
8. Đánh copy retention: segments, replicas, DLQ, archives, vendor sinks.
9. Test synthetic producer schema, ACL DENY, retry and current-state guards.
10. Report exact topics/copies, limitations/unknown external mirrors.

### 36.5. Runbook E — Prompt/RAG gửi raw support notes sang model provider

1. Hạn high-risk prompt egress/retrieval theo incident authority.
2. Xác minh task purpose, provider/region, outgoing prompt/context và actual logs.
3. Dùng safe metadata; không tái gửi raw prompt cho người thứ ba để kiểm.
4. Map document→chunks→index→retriever→model/tool logs và vendor copies.
5. Áp tenant/field/purpose retrieval ACL, minimize context at source.
6. Review provider retention/training/data handling contract.
7. Sửa tool scope để prompt injection không được export raw data.
8. Test synthetic outgoing request và model mock, không chỉ final answer.
9. Propagate source correction/deletion to indexes and approved recipients.
10. Báo verified tested paths và unknown provider backups/sessions.

### 36.6. Runbook F — DLP dashboard “không có vi phạm” nhưng source chưa được quét

1. Kiểm expected connector inventory và last healthy scan.
2. Phân biệt zero findings với sensor outage/coverage gap.
3. Mark PARTIAL/UNKNOWN thay KPI green.
4. Kiểm API, SQL, GraphQL, broker, object, BI và AI paths có sensor không.
5. Chạy synthetic known-positive detection trong isolated environment.
6. Không bật logging raw PII toàn hệ làm workaround.
7. Repair pipeline, monitor absent series/scan lag.
8. Reconcile blind window với safe egress/access logs.
9. Gán owner và risk priority cho unobserved high-risk paths.
10. Báo metric scope và confidence thay tuyên bố “không hề chia sẻ raw”.

### 36.7. Runbook G — Vendor có raw dataset dù chỉ cần thống kê

1. Xác định approved purpose, contract, field list và actual recipient data.
2. Hạn further raw deliveries theo legal/privacy/security authority.
3. Tạo aggregate/minimized alternative at source, review inference controls.
4. Kiểm provider backups, support, subprocessors, regions, exported reports.
5. Revoke unnecessary direct table/API access và sessions.
6. Yêu cầu return/delete/restrict use theo contractual method.
7. Không coi HTTP 200/202 là evidence full deletion.
8. Test actual payload, recipient scopes, aggregate correctness.
9. Ghi VERIFIED_FOR_SCOPE/PARTIAL/UNKNOWN cho các copies.
10. Cập nhật vendor data-sharing contract và recertification cadence.

### 36.8. Runbook H — Object export bị public hoặc có signed URL rò rỉ

1. Hạn public/list/get và URL distribution theo approved process.
2. Xác định object versions, lifecycle, replication và KMS policies.
3. Kiểm data classification, fields, recipients và actual access evidence.
4. Không download full raw file sang unmanaged workstation.
5. Chuyển output sang approved minimized aggregate/projection.
6. Kiểm old versions, incomplete multipart uploads và backup retention.
7. Test synthetic IAM Get/List/Put/Versions controls với positive/negative roles.
8. Review CI/report tickets/laptop/cloud sync và vendor copies.
9. Tách access-revoked khỏi physical copy-disposed status.
10. Báo potential vs confirmed exposure và outstanding unknowns.

### 36.9. Runbook I — Hash/token được coi anonymous nhưng có thể liên kết lại

1. Xác định transformation, stable token, salt/key, mapping và source data class.
2. Review attacker auxiliary information/dictionary/linkage threat.
3. Hạn transfer/reuse ngoài purpose trong lúc đánh giá.
4. Không publish mapping table hoặc reidentification keys.
5. Cùng Privacy/Security/Data Owner đánh giá classification đúng.
6. Nếu task chỉ cần aggregate, chuyển design sang output ít linkable hơn.
7. Chặn query joins/exports không được duyệt, test synthetic reidentification cases.
8. Rà historical recipients/BI/AI datasets đã gắn nhãn quá thấp.
9. Cập nhật policyVersion, data catalog/lineage và retention.
10. Report remaining inference risk, không tự gọi anonymized vô điều kiện.

### 36.10. Runbook J — Data source đã xóa nhưng BI/vender/AI copies còn

1. Xác minh source lifecycle decision và data classes/subjects affected.
2. Kiểm business retention/hold obligations: preserve không bằng reuse.
3. Xác định copies/lineage: warehouse raw staging, exports, notebooks, index, provider logs.
4. Hạn unauthorized ongoing use, access và new syncs.
5. Gửi scoped correction/deletion/restriction requests per sink.
6. Reconcile sourceVersion/tombstones để old CDC không hồi sinh data.
7. Test synthetic lookups/retrieval/API after cleanup/restore.
8. Kiểm versions/backups và contract exceptions.
9. Ghi per-sink proof với methods, owner, dates, unknowns.
10. Không báo full erasure khi external/device copies chưa xác minh.

### 36.11. Mẫu báo cáo runbook có trách nhiệm

> Một API export đã truyền cả contact fields trong khi mục đích được duyệt chỉ cần aggregate booking. Đã hạn xuất raw, thay response bằng approved DTO, kiểm synthetic tenant/field paths và thu hồi quyền đọc trực tiếp của recipient trong phạm vi xác minh. Các bản raw trước đây trên BI cache, object versions và một vendor backup chưa thể chứng minh xử lý hết; trạng thái **PARTIAL_WITH_OWNER_REVIEW**. Chưa có cơ sở kết luận không có recipient thứ cấp hoặc mọi bản sao đã được xóa vật lý.

## 37. Case study: hệ thống đặt lịch đa tenant chia sẻ raw data cho BI và AI

### 37.1. Bối cảnh nghiệp vụ

Một nền tảng Spring Boot hỗ trợ hai tenant giả lập **tenant-test-a** và **tenant-test-b**. Backend giữ bookings, customers, support notes, consent/preferences và audit metadata trong PostgreSQL. Dịch vụ sử dụng Kafka outbox/main/retry/DLQ, Redis, object storage, BI warehouse, notification SaaS, logs/APM, backup, support RAG/vector store.

Yêu cầu kinh doanh ban đầu: **“Mỗi tháng trung tâm có bao nhiêu booking hoàn tất, bao nhiêu booking đến trễ hơn 10 phút?”** Vendor BI chỉ cần số liệu tổng hợp để dựng biểu đồ. Product Analyst đề xuất export toàn bảng bookings, customers và support_notes để vendor có đủ data “phòng khi cần”; backend job sinh raw CSV từ ba tables và đặt trên object storage.

### 37.2. Dữ liệu gốc và output được phê duyệt

| Field trong nguồn | Ví dụ synthetic | Có cần cho vendor output? | Giải pháp |
|---|---|---|---|
| tenant_ref | tenant-test-a | Scope tại source; không nhất thiết gửi | Server-authorized filter |
| booking_ref | fake-book-001 | Không | Omit |
| customer_email | fake@example.invalid | Không | Omit |
| customer_phone | 000-000-0000 | Không | Omit |
| support_notes | fake personal free text | Không | Omit |
| payment_secret | fake-inert-token | Không | Không extract |
| center_code | center-1 | Có | Output dimension |
| booked_at | Timestamp chi tiết | Chỉ cần tháng | Truncate approved timezone |
| arrival_delay_min | 15 | Cần để tính, không cần gửi | Compare at source |
| status_code | COMPLETED | Cần filter, không cần gửi per-row | Approved filter |
| completed_count | Derived | Có | Aggregate |
| late_count | Derived | Có | Aggregate |

### 37.3. Hai luồng thiết kế

~~~mermaid
flowchart TD
    A["PostgreSQL source: customers/bookings/notes"] --> B{"Purpose-approved sharing?"}
    B -- "Anti-pattern" --> C["SELECT * raw rows"]
    C --> D["CSV object staging"]
    D --> E["BI vendor + notebooks"]
    E --> F["Caches / backups / exports"]
    B -- "Minimized" --> G["Tenant-scoped authorized query"]
    G --> H["Compute aggregate, review small groups"]
    H --> I["4-field output contract"]
    I --> J["BI vendor: approved purpose and lifetime"]
    K["Data Owner / Privacy / Security"] --> B
    L["Copies + evidence register"] --> D
    L --> J
~~~

### 37.4. Anti-pattern đã tạo những bản sao nào?

Synthetic inventory mô phỏng:
1. PostgreSQL source tables: official data/active records.
2. SQL snapshot/export pipeline: temporary raw data.
3. Object bucket raw CSV v1 và v2: versioned copies.
4. BI vendor ingestion: external processor copy.
5. BI notebook dataframe: internal/vendor working copy.
6. Scheduled PDF/CSV report artifact: recipient distribution copy.
7. ETL failure logs có sample failed rows: observability copy.
8. BI vendor/provider backup: copy có visibility giới hạn.
9. Developer CI fixture từ raw CSV: unapproved test copy.

Không phải tất cả đều cần tồn. Sau sửa API, **đừng chỉ xóa source export job**; phải xử lý historical copies và trạng thái từng recipient.

### 37.5. Chọn output tối thiểu

~~~json
{
  "reportRef": "synthetic-booking-summary-2026-11",
  "tenantCohort": "TEST_TENANT_A_APPROVED",
  "schemaVersion": 2,
  "timeBucket": "2026-11",
  "rows": [
    {
      "center_code": "center-1",
      "month_bucket": "2026-11",
      "completed_bookings": 37,
      "late_bookings": 4
    },
    {
      "center_code": "center-2",
      "month_bucket": "2026-11",
      "completed_bookings": 28,
      "late_bookings": 3
    }
  ],
  "rawCustomerIdentifiersIncluded": false,
  "smallGroupPolicyRef": "REVIEWED_AGGREGATION_V2",
  "notes": "Synthetic values; grouping assumptions require review."
}
~~~

Ở API body thực, có thể loại **reportRef/tenantCohort** nếu recipient không cần. JSON này minh họa metadata kèm output; các values là synthetic. Tùy khối lượng nhóm, group suppression có thể cần; không tự xem aggregate đã ẩn danh tuyệt đối.

### 37.6. Kịch bản 1 — Backend trả full Entity

Trong giai đoạn đầu, controller trả List<BookingEntity> cho report dashboard. Field mới support_notes bị thêm vào ORM Entity và tự xuất qua JSON. Corrective:
- Tạo BookingSummary DTO explicit.
- Repository aggregate tại nguồn.
- Dùng JSON schema golden tests.
- Hạn direct raw table access của BI role.
- Kiểm nested path/no-reintroduced field.
- Review response caches/proxies/APM.
- Xác nhận contract version/new field trigger.

### 37.7. Kịch bản 2 — Tenant B lẫn vào tenant A

Một JOIN chỉ dùng booking_ref mà bỏ tenant_ref. Report vendor có thể chứa chi tiết tenant B dù request thuộc tenant A. Corrective:
- Composite tenant keys, trusted tenant binding.
- Row-level authorization với effective roles.
- Synthetic fixtures ở cả hai tenants.
- Negative tests actual DB/API/export.
- Review other derived copies theo lineage.
- Ghi incident scope khi có evidence thật, không khẳng định leak chỉ từ giả thuyết.

### 37.8. Kịch bản 3 — BI có mục đích hợp lệ nhưng nhận sai mức chi tiết

Vendor muốn phân tích delay patterns; raw customer email/phone không liên quan. Có thể chuyển sang compute-at-source, approved aggregate với center/month/count và inference controls, sau đó **thu hồi quyền direct SELECT raw**. Một dashboard số liệu đúng không chứng minh raw copies cũ đã biến mất.

### 37.9. Kịch bản 4 — Kafka nhận full CustomerDTO để “tiện xử lý”

Notification consumer chỉ cần bookingRef/status và approved current contact lookup. Producer lại publish full DTO với notes/payment details, DLQ kéo dài lifetime. Corrective:
- Purpose-specific event schema.
- Broker ACL và topic consumer review.
- Safe retry/DLQ envelope, hạn raw headers.
- Version-aware lookup tại delivery time.
- Test stale record/consent revoked.
- Inventory CDC before-images/mirrors và old segments.

### 37.10. Kịch bản 5 — Nhóm hỗ trợ đưa raw notes vào RAG prompt

AI muốn phân loại complaints nhưng tool gửi toàn support history. Corrective:
- Categorize at source khi khả thi.
- Filter tenant/case ACL trước retrieval.
- Summarize/minimize data trước model call.
- Restrict provider/region/training/retention settings.
- Test outbound prompt payload với synthetic marker.
- Rà source→chunks→index→provider logs/backup lineage.

### 37.11. Kịch bản 6 — Tưởng đã xóa vì object GET trả 404

CSV current key bị xóa, nhưng old versions và provider backups vẫn tồn. Recipient đã download offline copy. Evidence:
- Current key absent tại thời điểm T theo authorized method.
- Old versions có trạng thái PENDING/VERIFIED theo version APIs.
- BI cache/vendor backup ACK/UNKNOWN theo contract.
- Client downloads không thể kết luận erased nếu không có evidence.
- Không hủy held backup bất hợp pháp chỉ vì score cleanup thấp.

### 37.12. Kịch bản 7 — Hệ thống thống kê bị suy luận ngược

Một center ít booking, dashboard cho phép lọc ngày/giờ/nhân viên và so hai nhóm chỉ khác một người. Dù không có email, output có thể lộ trạng thái của một người đã biết tham dự. Corrective:
- Review inference threat model.
- Hạn query shapes/level of detail.
- Suppress small groups/complementary groups khi phù hợp.
- Xem DP/budget if repeated statistical access needs.
- Test differencing với synthetic population.
- Ghi tradeoff utility/privacy và reviewer.

### 37.13. Thực hiện review bằng RACI

| Quyết định | Accountable theo ví dụ | Responsible/Consulted |
|---|---|---|
| Vendor có cần raw fields không? | Booking Data Owner | BI, Privacy, Security |
| Aggregate methodology/accuracy | Analytics Owner | Data Steward, QA |
| Recipient/region/purpose approval | Governance authority | Privacy/Legal/Vendor Owner |
| API/SQL/queue implementation | Application/Platform Owner | Security, DBA |
| DLP/egress and role gates | Security Owner | Platform/Network |
| Historical copy retention/disposition | Records/Vendor authority theo charter | Custodians, Legal |
| Independent test/evidence review | QA/Audit authority | Data Owner/Platform |

RACI mẫu không trao quyền pháp lý mặc định; actual organizational delegation phải được kiểm.

### 37.14. Tiêu chí acceptance trên test environment

~~~text
Synthetic source rows: seed 2 tenants with contacts/notes
Approved request: monthly booking counts for tenant A
Output schema: center_code/month_bucket/completed_count/late_count
Backend response: no email/phone/notes/payment fields
SQL direct raw access by recipient role: DENY
Cross-tenant API/read/export test: DENY
Authorized tenant A aggregate: ALLOW with reviewed method
Tiny-group inference test: PASS only for tested query shapes
Kafka event schema: minimal status + safe refs
RAG outbound prompt: no synthetic secret/contact marker
Logs/APM/CI artifacts: no raw sample markers
Object current version: verified under isolated test scope
Old object versions: review as separate copies
Vendor backup status: UNKNOWN if no adequate evidence
Overall: PARTIAL_WITH_OWNER_REVIEW when external copies unknown
~~~

### 37.15. Kết luận case study

Thành công không chỉ là “biểu đồ đúng” hay “CSV đã mã hóa”. Thiết kế tốt chuyển nhu cầu nghiệp vụ thành **schema output được duyệt**, dùng **compute-at-source/projection**, hạn quyền của recipients, kiểm multi-tenant và source data classes, không nhân raw vào logs/brokers/AI, đồng thời theo dõi xử lý những bản sao lịch sử. Đối với external/backup limitations, kết luận **đúng phạm vi** tốt hơn khẳng định không có dữ liệu còn tồn mà không đủ evidence.

## 38. Năm mươi sai lầm cần tránh khi chia sẻ raw data

1. **Gửi toàn bộ bảng khách hàng khi chỉ cần tổng theo tháng.**
2. **Coi việc truyền qua TLS làm dữ liệu chia sẻ thừa trở nên cần thiết.**
3. **Cho rằng người nhận là nhân viên nội bộ thì không cần scope.**
4. **Cho rằng có quyền SELECT nghĩa được phép export và tái sử dụng.**
5. **Không hỏi mục đích cụ thể và ai approve trước transfer.**
6. **Dùng “để phân tích/debug” làm purpose không giới hạn.**
7. **Để vendor tự quyết trường dữ liệu họ muốn nhận.**
8. **Không phân biệt recipient ban đầu với subprocessors/backup/caches.**
9. **Dùng SELECT * và chờ downstream tự xóa fields thừa.**
10. **Cấp BI account direct raw-table SELECT cho một dashboard aggregate.**
11. **Trả thẳng ORM Entity ra API response.**
12. **Để serializer tự gửi field mới sau schema change.**
13. **Ẩn PII bằng CSS/JavaScript nhưng backend vẫn trả raw JSON.**
14. **Không kiểm GraphQL field-level/nested authorization.**
15. **Cho phép bulk export bằng role VIEW đơn giản.**
16. **Dùng client-supplied tenant header như quyết định authorization.**
17. **JOIN nhiều tables chỉ theo record ID, không tenantRef.**
18. **Chỉ mask email mà quên stable IDs/timestamps/locations có thể linkable.**
19. **Gọi hashed email là anonymous mà không review dictionary attack.**
20. **Gửi token mapping table cùng tokenized dataset.**
21. **Dùng PDF black overlay rồi gọi là true redaction.**
22. **Bỏ qua OCR, attachments, hidden metadata và old file revisions.**
23. **Gọi aggregate nhóm một người là anonymous.**
24. **Cho phép nhiều aggregate overlapping queries mà không xét inference.**
25. **Thêm random noise rồi tuyên bố differential privacy không có budget.**
26. **Dùng synthetic generator có thể memorization mà không kiểm provenance.**
27. **Tạo BI raw staging khi có thể compute-at-source.**
28. **Để notebook outputs và scheduled reports lưu raw rows.**
29. **Gắn link share rộng trên cloud drive/object store.**
30. **Cho API webhook full CustomerDTO tới mọi subscriber.**
31. **Publish Kafka event chứa toàn profile vì “consumer sẽ tự lọc”.**
32. **Bỏ qua CDC before-images và DLQ/retry raw copies.**
33. **Coi offset commit/ACK là đã xóa mọi raw message.**
34. **Redrive contact event cũ mà không kiểm current purpose/consent.**
35. **Log request.toString(), SQL parameters hoặc full error payload.**
36. **Cho APM/trace baggage chứa email/token/customerRef tùy ý.**
37. **Gắn raw customer ID/email làm Prometheus labels.**
38. **Chép production DB dump vào CI/test environment để tái hiện lỗi nhanh.**
39. **Để screenshots/JUnit XML/test artifacts chứa raw sensitive values.**
40. **Tưởng delete current object đồng nghĩa old versions/replicas biến mất.**
41. **Coi crypto/encryption đủ thay field and purpose minimization.**
42. **Gửi raw notes vào LLM rồi mong model chỉ tóm tắt.**
43. **Kiểm final LLM answer mà không kiểm outbound prompt/context.**
44. **Đánh embedding hoặc pseudonymized data thành PUBLIC theo mặc định.**
45. **Coi vendor HTTP 200/202 là verified all-copy deletion.**
46. **Không có retention/deletion plan cho recipient/local downloads.**
47. **Bỏ qua legal hold và retention-only restrictions khi làm cleanup hoặc reuse.**
48. **Coi DLP “0 vi phạm” là an toàn dù sensor không quét mọi đường.**
49. **Test DENY với fixture không tồn tại rồi kết luận access được bảo vệ.**
50. **Tuyên bố “đã hết raw data” khi backup/vendor/client copies còn UNKNOWN.**

### 38.1. Anti-pattern gốc là thiếu necessity

Các kỹ thuật encryption, authentication, DLP, redaction, logging và vendor terms cần thiết nhưng không sửa được câu hỏi sai ban đầu: **vì sao recipient cần nhận raw rows/fields đó?** Nếu không có câu trả lời từ approved purpose, nên xem lại thiết kế output.

### 38.2. Đừng tối ưu KPI sai

Một team có thể báo “100% files encrypted” nhưng tiếp tục copy raw PII ra 50 destinations; một team có “0 DLP incidents” do tắt scanner. Đo **unnecessary sharing**, output schema conformance, critical gaps, copy/recipient health và QA sampling, không dùng số lượng exports làm chỉ số thành công.

### 38.3. Khắc phục không kết thúc tại source code

Sửa DTO và query ngăn future oversharing, nhưng historical CSV trong email, BI, S3 versions, logs và vendor backups vẫn có lifecycle. Khi không đủ quyền/evidence, ghi UNKNOWN/PARTIAL và phân công owner thay vì biến thiếu thông tin thành thành công.

## 39. Hai mươi lăm bài tập thực hành

**Bối cảnh:** Nền tảng Spring Boot booking đa tenant có PostgreSQL, Kafka, Redis, BI, object storage, SaaS notification, support RAG, logs/APM và backups. Dùng synthetic data và isolated infrastructure. Mọi mục đích/recipient/retention trong bài chỉ là giả lập để thực hành, không cho phép export production.

### Bài tập 1 — Nhận diện raw oversharing

Cho yêu cầu “tỷ lệ booking hủy theo tháng” và dataset 20 trường. Đánh dấu fields cần thiết/không cần, mục đích và data class; giải thích vì sao SELECT * là sai dù truyền TLS.

### Bài tập 2 — Data sharing contract

Viết contract gồm requester, purpose, recipient, allowlisted schema, tenant/date scope, output granularity, transformation, retention, hold, evidence và approvals. Chọn output aggregate.

### Bài tập 3 — Six dimensions of minimization

Áp sáu chiều purpose, field, record, granularity, recipient, duration vào một luồng gửi số liệu cho vendor. Nêu phương án compute-at-source.

### Bài tập 4 — Classification mapping

Tạo bảng label cho customerRef, email, phone, status, supportNote, paymentToken, aggregate count và object backup. Xác định field mới UNKNOWN có được export không.

### Bài tập 5 — SQL aggregate

Dùng synthetic PostgreSQL tables ở mục 11, viết aggregate theo center/month. Test approved tenant, time bucket, NULL arrival delay và suppression method.

### Bài tập 6 — Database privilege

Dùng isolated DB, tạo role BI chỉ đọc restricted view/aggregate, không có raw table SELECT. Test direct SELECT, inherited role và view owner semantics.

### Bài tập 7 — Tenant isolation

Seed A/B synthetic bookings với trùng bookingRef. Viết positive/negative tests cho API và SQL, chứng minh B tồn tại nhưng A không đọc được B.

### Bài tập 8 — Spring Boot DTO

Thay endpoint trả List<BookingEntity> bằng BookingSummary DTO. Viết schema test ngăn email/phone/notes; kiểm trường mới thêm vào Entity không tự xuất.

### Bài tập 9 — Purpose/recipient ABAC

Viết 10 golden decisions ALLOW/DENY cho analyst, support, vendor, QA, unknown recipient, expired purpose và wrong tenant. Không lấy body purposeRef làm proof authority.

### Bài tập 10 — JUnit fake clock

Mở rộng evaluator mục 31–32 với tests stale classification, unapproved recipient, non-approved policy, validFrom/expiresAt, wrong schema và RAW_RECORDS denied.

### Bài tập 11 — GraphQL/webhook schemas

Giả lập nested GraphQL fields và webhook CustomerUpdated. Viết per-field/recipient allowlist, kiểm query depth, export và authentication.

### Bài tập 12 — Masking/redaction

Dùng synthetic PDF/JSON/image có fake marker. Phân biệt UI masking, static masking, true redaction, hidden text, metadata và object versions.

### Bài tập 13 — Tokenization và reidentification

Dùng fake token mapping; mô tả khả năng liên kết và control tách mapping/keys. Vì sao hashed email không tự anonymous?

### Bài tập 14 — Aggregation inference

Cho hai groups overlap khác một subject, thử suy giá trị bằng differencing. Đề xuất query-shape/suppression/DP review, nêu giới hạn utility.

### Bài tập 15 — Differential privacy policy

Viết một **đề xuất nghiên cứu** về contribution bounds, privacy budget, repeated queries và noisy counts. Không chọn epsilon production ngẫu nhiên; nêu cần approval/methodology.

### Bài tập 16 — BI/no raw staging

Thiết kế đường từ source aggregate tới BI dashboard mà không cần raw Parquet/notebook rows. Inventory các caches/report exports vẫn còn.

### Bài tập 17 — Kafka minimum event

Chuyển event full CustomerDTO thành schema status/ref/version tối thiểu. Test Kafka headers, DLQ, CDC before-image và stale contact redrive.

### Bài tập 18 — Logs/APM leak detector

Tạo synthetic fake email/token/notes trong test request, chặn raw marker xuất trong log, APM span, error response và JUnit XML. Không dùng credentials thật.

### Bài tập 19 — Vendor sharing request

Một vendor xin 14 fields để tính tỷ lệ booking đến trễ. Viết response negotiation: fields nào có thể bỏ, recipients, region, retention, subprocessors và per-sink evidence.

### Bài tập 20 — AI/RAG minimized prompt

Mô phỏng support note với sensitive fake marker và tenant ACL. So sánh gửi full note vs count/categories; test outbound prompt, tool permissions, provider mock.

### Bài tập 21 — Object versions/backup

Tạo isolated versioned object storage, export fake CSV, delete current key rồi kiểm old versions. Mô tả backup held/retention và unknown client downloads.

### Bài tập 22 — DLP/evidence monitoring

Thiết kế low-cardinality metrics, expected connectors và alerts cho raw API export, unauthorized egress, schema drift, sensor outage và high-risk unknown.

### Bài tập 23 — Incident exercise

Chọn một case: raw CSV gửi vendor, customer PII trong CI screenshot, RAG prompt raw notes. Viết containment, RACI, confirmed vs potential recipients, copy inventory, remediation, evidence limitations.

### Bài tập 24 — Regression plan

Chọn ít nhất 30 trong T01–T100, bắt buộc bao gồm field allowlist, SQL bypass, tenant A/B, GraphQL, webhook, Kafka/DLQ, PDF redaction, small-group inference, logs/APM, vendor copies và positive controls.

### Bài tập 25 — Review memo

Viết memo cho Data Owner/Privacy/Security nêu approved purpose, output fields, data class, recipient, copies, effective permissions, selected tests, inference risk, historical raw copies/UNKNOWN và GO/NO-GO. Không tuyên bố “data anonymized” hoặc “all erased” khi thiếu evidence.

### 39.1. Rubric đánh giá

| Tiêu chí | Điều kiện |
|---|---|
| Necessity | Mục đích và dữ liệu cần rõ, không “phòng khi” |
| Data contract | Scope/fields/recipient/purpose/version approved |
| Data quality | Aggregate chính xác, missing values, timezone, utility |
| Access | RBAC/ABAC, tenant, direct DB and export scopes |
| Transformation | Chọn kỹ thuật đúng; không nhầm pseudonym vs anonymous |
| Technical | DTO/projection/query/event/log output minh bạch |
| Copies | Staging, notebook, backups, vendor, AI lineage |
| Tests | Synthetic positive/negative, output schema, inference |
| Governance | Owner, RACI/SoD, retention/hold/recipients |
| Evidence | Verified-for-scope vs ACK/UNKNOWN |
| Honesty | Không suy full compliance từ 100 tests |
| Improvement | Ngăn future sharing và xử lý historical copies |

### 39.2. An toàn trong thực hành

Không dùng production raw customer database/secret để làm fixture; không gửi file/chunk/canary tới external endpoint chưa approved, không bypass RLS hoặc xóa backup có legal hold. Thiếu quyền hoặc không biết status thì đánh **REVIEW/BLOCKED/UNKNOWN** và báo owner, không tự mở rộng permission để hoàn thành bài tập.

## 40. Lộ trình loại bỏ anti-pattern “chia sẻ raw data không cần”

Một tổ chức không cần chờ mọi legacy source/recipient được thay mới để bắt đầu. Ưu tiên **luồng high-risk, đã có actual egress, nhiều recipients và các bản sao khó thu hồi**, rồi mở rộng theo inventory và purpose.

### 40.1. Giai đoạn 1 — Tìm và ngăn những đường nguy hiểm nhất

- Data Owner xác định các business purposes có raw export thường xuyên.
- Inventory raw APIs/SQL direct access, BI connectors, webhooks, Kafka/CDC/DLQ, logs/APM, SaaS và AI tools.
- Phân loại fields/record series và recipient/copy trust boundaries.
- Phát hiện high-risk data: secrets, contact, financial, unstructured sensitive notes, tenant-crossing.
- Kiểm owner/approval, retention/hold, third-party contracts và recent egress.
- Hạn ngay các public links/wildcard recipients/export permissions có rủi ro theo authority.
- Tắt/raw scrub debug logging khi đã review ảnh hưởng đến audit/security requirements.
- Thiết lập incident/escalation và evidence metadata-only.
- Tạo synthetic fixtures, known-positive leak markers và negative tests.

**Deliverables:** Inventory những luồng raw có thể bỏ, prioritized risk register, owners, immediate guardrails, baseline test evidence và unknown gaps.

### 40.2. Giai đoạn 2 — Thay raw bằng data product tối thiểu

- Đổi yêu cầu “gửi bảng” thành output contract theo business purpose.
- Xây aggregate/derived feature tại nguồn, xác định group/query inference controls.
- Dùng explicit DTO và allowlisted SQL projections, không serialize Entity.
- Hạn direct database grants; enforce RBAC/ABAC/tenant/purpose/recipient scopes.
- Đổi full CustomerDTO Kafka events thành minimal event schemas.
- Dùng on-demand approved lookup thay giữ raw contact trong retry payload khi phù hợp.
- Áp schema registry/contract tests cho REST, GraphQL, webhook, queue, BI, AI tool input.
- Thiết kế static masking/true redaction/tokenization ở nơi có necessity thực, kèm quality controls.
- Hạn staging object copies, temp downloads, CI/log/APM raw output.
- Review vendor data-sharing agreement, regions, subprocessors và evidence.

**Deliverables:** Approved data-sharing contracts, mapped enforcement controls, integration tests và migration plan tránh tạo bản raw mới.

### 40.3. Giai đoạn 3 — Dọn historical copies có thẩm quyền

- Reconcile source→recipient→copy lineage theo inventory.
- Phân biệt official record/preservation copy với temporary raw export.
- Với từng sink: xác nhận current policy, hold/retention, scope và owner.
- Gửi correction/restriction/delete/return requests theo approved workflow.
- Kiểm object versions, backups, CI artifacts, caches, DLQs, notebooks và RAG indexes.
- Không purge legal-hold records/DR backups chỉ để KPI “0 copies”.
- Dùng authorized per-sink verification; không suy absence từ 403/404 sai role.
- Ghi ACK_ONLY/VERIFIED_FOR_SCOPE/PARTIAL/UNKNOWN và evidence limitations.
- Thu hồi direct raw grants, session/tokens/presigned URLs theo provider semantics.
- Bảo vệ audit evidence và có independent review cho high-impact cases.

**Deliverables:** Copy disposition register, historical recipients/unknowns, remediation owners/deadlines, corrected access rules, closeout report theo scope.

### 40.4. Giai đoạn 4 — Prevent recurrence

- CI yêu cầu API/event/output schema review mỗi khi source thêm field.
- Data catalog gắn label/purpose/recipient policy và lineage.
- Runtime egress monitoring/DLP với expected sensor registry và healthy scans.
- QA tests cho field/tenant/recipient/aggregation inference, logs/APM, AI prompts.
- Recertify vendor recipients, IAM, notebooks, backup copies và retention.
- Review schema drift/automation behavior, false-positive/negative DLP findings.
- Periodically sample real approved outputs qua restricted authority mà không nhân raw data.
- Cải thiện developer ergonomics: safe DTO templates, approved aggregate endpoints, synthetic data factories.
- Theo dõi high-risk bypass paths và remediation backlog theo owner.
- Đào tạo theo tình huống cụ thể thay slide “không chia sẻ PII” chung chung.

**Deliverables:** Continuous assurance metrics, CI/release gates, approved exception process, policy review calendar và reduced raw sharing surface.

### 40.5. Những gate cần PASS trước khi cho luồng mới chạy

| Gate | PASS ví dụ | BLOCK/REVIEW ví dụ |
|---|---|---|
| Purpose | Approved specific metric | “Để phân tích mọi thứ” |
| Recipient | Named approved actor/vendor | Unknown external destination |
| Fields | Exact allowlisted schema | Raw CustomerDTO or SELECT * |
| Records | Trusted tenant/cohort | User-controlled tenant ID |
| Granularity | Approved aggregate and inference method | Small group individual exposure |
| Classification | Reviewed current categories | UNKNOWN auto-shared |
| Access | Direct raw bypass DENY | BI/agent still has broad SELECT |
| Transport/egress | Approved TLS/region/channel | Personal cloud or public link |
| Copies | Owned/retention-controlled | Unmanaged staging and backup |
| Logging | Metadata-only and negative leak tests | Full HTTP body/SQL values |
| AI | Minimal authorized prompt context | Full notes to external provider |
| Holds/lifecycle | Current restrictions respected | Retention-only reused for marketing |
| Evidence | Scoped tests, owner, limitations | “All clear” despite unknown recipients |

### 40.6. Exceptions không là đường tắt mặc định

Nếu mục đích hợp lệ thực sự đòi raw data, tạo **high-risk exception** có exact fields, subjects/cohort, recipient, basis, owner/approvers, secure transfer, access window, retention, deletion/evidence và sunset. Không để raw=true vĩnh viễn vì một lần audit/debug.

### 40.7. Định nghĩa DONE theo hai mặt

Một thay đổi chống anti-pattern chỉ DONE khi:
- **Future sharing controlled:** Query/API/event/tool outputs đúng approved data contract; direct bypass được kiểm.
- **Historical copies addressed:** Recipient/staging/log/backup/vendor/AI lineage có per-sink disposition/retention status, unknown có owner.
- **Quality preserved:** Business metric đúng, không gây inference unreviewed hoặc dữ liệu sai.
- **Evidence honest:** Tested scope, method, policy version, time và limitations được ghi; không overclaim “all raw data gone”.

## 41. Checklist nghiệm thu chống chia sẻ raw data không cần

Checklist hỗ trợ engineering và data protection governance review, **không thay chứng nhận compliance hoặc legal advice**. Mỗi kết quả cần trạng thái **PASS_FOR_SCOPE, FAIL, BLOCKED, REVIEW_REQUIRED, PARTIAL hoặc UNKNOWN**, kèm người phê duyệt, phiên bản policy và bằng chứng.

### 41.1. Purpose, recipient và scope

- [ ] Chức năng chia sẻ có mục đích nghiệp vụ được viết cụ thể.
- [ ] Data Owner xác nhận necessity và approved output.
- [ ] Privacy/Legal/Security/Vendor reviewers tham gia theo governance.
- [ ] Recipient chính xác, có contract và owner.
- [ ] Subprocessors, region và transfer restrictions được kiểm.
- [ ] Không có recipient mới chỉ do copy email/shared-link tùy tiện.
- [ ] Processing purpose hiện hành không bị suy từ raw request string.
- [ ] Record/tenant/cohort/time range đúng và đủ trusted.
- [ ] Output granularity được duyệt thay vì luôn per-record.
- [ ] Những trường không cần được explicit omitted.
- [ ] New UNKNOWN data fields không mặc định được share.
- [ ] Raw exception có reason, independent approval khi cần và expiry.
- [ ] Record legal-hold/retention-only/purpose restrictions được tôn trọng.

### 41.2. Classification và data minimization

- [ ] Catalog có data class cho source, fields, copies và flows.
- [ ] Contact, finance, secrets, health-like/inferred và free text được review.
- [ ] Không chỉ dựa vào table-level INTERNAL khi field nhạy cảm hơn.
- [ ] Label accepted/current; stale/unknown không tự verified.
- [ ] Không dùng full CustomerDTO cho mục đích chỉ cần aggregate.
- [ ] Chọn minimum fields/records/details/recipients/lifetime.
- [ ] Compute-at-source khi đáp ứng quality/purpose.
- [ ] Derived feature/aggregate có methodology và quality review.
- [ ] Small-group/differencing inference risks được đánh giá.
- [ ] Suppression thresholds/query restrictions theo reviewed policy.
- [ ] Nếu dùng DP, có sensitivity, contribution bounds và budget policy.
- [ ] Synthetic data có provenance và tests chống memorization/leakage.
- [ ] Tokenization/key mapping không bị gửi cùng output không cần.
- [ ] Pseudonymized/hashed/linkable data không tự tuyên bố anonymous.
- [ ] Masking/redaction được chọn theo recipient needs và đúng layer.

### 41.3. SQL, API và business authorization

- [ ] Không có SELECT * trong luồng outbound raw ngoài exception được duyệt.
- [ ] SQL projection và field filters được kiểm theo actual role.
- [ ] Business query đúng cohort, missing values, timezone, aggregation.
- [ ] Direct raw table SELECT bị DENY với recipient role không được phép.
- [ ] Views/functions/roles/inherited grants không tạo bypass.
- [ ] PostgreSQL RLS có policy thật và trusted context, không chỉ ENABLE.
- [ ] API trả explicit DTO/output schema thay Entity rộng.
- [ ] Nested objects và field-paths được contract-test.
- [ ] Field mới từ schema migration không tự xuất qua serializer.
- [ ] GraphQL per-field/purpose/tenant enforcement có test.
- [ ] Webhook recipient nhận schema tối thiểu đúng subscription.
- [ ] Bulk export/download permission tách với ordinary VIEW.
- [ ] Request tenant IDs được verify từ authenticated principal/context.
- [ ] Test tenant A/B có positive fixtures và negative unauthorized probes.
- [ ] JWT authn hợp lệ không bị coi đủ quyền share.
- [ ] API error responses/logs không echo sensitive request values.

### 41.4. Files, logs, BI, CI và brokers

- [ ] Object exports có private IAM, KMS và approved recipients.
- [ ] Old versions/delete markers/replicas/incomplete uploads được inventory.
- [ ] Không dùng personal laptop/shared drive/public link lưu raw export.
- [ ] Presigned URLs không bị in vào common logs/tickets.
- [ ] BI raw staging, notebook outputs và scheduled exports có lifecycle.
- [ ] BI permission không tự động bao gồm raw OLTP table.
- [ ] Logs/APM/traces không lưu full DTO, headers, SQL literals hoặc secrets.
- [ ] DLP alerts và audit evidence chỉ chứa safe metadata.
- [ ] Metrics labels là enums thấp cardinality, không customer IDs/email.
- [ ] Kafka events không mặc định full domain object.
- [ ] Message headers/retry/DLQ/CDC before images có field/content review.
- [ ] Kafka/RabbitMQ/SQS ACK không được ghi all-copy deleted.
- [ ] Consumers kiểm current purpose/consent/deletion khi replay.
- [ ] CI fixtures là synthetic, không chứa production dumps/valid credentials.
- [ ] Test failure/cancel/runner crash không bỏ unmanaged artifacts.
- [ ] Screenshots/JUnit XML/preview DBs có retention và access policy.

### 41.5. AI/RAG, vendors, backup và lifecycle

- [ ] Retriever dùng tenant/record ACL trước hoặc trong retrieval.
- [ ] Model outbound prompt/context chỉ có approved necessary fields/chunks.
- [ ] Final LLM answer sạch không được coi bằng chứng prompt không lộ.
- [ ] AI tool permissions ngăn prompt injection export raw records.
- [ ] Embeddings/chunks/vector indexes có classification/lineage/retention.
- [ ] AI provider training/log retention/region/recipient được review.
- [ ] External vendors có data categories, purpose, contract và owner.
- [ ] Vendor support access là scoped/time-bound, không permanent read-all.
- [ ] Vendor ACK khác VERIFIED_FOR_SCOPE được phản ánh trong reports.
- [ ] Backup/preservation copies không bị xóa trái approved obligation.
- [ ] Source correction/deletion propagation đến recipient copies có plan.
- [ ] Restore phải áp current lifecycle/consent/hold trước reopen.
- [ ] UNKNOWN provider/client/backups có owner/review deadline.
- [ ] Record giữ vì hold không được auto reuse for marketing/AI.
- [ ] Evidence artifacts có riêng ACL/retention, không trở thành raw dump.

### 41.6. Assurance, tests và governance

- [ ] Unit policy tests có ALLOW và DENY/REVIEW cases.
- [ ] JUnit fake Clock tests at validFrom/expiresAt boundaries.
- [ ] Synthetic output schema tests bao gồm nested fields.
- [ ] PostgreSQL actual-role direct SELECT bypass tests.
- [ ] Multi-tenant positive control xác minh B record tồn tại.
- [ ] Aggregation method/utility/differencing tests có method.
- [ ] PDF/OCR/metadata true redaction được kiểm với fake markers.
- [ ] Kafka producer/consumer/DLQ schemas được verify actual payload.
- [ ] BI notebooks, CI logs, APM/traces có negative content tests.
- [ ] AI outgoing prompts và tool actions được test với mock provider.
- [ ] DLP/egress policies có expected sensor health/known-positive tests.
- [ ] T01–T100 được chọn theo risk và trust boundary coverage.
- [ ] High-risk raw sharing dù chỉ một path vẫn có release veto/escalation.
- [ ] Data sharing contracts/version/schema diff được gắn CI review.
- [ ] Independent reviewer nhìn thấy approvals và safe evidence.
- [ ] Metrics report numerator/denominator, snapshot, scope, limitations.
- [ ] Không lấy DLP finding=0 làm all-safe khi sensor missing.
- [ ] Unknown copies không bị loại khỏi risk register để làm KPI đẹp.
- [ ] Incident runbooks có owner, authority, containment và follow-up.
- [ ] Không tạo thêm raw copies khi điều tra/sửa lỗi.

### 41.7. Đóng anti-pattern và giới hạn kết luận

- [ ] Future unnecessary raw export được loại/hạn bởi enforced design.
- [ ] Query/API/event/prompt actual outputs đúng approved projection.
- [ ] Direct bypass paths đã được kiểm theo quyền thực.
- [ ] Recipient/tenant/purpose/field scopes có evidence.
- [ ] Historical shared copies được liệt kê với per-sink status.
- [ ] Source/target/cache/BI/vendor/RAG/log/backup treatment được phân biệt.
- [ ] Grant/session/link revocation được xác minh riêng physical deletion.
- [ ] No-data/404/ACK không được coi proof global erasure.
- [ ] Retention/holds/records obligations không bị bypass vì cleanup KPI.
- [ ] Raw data quality issue không bị che bằng misleading anonymization claims.
- [ ] Remediation owners/deadlines được giao cho PARTIAL/UNKNOWN.
- [ ] Content QA, pháp lý review và operational verification là các bước độc lập.
- [ ] Không tuyên bố “mọi dữ liệu đều an toàn” chỉ vì selected tests PASS.

**Ghi nhớ:** **“Chia sẻ raw data không cần”** là anti-pattern khi hệ thống gửi hoặc cấp quyền truy xuất **nhiều records, fields, chi tiết, recipients hay thời gian lưu hơn mức một mục đích được duyệt cần**, dù dữ liệu được mã hóa hoặc người nhận là nội bộ. Cách sửa tốt nhất là **xác định purpose và approved output từ đầu**, tính toán ở nguồn khi phù hợp, dùng **explicit DTO/SQL projection, minimization theo field–record–tenant–granularity, RBAC/ABAC, recipient/egress controls, schema tests, true redaction và inference safeguards**, chứ không chỉ “gửi raw rồi hứa xóa”. Raw data đã truyền có thể còn trong **BI, Kafka/DLQ, logs/APM, CI, SaaS, AI/RAG, object versions và backups**; cần lineage, retention, correction/deletion propagation và evidence theo từng nơi. Khi không thể xác minh recipient hoặc bản sao lịch sử, hãy báo **PARTIAL/UNKNOWN có owner và kế hoạch review**, không suy từ HTTP 200, SQL DELETE, encrypted transfer hoặc DLP dashboard xanh rằng dữ liệu đã được chia sẻ đúng hoặc xóa sạch.

# Ngăn export hàng loạt — Kiểm soát tải xuống và trích xuất dữ liệu quy mô lớn bằng DLP

## 1. Ngăn export hàng loạt là gì và vì sao quan trọng?

**Ngăn export hàng loạt (bulk export prevention)** là tập hợp các chính sách và biện pháp nhằm **phát hiện, giới hạn, phê duyệt hoặc chặn việc trích xuất dữ liệu với phạm vi/khối lượng vượt nhu cầu và quyền được cấp**, đặc biệt khi dữ liệu được xuất thành tệp, trả qua API, sao chép qua công cụ BI hoặc gửi tới bên nhận khác.

Một người có thể có quyền **đọc một hồ sơ** để giải quyết một tác vụ nhưng không có quyền **tải toàn bộ hồ sơ khách hàng**. Một batch job được phép tạo báo cáo tháng vẫn có thể sai nếu xuất thêm địa chỉ, thông tin liên hệ, ghi chú hỗ trợ hoặc dữ liệu của tenant khác. Vì thế, bulk export DLP không chỉ xử lý “file lớn”, mà kiểm tra:

- **Ai** yêu cầu: người dùng, role, service account, thiết bị, assignment.
- **Dữ liệu gì**: bản ghi, trường, mức nhãn, nhóm chủ thể, bản sao và thông tin phái sinh.
- **Bao nhiêu**: số dòng, số chủ thể duy nhất, bytes, trường nhạy cảm, phạm vi lịch sử, số yêu cầu cộng dồn.
- **Để làm gì**: mục đích và nghiệp vụ đã được duyệt, thời gian và phạm vi sử dụng.
- **Đến đâu**: tài khoản SaaS, tenant, folder, bucket, provider, địa chỉ nhận, định dạng và quyền tiếp tục chia sẻ.
- **Như thế nào**: API, CSV/XLSX/PDF, data warehouse, truy vấn lặp, streaming, BI dashboard, cloud sync hay đối tác tự động.
- **Tới khi nào**: file xuất, cache, staging, liên kết tải, mailbox, vendor copy và backup tồn tại trong bao lâu.

Trong module `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION`, bài này kết nối **classification, data inventory, purpose limitation, least privilege, masking/redaction, retention và deletion** với một kiểm soát thực tế: **không để việc truy cập hợp lệ ở quy mô nhỏ bị mở rộng thành một lần hoặc một chuỗi trích xuất quá mức**.

### Ví dụ

Một support agent được phân công 12 ticket để xử lý hôm nay. API nội bộ cho agent này xem những ticket được giao. Nếu giao diện vô tình cung cấp nút `Export all customers` xuất 200.000 hồ sơ gồm email, điện thoại và nội dung chat, thao tác đó không được hợp thức hóa bởi quyền “support.read”.

Ngược lại, đội finance có thể cần xuất 500.000 giao dịch để đối soát theo một quy trình hợp lệ, nhưng file đó **có thể chỉ cần tham chiếu giao dịch, số tiền, loại tiền, thời điểm và trạng thái**, chứ không cần toàn bộ profile khách hàng.

**Mục tiêu không phải chặn mọi file lớn.** Mục tiêu là giới hạn **quy mô và chi tiết dữ liệu theo nhu cầu đã được phê duyệt**, đồng thời có cơ chế cho các trường hợp cần xuất nhiều dữ liệu thật sự.

### Kết quả học tập

Sau bài học, người học có thể:

1. Phân biệt bulk export hợp lệ, export quá mức, bulk data exfiltration và lỗi báo cáo/truy vấn.
2. Lập ma trận quyền **actor × action × tenant × row × field × purpose × recipient × volume**.
3. Xác định những tuyến export qua UI/API, GraphQL, BI, SQL, data lake, đối tác và service account.
4. Thiết kế export quota/budget theo số bản ghi, chủ thể duy nhất, độ nhạy cảm và cửa sổ thời gian, với giới hạn đo đếm rõ ràng.
5. Giải thích tại sao `LIMIT 1000`, pagination hoặc rate limit đơn lẻ **không đủ** để ngăn gom dữ liệu bằng nhiều lượt.
6. Ưu tiên aggregation, projection, redaction hoặc xử lý tại chỗ thay vì tạo bản export thô.
7. Thiết kế workflow phê duyệt có scope, thời hạn, audit và quyền tải tệp.
8. Xử lý export bất đồng bộ/streaming an toàn, reauthorize khi quyền thay đổi.
9. Đo rủi ro trích xuất, giảm false positive và phân biệt block trước gửi với phát hiện sau sự kiện.
10. Xây policy YAML, giả mã, test matrix và tình huống thực hành gắn với retention, bản sao và sự cố dữ liệu.

## 2. Bulk export và các hiện tượng dễ nhầm lẫn

| Hiện tượng | Ví dụ | Cách đánh giá |
|---|---|---|
| **Bulk export hợp lệ** | Đối soát 300.000 giao dịch qua workflow đã duyệt | Có thể cho phép với trường tối thiểu, người nhận và thời hạn |
| **Overexport** | Báo cáo giao hàng có thêm bảng contact khách | Sai ở **trường/mục đích**, dù file nhỏ |
| **Unauthorized bulk export** | Nhân viên tải toàn bộ danh sách khách dù chỉ được xem một nhóm | Sai ở **phạm vi/quyền** |
| **Bulk exfiltration** | Dữ liệu lớn được đưa ra đích không được phép | Có nguy cơ hoặc đã có data disclosure tùy chứng cứ |
| **Repeated small exports** | Nhiều request nhỏ cộng lại thành dataset lớn | Cần đo **cumulative budget**, không chỉ từng request |
| **Legitimate high-volume processing** | Job tính aggregate tại warehouse, không xuất dữ liệu chủ thể | Có thể an toàn hơn nếu không tạo bản sao raw ngoài mục đích |
| **Data backup/replication** | Snapshot DR hoặc replica production | Mục đích khác; cần quyền, RPO/RTO và lifecycle riêng |
| **Streaming API** | Luồng event phục vụ hệ thống được ủy quyền | Có thể là transfer liên tục quy mô lớn; xét data contract |
| **Query fan-out** | JOIN một đơn với nhiều line item làm tăng số dòng | Có thể là lỗi query, không phải nhiều entity hợp lệ |
| **Export đã che một phần** | CSV còn ID bền vững và 4 số cuối điện thoại | Vẫn có thể là dữ liệu cá nhân và quá phạm vi |

### 2.1. Khối lượng lớn không tự đồng nghĩa vi phạm

Một file tổng hợp doanh số theo tháng có hàng nghìn dòng nhưng không chứa thông tin định danh có thể có rủi ro thấp hơn một file 20 dòng chứa credentials, hồ sơ đặc biệt nhạy cảm hoặc dữ liệu của tenant khác. **Volume là một trục rủi ro**, không phải tín hiệu duy nhất.

### 2.2. Khối lượng nhỏ cũng có thể trái phép

Không nên thiết kế “dưới 1.000 dòng thì cho qua” cho mọi dữ liệu. Một bản ghi có secret hoạt động, private key, thông tin nhận dạng nhạy cảm hoặc nội dung tài liệu không được phép vẫn phải được chặn bất kể số dòng.

### 2.3. Export khác read và download một tệp

**Read một bản ghi** phục vụ tác vụ có thể được cấp rộng hơn **export một bộ dữ liệu**. Export thường tạo bản copy mới có thể bị gửi tiếp, lưu trong ổ đĩa hoặc công cụ không kiểm soát. Vì vậy mô hình quyền nên tách `read_single`, `read_list`, `export_scoped`, `export_bulk_approved`, `export_sensitive_fields` và `share_with_external_recipient`.

## 3. Mô hình đe dọa của việc xuất dữ liệu quá mức

### 3.1. Từ truy cập hợp lệ tới lạm dụng quy mô

Các kiểu rủi ro có thể xảy ra khi một actor có quyền truy cập nhất định:

- **Tăng phạm vi:** từ ticket được giao sang tất cả ticket cùng tenant, rồi toàn hệ thống.
- **Tăng độ chi tiết:** từ trạng thái đơn sang địa chỉ, contact, payment reference hoặc raw chat.
- **Tăng thời gian:** từ dữ liệu tháng này sang toàn bộ lịch sử.
- **Tăng số lượng:** từ một báo cáo phục vụ tác vụ sang hàng loạt bản xuất.
- **Đổi người nhận:** từ approved finance workspace sang cloud cá nhân hoặc vendor chưa được duyệt.
- **Đổi phương thức:** từ xem trong UI sang file tải, database export, API hay notebook.
- **Đổi mục đích:** dùng dữ liệu support cho một hoạt động marketing hoặc profiling chưa phê duyệt.

### 3.2. Rủi ro sau khi bản export được tạo

Một file xuất có thể xuất hiện ở local download, staging, object store, browser cache, CDN, email, cloud drive, BI, job logs, antivirus scan, APM, backup và vendor. Càng nhiều bản sao, càng khó:

- Xác định **ai đã nhận**.
- Áp deletion/restriction đúng chủ thể.
- Tôn trọng retention và legal hold riêng.
- Thu hồi quyền khi actor rời dự án.
- Giảm truy cập sau khi dữ liệu được nâng nhãn.
- Chứng minh nội dung phái sinh không còn PII.

**Bulk export prevention cần giảm việc tạo bản copy tại nguồn, không chỉ phát hiện lúc file đã bị gửi.**

### 3.3. Phân biệt mối đe dọa và kết luận sự cố

Một cảnh báo “5.000 dòng được yêu cầu” không chứng minh dữ liệu đã rời hệ thống. Ngược lại, thông báo file đã upload tới cloud ngoài phạm vi là dấu hiệu mạnh hơn về egress. Các trạng thái như `attempted`, `denied`, `approved`, `generated`, `downloaded`, `uploaded`, `possible_exposure` và `confirmed_disclosure` phải tách biệt.

## 4. Kiểm kê các tuyến có thể tạo bulk export

Nhiều hệ thống chỉ giới hạn nút “Export CSV” nhưng còn đường khác tạo bộ dữ liệu tương đương.

| Tuyến | Ví dụ | Kiểm soát thiết yếu |
|---|---|---|
| **UI download** | Nút Export trên CRM | Permission, filters, số dòng, field scope |
| **REST list API** | Trả nhiều trang của cùng dataset | Cumulative budget, row scope, rate/query limits |
| **GraphQL** | Truy vấn list với nested fields | Field/resolver auth, depth/complexity, cost/budget |
| **gRPC/batch APIs** | Request list lớn hoặc stream | Authorized message schema, stream quota |
| **CSV/XLSX/PDF** | File do ứng dụng tạo | Redaction thực, metadata, hidden content, tải xuống |
| **BI/dashboard** | Drill-through và download underlying rows | Chỉ aggregate được phép, hạn underlying export |
| **SQL/notebook** | Analyst query warehouse | Least privilege, query/output limits, controlled workspace |
| **Data lake/object storage** | Download partition, snapshots | Bucket IAM, tenant/path scope, export approval |
| **CDC/event stream** | Consumer đọc lịch sử event | Workload identity, topic/field/purpose scope |
| **Scheduled report** | Email tự động mỗi ngày | Định kỳ/recipient/retention/volume controls |
| **External partner API** | Provider nhận shipments | Data contract, assignment, quota, reconciliation |
| **Cloud sync** | Đồng bộ folder/bucket | Destination control, DLP egress, copy register |
| **Support tooling** | Download attachments/ticket batches | Case/assignment scope, bulk permission |
| **AI/RAG tools** | Tool trả hàng trăm hồ sơ vào model context | Minimal output, tool authorization và provider scope |
| **Debug/logging** | Bật full response/request logs | Logging minimization, không tạo raw data export |
| **Backup/restore** | Restore snapshot để tra cứu | DR-purpose permission, restore gate, không dùng như kênh báo cáo |

### 4.1. Inventory theo khả năng, không chỉ theo tên endpoint

Khi kiểm kê, cần biết:

- Chức năng nào **có thể đọc nhiều records**?
- Trường nào được nạp vào bộ nhớ, có raw data dù cuối cùng không trả?
- Ai có thể gọi: user, admin, service, integration?
- Có thể tải xuống local/bên ngoài không?
- Có hỗ trợ cursor, scheduled export, direct-to-storage URL hay streaming?
- Điểm enforcement nào thực sự chặn **trước khi bytes rời ranh giới**?
- Những nơi nào chỉ phát hiện hoặc hậu kiểm sau khi file đã có ở đích?

Một source database chỉ có 100.000 dòng không có nghĩa export bị giới hạn đúng 100.000; JOIN fan-out, snapshot versions hoặc history có thể làm số hàng tăng và phát sinh bản sao.

## 5. Quy tắc cấp quyền theo scope, purpose và recipient

### 5.1. Ma trận quyết định

| Chiều | Câu hỏi | Ví dụ bằng chứng |
|---|---|---|
| **Actor** | Ai yêu cầu, danh tính còn hiệu lực? | Authenticated principal/workload ID |
| **Action** | Có quyền đọc, xuất hàng loạt hoặc gửi bên ngoài? | `export_bulk_approved` |
| **Tenant/row scope** | Tập bản ghi nào được phép? | Assignment, owner, tenant, approved cohort |
| **Fields** | Cột nào cần cho tác vụ? | Versioned data contract/DTO |
| **Classification** | Mức nhạy cảm, dữ liệu phái sinh/ẩn? | Trusted label + output assessment |
| **Purpose** | Mục đích nào được duyệt? | `monthly_reconciliation` |
| **Recipient** | Tài khoản/provider/đích nhận nào? | Approved recipient registry |
| **Volume** | Bao nhiêu record/subject/bytes trong cửa sổ nào? | Quota/budget policy |
| **Time scope** | Kỳ dữ liệu nào? | Approved date range |
| **Device/environment** | Tác vụ chạy ở vùng nào? | Managed workspace, source-side controls |
| **Retention** | File và bản sao sẽ tồn tại bao lâu? | Export lifecycle policy |
| **Exception** | Có cơ sở vượt giới hạn mặc định? | Approved case, scope, expiry |

Không dùng tham số do client tự khai như `role=admin`, `tenantId=all` hoặc `purpose=approved` để mở quyền. Client có thể đề nghị filter, nhưng server phải **giao filter đó với phạm vi đáng tin**.

### 5.2. RBAC, ABAC và relationship-based checks

- **RBAC:** role nào được khởi tạo loại export nào.
- **ABAC:** quyết định theo nhãn, mục đích, đích, thời gian, thiết bị và quy mô.
- **ReBAC/record relationship:** user có quan hệ hợp lệ với từng bản ghi hay nhóm dữ liệu nào.
- **Data contracts:** chính xác những trường và đơn vị dữ liệu nào có thể rời hệ thống.
- **Approval/case:** phạm vi ngoại lệ khi nhu cầu lớn hơn default.

Một role “Finance” có thể được tạo báo cáo đối soát, nhưng không tự truy vấn mọi giao dịch của mọi tenant. Một service account “Admin” kỹ thuật không tự có quyền xuất hồ sơ cá nhân cho nhiệm vụ không liên quan.

### 5.3. Quyền xem và quyền xuất phải tách biệt

Ví dụ permission taxonomy:

~~~text
orders.read_assigned
orders.read_scoped_list
orders.export_aggregate
orders.export_scoped_records
orders.export_sensitive_fields
orders.export_bulk_reviewed
orders.share_with_approved_recipient
datawarehouse.query_approved_view
archive.retrieve_case_evidence
~~~

Tên quyền là ví dụ, không phải chuẩn bắt buộc. Điểm quan trọng là **khả năng lấy số lượng lớn**, **độ nhạy cảm** và **bên nhận** không bị gộp vào một permission chung `read`.

### 5.4. Không có quyền toàn cục chỉ từ một vai trò

Đặc biệt trong hệ thống multi-tenant, một actor có thể được duyệt ở tenant A nhưng không phải tenant B; hoặc cùng tenant nhưng chỉ được xem nhóm hồ sơ được phân công. **Không được dùng điều kiện tenant duy nhất** nếu nghiệp vụ còn assignment/case ownership.

## 6. Định nghĩa “hàng loạt” theo mục đích, không dùng một ngưỡng toàn hệ thống

Một rule `block if rows > 10_000` dễ triển khai nhưng có thể sai:

- 1 dòng chứa secret hoạt động có thể rất nhạy cảm.
- 500.000 dòng aggregate hợp lệ có thể ít rủi ro hơn 100 dòng PII định danh.
- 1.000 dòng mỗi lượt lặp nhiều lần có thể tạo toàn bộ dataset.
- File nén nhỏ có thể chứa lượng dữ liệu lớn sau giải nén.
- Một record khách hàng có thể có nhiều attachment hoặc nested array.
- Trường đã mask không nhất thiết an toàn nếu vẫn liên kết chủ thể.

### 6.1. Các đơn vị đo

| Đơn vị | Ý nghĩa | Hạn chế |
|---|---|---|
| **Rows** | Số bản ghi được xuất | JOIN có thể nhân số dòng; một dòng có thể chứa nhiều chủ thể |
| **Unique subjects** | Số chủ thể được nhận diện trong output | Cần identity resolution phù hợp, tránh merge nhầm |
| **Unique business entities** | Số đơn/ticket/giao dịch duy nhất | Không đồng nhất với người |
| **Sensitive field count** | Số trường nhạy cảm trong response | Không mô tả hết độ dài free text/attachments |
| **Bytes** | Dung lượng tệp hoặc data transfer | Compression có thể che quy mô dữ liệu |
| **Uncompressed bytes** | Quy mô dữ liệu sau giải nén | Cần giới hạn parser và xử lý file lồng |
| **Time span** | Độ dài lịch sử truy vấn | Dữ liệu cũ có thể hết purpose |
| **Request count** | Tần suất/export jobs | Không đủ nếu một request lớn |
| **Distinct destinations** | Số người nhận/app/tenant mới | Có ý nghĩa về khả năng lan truyền |
| **Sensitivity weighted cost** | Ước lượng mức nhạy cảm nhân quy mô | Chỉ là mô hình risk nội bộ, phải hiệu chỉnh |

### 6.2. Budget nhiều chiều

Một policy có thể áp dụng:

~~~text
maximum_records_per_job
maximum_unique_subjects_per_job
maximum_sensitive_fields_per_contract
maximum_cumulative_subjects_per_actor_in_window
maximum_total_exported_bytes_in_window
maximum_concurrent_export_jobs
maximum_time_range_per_request
maximum_external_recipients
approval_required_for_sensitive_bulk_exports
~~~

Không nên dùng một budget làm **chỉ tiêu bắt buộc phải dùng hết**. Tác vụ chỉ cần 50 dòng thì xuất 50 dòng, không được lấy 5.000 vì “quota cho phép”.

### 6.3. Quota tham khảo, không phải chuẩn pháp lý

Một tổ chức có thể đặt giới hạn khác nhau theo tenant, actor, role, data asset, nhãn và purpose, nhưng không có con số phổ quát “an toàn” cho tất cả. Những ngưỡng trong YAML/bài tập dưới đây chỉ là **placeholder có tính minh họa**; phải được data owner, security và product thống nhất dựa trên business baselines, dữ liệu và risk.

### 6.4. Đo lường theo bản ghi nguồn hay bản xuất?

Trong một report aggregate, `rows_count=30` có thể đại diện cho hàng triệu giao dịch đã xử lý. Có thể cần ghi **source rows examined**, **records materialized**, **output rows**, **unique subjects included** và **recipient view** riêng. Không cố dùng một chỉ số để thay mọi rủi ro.

## 7. Cumulative export: nhiều lượt nhỏ có thể thành một bộ dữ liệu lớn

Một giới hạn `page_size <= 100` giúp giảm tải nhưng **không tự giới hạn tổng dữ liệu** nếu người gọi có thể thực hiện nhiều request hợp lệ theo thời gian. Đây là lý do cần đo trích xuất **cộng dồn theo subject/actor/dataset/purpose**.

### 7.1. Các mức budget cần phối hợp

1. **Per-request:** số dòng, field, bytes hoặc time range trong một request.
2. **Per-job:** tổng dữ liệu mà một export job được phép materialize.
3. **Per-session/token:** lượng dữ liệu đọc/tải trong phiên quyền.
4. **Per-actor/tenant/purpose/window:** tổng dữ liệu đã được giao trong khoảng thời gian.
5. **Per-recipient/destination:** tránh phân phối vượt data contract.
6. **Per-asset/data category:** giới hạn với tập dữ liệu nhạy cảm.
7. **Per-approval-case:** chỉ cho phép đúng cohort, field, kỳ và số lượng đã duyệt.

### 7.2. Cửa sổ tính

Một budget có thể dùng rolling window hoặc fixed accounting period. Cần định nghĩa:

- Thời điểm dùng để tính: request, generation, release hay download.
- Cách xử lý job retry/cancelled/partial.
- Cách tránh đếm trùng một artifact do retry.
- Có tính nhiều lần tải lại một file đã được tạo không?
- Khi role/tenant/purpose đổi, lịch sử quota có bị reset bất hợp lý không?
- File gộp từ nhiều nguồn được tính vào budget nào?

Không dùng reset định kỳ như một lý do cho phép tích lũy dữ liệu vượt mục đích. Quota là một lớp kiểm soát; policy row/field/recipient vẫn phải enforce cho **từng request**.

### 7.3. Quota không ngăn mọi hoạt động không được phép

Nếu actor đã có quyền truy xuất raw dataset qua SQL hoặc backup, giới hạn UI export không đủ. Cần coverage map từ mục 4, entitlement review và kiểm soát ở nguồn/các hệ thống thay thế. Không thiết kế bài học theo hướng hướng dẫn cách né tránh các lớp bảo vệ; thay vào đó, cần **đánh giá mọi đường lấy dữ liệu cùng một nguồn**.

## 8. Hạn chế tại nguồn: projection, aggregation, row-level authorization

Một hệ thống tốt nên **tránh tạo file raw ngay từ đầu**, thay vì luôn tạo full dump rồi trông chờ scanner DLP chặn ở cuối.

### 8.1. Data necessity matrix

Giả sử dữ liệu đơn hàng:

~~~text
orders(
    id, tenant_id, customer_id,
    customer_name, email, phone, delivery_address,
    order_total, currency, status, completed_at,
    payment_reference, negotiated_discount,
    internal_note, raw_debug_payload
)
~~~

Đội finance cần đối soát tổng theo tháng. Một matrix có thể là:

| Field | Cần cho đối soát tháng? | Xử lý |
|---|---|---|
| `tenant_id` | Cần để lọc scope | Dùng trong server query, output tùy contract |
| `completed_at` | Cần bucket theo tháng | Giảm độ chi tiết còn tháng |
| `order_total` | Cần tính tổng | Aggregate |
| `currency` | Cần phân nhóm đơn vị tiền | Giữ |
| `status` | Chỉ lấy giao dịch hoàn tất theo quy tắc | Filter |
| `customer_id` | Không cho báo cáo aggregate | Omit |
| `email`, `phone` | Không | Omit |
| `delivery_address` | Không | Omit |
| `payment_reference` | Không cho báo cáo tổng | Omit |
| `negotiated_discount` | Không cho tác vụ này | Omit |
| `internal_note`, `raw_debug_payload` | Không | Omit |

### 8.2. SQL ví dụ: xuất aggregate thay vì raw records

~~~sql
SELECT
    date_trunc('month', completed_at) AS report_month,
    currency,
    COUNT(*) AS completed_orders,
    SUM(order_total) AS gross_order_total
FROM orders
WHERE tenant_id = :trusted_tenant_id
  AND status = 'COMPLETED'
  AND completed_at >= :approved_from
  AND completed_at < :approved_to
GROUP BY date_trunc('month', completed_at), currency
ORDER BY report_month, currency;
~~~

Đây là ví dụ **PostgreSQL**, minh họa giảm trường/dòng. Số liệu kế toán thực tế có thể cần phân biệt hoàn tiền, thuế, partial fulfillment, currency conversion, hủy và các điều kiện nghiệp vụ khác. Query phải được audit theo **grain đúng**, tránh JOIN fan-out làm tổng tăng sai.

### 8.3. Aggregate không tự ẩn danh

Một báo cáo chia theo ngày, vùng rất nhỏ hoặc danh mục hiếm có thể chứa nhóm chỉ một khách. Có thể cần generalization, cell suppression, giới hạn nhóm nhỏ hoặc review khả năng suy luận. Không tuyên bố `COUNT >= 5` là bảo đảm ẩn danh chung trong mọi tình huống.

### 8.4. Export cần raw chi tiết thì sao?

Có thể có một mục đích hợp lệ cần raw giao dịch, ví dụ điều tra một vụ việc hoặc đối soát chứng cứ. Khi đó:

- Chỉ lấy đúng cohort và kỳ đã duyệt.
- Chỉ giữ trường phục vụ điều tra/đối soát.
- Dùng field-level authorization và masking nếu cho phép.
- Chọn recipient và kho hạn quyền.
- Có approval theo mức nhạy cảm/volume.
- Ghi export manifest/retention và xóa bản tạm sau xử lý.

**Một nhu cầu hợp lệ cần nhiều bản ghi không có nghĩa được lấy tất cả fields hoặc toàn bộ tenants.**

## 9. Cách bảo vệ API, pagination, query và GraphQL trước bulk export

### 9.1. Rate limit và page limit là lớp bổ sung

Các cơ chế như `max_page_size`, giới hạn concurrent requests và rate limiting giúp giảm tải và một số mẫu lấy dữ liệu bất thường. Nhưng chúng không thay **authorization, row scope, field scope hoặc cumulative budget**.

Ví dụ các ràng buộc:

~~~text
read-list:
    max_page_size: scope_defined
    maximum_query_complexity: enforced
    enforce_per-row_authorization: true
    enforce_fields_allowlist: true
    cumulative_read_budget: required_for_sensitive_assets

bulk-export:
    separate_permission: required
    approved_purpose: required
    recipient_contract: required
    maximum_scope: approved_cohort
    approval_for_sensitive_volume: required
~~~

Đây là policy logic, không phải cú pháp một sản phẩm cụ thể.

### 9.2. Keyset pagination và cursor security

Keyset pagination có thể cải thiện tính ổn định/hiệu năng so với `OFFSET` lớn. Nhưng cursor **không phải vé mở quyền đọc các trang kế tiếp**. Mỗi request phải kiểm tra principal/tenant/purpose/assignment hiện hành và quota. Cursor không nên chứa raw email, token, SQL hoặc thông tin nhạy cảm dạng Base64 dễ đọc.

Một token có thể được ký hoặc mã hóa phù hợp, gắn với scope và expiry nếu thiết kế yêu cầu; **Base64 không phải encryption**. Không cho phép cursor cũ giữ quyền truy cập sau khi đã thu hồi assignment nếu policy yêu cầu đánh giá lại.

### 9.3. GraphQL

GraphQL cho phép caller chọn nested fields và có thể tạo nhiều dữ liệu trong một query. Cần:

- Field resolver authorization, đặc biệt với quan hệ khách hàng → orders → payments.
- Giới hạn depth, complexity, fan-out và list size theo use case.
- Tenant/row filtering tại resolver hoặc nguồn.
- Cumulative budget cho những query đọc dữ liệu nhạy cảm.
- Không expose field không có mục đích hợp lệ.
- Kiểm soát introspection/schema changes theo threat model.
- Test aliases/fragments và nhiều nested collections để chắc không vượt policy.

Query complexity limit **không thay data scope**; một query đơn giản trên view trái quyền vẫn sai.

### 9.4. gRPC và streaming

Một service có thể gửi dữ liệu qua stream trong thời gian dài. Cần giới hạn số record và thời lượng/bytes theo policy, kiểm tra quyền khi stream còn mở, xử lý cancellation, và không để các chunk nhạy cảm được gửi trước khi kiểm tra. Nếu stream vượt budget hoặc quyền bị thu hồi, kết thúc có kiểm soát và ghi trạng thái **đã gửi bao nhiêu**, không báo “chưa gửi gì” khi đã phát một phần.

### 9.5. Avoid endpoint-only enforcement

Nếu hạn `GET /customers/export` nhưng còn `GET /customers?all=true` hoặc đường BI/SQL đọc raw dataset, phải dùng governance và shared policy ở nguồn/contract để quản lý. Tên endpoint không phải ranh giới an toàn.

## 10. Chỉ số độ nhạy cảm và giới hạn theo chủ thể

Một phép đếm rows không thể biểu thị hết nguy cơ khi file chứa contact, tài liệu và free text khác nhau.

### 10.1. Risk dimensions

| Dimension | Ý nghĩa | Ví dụ |
|---|---|---|
| **Classification** | Mức nhãn hiện hành | Restricted cần review chặt |
| **Direct identifiers** | Email, phone, tên kết hợp mã chủ thể | Có thể liên kết từng người |
| **Linkability** | Mã tham chiếu bền, timestamp, địa điểm | Không có tên vẫn suy ra người |
| **Subject count** | Số chủ thể duy nhất | 10.000 customers vs 10 aggregate rows |
| **Record count** | Số giao dịch/ticket/hồ sơ | Một chủ thể nhiều records |
| **Sensitivity of fields** | Payment, tài khoản, thông tin đặc thù | Có thể cao dù ít bản ghi |
| **Unstructured content** | Chat, attachments, file OCR | Khó phát hiện toàn bộ PII |
| **Recipient trust** | Internal approved vs external unknown | Ảnh hưởng nghĩa vụ và khả năng thu hồi |
| **Historical reach** | Truy xuất nhiều năm dữ liệu | Vượt cửa sổ purpose |
| **Access mode** | View only vs downloadable bulk file | File dễ sao chép/phân phối |

### 10.2. Tránh “điểm rủi ro giả chính xác”

Một scoring model như:

~~~text
risk_score =
    sensitivity_weight
    * normalized_subject_count
    * destination_risk_factor
~~~

có thể hữu ích để phân luồng review, nhưng **đây là heuristic nội bộ**, không phải xác suất lộ lọt hay kết luận pháp lý. Cần hiệu chỉnh theo case thật, đo false positives và không dùng score thấp để bỏ qua rule cấm cụ thể (ví dụ secrets không được xuất).

### 10.3. Số chủ thể là chỉ số khó

Hai customer IDs khác nhau có thể thuộc một người, hoặc hai người cùng số liên hệ; không nên tự gộp số chủ thể bằng email/phone khi chưa có bằng chứng. Nếu không có identity resolution đáng tin, cần ghi **phương pháp đếm và độ bất định**, không tuyên bố số người duy nhất chính xác tuyệt đối.

## 11. Workflow phê duyệt bulk export có trách nhiệm

### 11.1. Khi nào cần approval?

Một export có thể cần xem xét tăng cường khi:

- Vượt default limit theo asset/actor/purpose.
- Chứa trường Restricted/Confidential hoặc nhiều chủ thể.
- Có recipient mới, external hoặc destination ít kiểm soát.
- Kéo dài thời gian dữ liệu ngoài cửa sổ bình thường.
- Gồm raw attachments, chat, scanned documents hay dữ liệu khó redaction.
- Dùng file/format dễ giữ bản copy ngoài hệ thống.
- Cần export lịch sử dưới legal hold hoặc để phục vụ điều tra.
- Người yêu cầu có nhiệm vụ xung đột với mục đích ban đầu.

### 11.2. Approval request tối thiểu

~~~yaml
export_request:
  case_ref: BULK-2026-014
  requester_ref: employee-opaque-42
  tenant_scope: TENANT-TEST-A
  asset_ref: commerce.orders
  purpose_id: monthly_financial_reconciliation
  recipient_ref: finance-approved-workspace
  requested_period:
    from: 2026-10-01
    to_exclusive: 2026-11-01
  requested_output:
    type: aggregated_report
    fields: [report_month, currency, completed_orders, total]
    estimated_output_rows: 12
    estimated_source_records: 250000
  classification_review: required
  row_scope_review: required
  owner: commerce-data-owner
  approver_role: authorized_export_reviewer
  exception:
    required: false
    expiry: not_applicable
  lifecycle:
    retention_ref: policies/monthly-finance-export
    destination_copy_registry: required
~~~

Các giá trị là giả lập. Không cần chép tên/email khách vào ticket phê duyệt nếu **scope, purpose, category và reference** đã đủ.

### 11.3. Phê duyệt phải có scope và thời hạn

Một approval nên ràng buộc:

- Actor hoặc workload identity được phép thực hiện.
- Asset, tenant/cohort, kỳ và loại dữ liệu.
- Fields/output schema và classification.
- Purpose, recipient/destination và khu vực nếu có.
- Giới hạn volume, số lần và expiry.
- Người duyệt, lý do, policy version và audit.
- Điều kiện reapproval khi dữ liệu hoặc recipient thay đổi.

Không cấp `bulk_export_all_forever` chỉ vì một lần được duyệt. Một approval expired hoặc bị thu hồi không được tái sử dụng cho job mới hoặc link tải cũ nếu policy quy định phải revalidate.

### 11.4. Tách nhiệm vụ

Với export nhạy cảm, có thể cần data owner xác nhận **necessity**, security/privacy xác nhận **recipient và disclosure**, và người vận hành kiểm tra **kỹ thuật/retention**. Không phải lúc nào cũng cần ba người; mô hình phải cân bằng rủi ro và vận hành, nhưng người tự yêu cầu không nên tự mở rộng quyền mà thiếu review độc lập khi rủi ro cao.

### 11.5. Chấp thuận không thay minimization

Sau phê duyệt vẫn phải dùng output contract đúng. Reviewer chấp thuận 50.000 shipment refs không có nghĩa có quyền xuất toàn bộ hồ sơ khách của 50.000 đơn đó.

## 12. Kiến trúc kiểm soát bulk export từ nguồn đến bản tải

~~~mermaid
flowchart TD
  A["Export request / scheduled job"] --> B["Authenticate actor and workload"]
  B --> C["Authorize action + purpose<br/>tenant / recipient / device"]
  C --> D{"Allowed?"}
  D -->|"No"| X["Deny + minimal audit"]
  D -->|"Yes"| E["Resolve source dataset<br/>row/field + time scope"]
  E --> F["Estimate and reserve volume budget<br/>subjects / rows / bytes"]
  F --> G{"Within policy or approved exception?"}
  G -->|"No"| R["Request approval / narrower scope"]
  G -->|"Yes"| H["Query minimal fields<br/>aggregate or mask"]
  H --> I["Generate artifact in private staging"]
  I --> J["Scan/validate format, schema<br/>classification, count, integrity"]
  J --> K{"Valid + rights unchanged?"}
  K -->|"No"| Q["Quarantine/cancel + cleanup"]
  K -->|"Yes"| L["Commit usage budget<br/>publish controlled download"]
  L --> M["Recipient-aware transfer + audit"]
  M --> N["Retention / deletion / copy reconciliation"]
  F -. "Budget event" .-> O["Quota ledger"]
  L -. "Commit outcome" .-> O
  Q -. "Release reservation if eligible" .-> O
~~~

### 12.1. Ranh giới của mô hình

- **Source-side authorization:** quyền đúng trên record, trước khi dữ liệu được materialize.
- **Volume budget:** đo theo use case và người nhận, không dùng một global row threshold.
- **Minimal export:** chỉ tạo output cần, giảm bản copy raw.
- **Private staging:** file chưa duyệt không được share.
- **Output validation:** bảo đảm schema/độ nhạy cảm và kích thước đúng hợp đồng.
- **Release gate:** reauthorize và kiểm tra approval/budget trước khi publish.
- **Distribution:** download/audience/expiry và destination policy.
- **Lifecycle:** biết bản sao ở đâu, có retention, deletion và restore controls.

**Quan trọng:** một API có thể đọc nhiều rows để tính aggregate nhưng file chỉ chứa ít dòng. Điều này không tự đồng nghĩa trái phép; cần quản trị cả **quyền xử lý nguồn** và **phạm vi xuất ra**.

### 12.2. Khi nào kiểm tra budget?

Có thể cần ít nhất ba mốc:

1. **Preflight estimate:** trước query/compute, xác định khả năng vượt scope.
2. **During processing:** dừng trước khi vượt giới hạn, không dựa hoàn toàn vào estimate.
3. **Before release:** dùng actual output scope/size và quyền hiện hành để quyết định phát hành.

Nếu một job đã được phê duyệt phạm vi cố định, kết quả thực tế lớn hơn dự tính có thể cần review/reapproval thay vì tự gửi toàn bộ. Khi phát sinh partial output, không để nó thành tệp accessible ngoài kiểm soát.

## 13. Budget ledger: tránh race condition và double counting

Giới hạn tích lũy không thể là một phép `SELECT COUNT(*)` thuần trước mỗi export mà không có concurrency guard: hai job đồng thời có thể cùng thấy quota còn trống và đều vượt giới hạn khi hoàn tất.

### 13.1. Cơ chế reservation và commit

~~~text
request:
    validate actor + scope + purpose + recipient
    reserve estimated quota atomically
    create job linked to reservation

processing:
    calculate actual rows/subjects/bytes
    monitor hard limits

completion:
    validate final artifact and current authorization
    atomically commit actual usage
    adjust unused reservation
    publish only after gates pass

failure/cancel:
    mark status, cleanup artifacts
    release or account reservation according to semantics
~~~

Đây là workflow minh họa. Một hệ thống phân tán phải xét retry, worker crash, expired reservation, idempotency, concurrent jobs, download đếm lại và đối soát khi thao tác ở nhiều storage độc lập.

### 13.2. Khóa ledger theo phạm vi

~~~text
budget_key = (
    actor_or_workload_identity,
    tenant_or_approved_scope,
    data_asset,
    purpose,
    recipient,
    measurement_window
)
~~~

Không phải mọi chiều đều phải có trong **một** key; nhiều mức budget có thể áp đồng thời để tránh khi đổi recipient hoặc workload làm mất tính tổng hợp. Nếu một user có nhiều tài khoản hợp lệ, phải thiết kế theo identity governance, nhưng không tự hợp nhất người chỉ vì tên giống nhau.

### 13.3. Idempotency khi retry

~~~text
export_operation_id = stable_unique_id_per_approved_export_intent

reserveOnce(operation_id, budget_scope)
commitOnce(operation_id, actual_usage)
releaseOnce(operation_id, policy_condition)
~~~

Tạo operation ID ngẫu nhiên **mới mỗi lần worker retry** có thể làm ledger tính nhiều lượt không đúng; đồng thời không được dùng cùng ID để đưa dữ liệu khác ngoài scope đã duyệt. Operation ID phải gắn với policy/scope/artifact/version.

### 13.4. Counter limitations

Một số counter eventual-consistent có thể không bảo đảm hard ceiling khi nhiều request đồng thời. Đối với high-risk hard limits, cần atomic reservation hoặc cơ chế thực thi tương đương, thiết kế trạng thái fail-closed khi không thể xác minh quota. Với analytics/monitoring thấp rủi ro, một counter gần đúng có thể chấp nhận **chỉ khi không dùng làm quyền hạn cuối cùng**.


## 14. Bulk export bất đồng bộ: kiểm soát từ khi tạo job tới lúc tải

Các file lớn thường được tạo trong background bởi worker, vì vậy **quyền và dữ liệu có thể thay đổi giữa lúc yêu cầu và lúc phát hành**. Không thể mặc định người được phép lúc bấm Export vẫn được phép sau khi bản ghi chuyển owner, actor mất assignment hoặc nhãn tăng độ nhạy cảm.

### 14.1. State machine

~~~text
REQUESTED
  -> REQUEST_AUTHORIZED
  -> BUDGET_RESERVED
  -> APPROVAL_PENDING       (nếu cần)
  -> APPROVED
  -> SCOPED_QUERY_RUNNING
  -> ARTIFACT_GENERATING
  -> OUTPUT_VALIDATING
  -> READY_FOR_RELEASE
  -> PUBLISHED
  -> DOWNLOAD_AUTHORIZED
  -> EXPIRED
  -> DISPOSITION_VERIFIED

Nhánh:
  -> DENIED
  -> REVIEW_REQUIRED
  -> CANCELLED
  -> FAILED_RETRYABLE
  -> QUARANTINED
  -> PARTIAL_OUTPUT_RESTRICTED
~~~

`APPROVED` chỉ có nghĩa **phạm vi được phê duyệt**, chưa chứng minh file đã đúng; `GENERATING` không có nghĩa được phép tải; `EXPIRED` có thể chỉ là link hết hạn, chưa chắc object/cache đã được xóa.

### 14.2. Thời điểm reauthorization

Ví dụ:

~~~text
09:00 Agent A được giao 30 ticket và xin export.
09:05 Ticket chuyển cho Agent B, A bị thu hồi quyền.
09:10 Job tạo xong CSV.
09:12 Agent A thử tải.
~~~

Nếu chỉ kiểm tra lúc 09:00, file có thể rơi vào tay actor không còn đúng scope. Một workflow nên kiểm tra lại **identity, assignment, tenant, purpose, recipient, approval, classification và quyền tải** ở những mốc cần thiết: trước truy vấn, trước release và tại download.

Có nghiệp vụ cần snapshot quyền tại thời điểm phê duyệt theo căn cứ riêng; đó là thiết kế có thẩm quyền, **không phải mặc định mọi export**. Dù snapshot được phép, dữ liệu hết hạn, yêu cầu hạn chế/xóa và nhãn thay đổi cần được xem xét theo policy.

### 14.3. Chống dữ liệu thay đổi giữa lúc tạo file

Một export chạy nhiều phút có thể có record mới, record bị xóa, source version đổi hoặc entitlement bị thu hồi. Biện pháp:

- Lưu `source_snapshot_ref`/watermark và `policy_version` khi cần.
- Sử dụng isolation phù hợp để tránh file bị trộn các trạng thái không nhất quán.
- Không để snapshot kỹ thuật vượt một deletion/restriction decision mới.
- Gắn mỗi output với cohort và source version có thể truy vết.
- Re-evaluate trước release nếu nguồn hoặc quyền thay đổi đáng kể.
- Quarantine file stale/unverified thay vì tự gửi.

### 14.4. Cancel, retry và partial file

Job bị cancel hoặc vượt hard limit phải dừng đọc tiếp, không publish partial raw file, và cleanup staging. Nếu retry sau timeout, cần idempotent operation ID và manifest để tránh tạo nhiều bản public. Nếu partial output đã được gửi qua stream, phải ghi **đã gửi một phần**, không báo “zero exposure” chỉ vì job cuối thất bại.

## 15. Streaming, pagination và download nhiều lần

### 15.1. Kiểm soát trước từng chunk

Với streaming API, dữ liệu có thể được gửi trước khi tính xong tổng số row/bytes. Do đó:

~~~text
authenticate + authorize scope/purpose
  -> reserve budget
  -> query minimal fields
  -> update actual counts per batch
  -> check hard limits BEFORE emitting chunk
  -> emit authorized chunk
  -> commit usage and audit
~~~

Nếu không biết chính xác tổng dữ liệu trước, cần **enforcement trong lúc xử lý**; ngắt stream không thể thu hồi những chunk đã đi.

### 15.2. Staging và verified artifact

Khi output rất nhạy cảm hoặc cần quét file toàn bộ, có thể tạo file trong **private staging** rồi kiểm tra schema, rows, fields, hidden content và quota trước khi cấp link. Staging phải có mã hóa, ACL, TTL, cleanup và ownership: không thể coi đó là bản sao không cần quản trị.

### 15.3. Download lại và range requests

Cần phân biệt:

- **Data exposure budget:** số bản ghi/chủ thể trong một artifact đã công bố.
- **Transfer budget:** số bytes/lần tải được truyền.
- **Recipient budget:** số bên nhận hợp lệ nhận cùng artifact.
- **Retry:** yêu cầu tải lại sau mạng lỗi hoặc range requests có thể truyền cùng bytes một lần nữa.

Không cộng trùng subject count chỉ vì người dùng retry một phần download, nhưng cũng không bỏ qua tăng rủi ro khi file được mở cho recipient thứ hai. Các metric phải ghi rõ semantics và tránh double counting.

### 15.4. Signed URL và CDN

Một signed URL có thể đóng vai trò bearer capability; ai có link có thể tải nếu không có thêm identity gate. Khi xuất dữ liệu cá nhân quy mô lớn, nên xét:

- Authenticated download proxy hoặc audience binding khi sản phẩm hỗ trợ.
- Thời hạn link ngắn phù hợp nhiệm vụ và khả năng revoke.
- Không public object ACL, không để token vào logs/analytics.
- Giới hạn tải lại/rate nếu cần, nhưng không thay row/field authorization.
- Cache headers, CDN invalidation và object version cleanup.
- Không nhúng email/phone hoặc secret vào tên file, object key và link.

**Link hết hạn không đồng nghĩa file đã được xóa** khỏi storage, cache hoặc thiết bị người nhận.

## 16. Warehouse, BI, SQL và notebooks

Một lượng lớn dữ liệu có thể được trích xuất qua BI/SQL mà không đi qua nút Export của ứng dụng.

| Loại quyền | Ví dụ | Kiểm soát |
|---|---|---|
| View aggregate | Biểu đồ doanh thu | Authorized aggregate, disclosure review |
| Drill-down | Xem giao dịch dưới một điểm biểu đồ | Row/field scope |
| Download underlying data | Tải toàn bộ rows bên dưới report | Permission riêng và budget |
| Query approved view | Analyst query view hạn trường | View permissions và output limits |
| Query raw tables | Kỹ sư vận hành pipeline | Giới hạn scope/role, audit, protected workspace |
| Export warehouse result | Ghi table ra object store | Recipient/destination và manifest |
| Notebook sharing | Gửi dataframe/CSV hoặc notebook output | Data contract, logging/copy controls |
| Scheduled extract | File gửi hằng ngày | Audience, cadence, retention, owner |

### 16.1. Aggregate source processing không phải bulk disclosure

Một query có thể đọc nhiều triệu giao dịch để trả 12 dòng theo tháng. Đây là một tác vụ **xử lý nguồn quy mô lớn nhưng output nhỏ**. Cần phân biệt query cost/availability với số chủ thể thật sự bị tiết lộ. Tuy nhiên phải kiểm soát quyền xử lý nguồn và tránh ghi intermediate raw dataset vào logs, notebook hoặc staging trái phạm vi.

### 16.2. Row-level và column-level controls

Warehouse có thể dùng row-level security theo tenant, column masking theo nhãn, authorized views, query/result-size limits, object storage allowlist và access audit. Không nên dựa hoàn toàn vào BI semantic layer nếu actor còn quyền đọc raw base tables qua kênh khác. Cần **rà toàn bộ entitlement**, không chỉ UI dashboard.

### 16.3. Độ chính xác của report

Không dùng `DISTINCT` hoặc row limit để che lỗi JOIN fan-out. Với một order có nhiều items, JOIN có thể nhân order total trong kết quả. Nên xác định đúng grain, pre-aggregate hoặc dùng `EXISTS` khi cần, kiểm tra số liệu sau khi áp filter. DLP không nên bảo vệ dữ liệu bằng cách làm sai kết quả nghiệp vụ.

## 17. Service accounts, exports định kỳ và tích hợp đối tác

Bulk exports không chỉ do con người. Batch job, CDC/event stream, SaaS connector và tool AI có thể chuyển dữ liệu liên tục.

### 17.1. Workload identity và destination scope

Mỗi service nên có:

- Workload identity riêng, không dùng chung super-admin.
- Quyền đúng nguồn, tenant/record, trường và mục đích.
- Data contract/version cho recipient.
- Hạn volume/cadence và thời gian lịch sử.
- Đích nhận/account/project được phê duyệt, không cho URL tùy ý.
- Observability metadata, retry/idempotency và exception review.
- Retention/copy register, deletion và restore controls.
- Review trigger khi schema, nhãn hoặc contract đổi.

### 17.2. Scheduled report có thể “trôi” khỏi purpose ban đầu

Một report từng cần thiết có thể tự động gửi lâu dài ngay cả khi nhóm nhận đã thay đổi, thêm người nhận, field nguồn mới hoặc contract chấm dứt. Hãy quản trị owner, sunset/review date, lịch thực thi, recipient list, scope, output schema và lifecycle.

### 17.3. Event streams và CDC

Một consumer có thể nhận toàn bộ lịch sử sự kiện, dù không tạo CSV. Cần kiểm tra topic/partition, event fields, replay permission, retention, consumer identity và purpose. Consumer nhận `shipment.status_changed` không tự được quyền nhận `customer.profile_updated` chỉ vì cả hai ở cùng broker.

### 17.4. AI/RAG tool results

AI tool có thể nhận một bộ hồ sơ thay vì một record phục vụ câu trả lời. Nếu tác vụ chỉ yêu cầu thống kê, tool output nên là aggregate, không phải danh sách raw PII. Cần kiểm tra tool authorization, retrieval scope, số records, provider/recipient, logs, prompt retention và embeddings downstream. **Một prompt tự khai “cần hết dữ liệu” không mở rộng quyền export.**

## 18. Minimization, redaction và nội dung ẩn trước khi phát hành

Một export hợp lệ về volume vẫn có thể sai vì trường nhạy cảm dư. Quy trình nên ưu tiên:

1. Không xuất nếu có thể trả lời bằng kết quả có kiểm soát.
2. Aggregate/generalize theo mục đích.
3. Chọn đúng row và column ở nguồn.
4. Mask/redact những trường thật sự cần truyền.
5. Tạo artifact mới từ dataset đã lọc.
6. Kiểm tra schema, metadata và cấu trúc thực của file.
7. Chỉ phát hành khi quyền/recipient/retention hợp lệ.

### 18.1. Các định dạng cần kiểm tra

| Định dạng | Bẫy thông thường |
|---|---|
| CSV | Extra columns, free text, công thức do ứng dụng bảng tính diễn giải |
| XLSX | Sheet ẩn, row/column ẩn, pivot cache, comments, external links |
| PDF | Text bên dưới lớp hình đen, OCR, annotations, embedded files |
| DOCX | Track changes, hidden text, comments, custom XML, embeds |
| JSON/XML | Nested fields, dynamic maps, metadata, arrays |
| Parquet | Physical columns, file statistics, versions/snapshots |
| ZIP | Child files chưa redacted, nested archives, metadata/paths |
| Ảnh/video/audio | OCR, EXIF, frames, transcript, thumbnails |

**Ẩn field ở giao diện không phải xóa dữ liệu khỏi tệp.** Nếu cần redaction PDF, phải áp redaction thật và verify bytes/structure của artifact cuối. Nếu file không parse/scan được ở mức rủi ro cao, có thể phải withhold/review thay vì phát hành.

### 18.2. Nhãn output và khả năng suy luận

Một file bỏ tên, email nhưng còn customer reference bền vững, timestamp chi tiết và vùng nhỏ có thể vẫn liên kết danh tính. Output classification phải xét **nội dung và bối cảnh nhận**, không tự hạ về Public vì “đã mask”.

### 18.3. Tài liệu chứng cứ có thể cần giữ nguyên

Nếu cần giữ bản gốc được ký số hoặc bằng chứng có tính toàn vẹn, nên tách original artifact trong kho có quyền khỏi derivative đã redacted cho bên nhận. Đừng sửa bản gốc rồi tự tuyên bố chữ ký vẫn hợp lệ; cũng đừng tạo một full raw staging copy lưu vô hạn chỉ vì có nghĩa vụ chứng cứ.

## 19. Destination controls và cấp quyền tải file

Một file đúng cột nhưng gửi tới người nhận không được phép vẫn là disclosure.

### 19.1. Sanctioned app không đủ

Một dịch vụ có thể có cả enterprise tenant và personal account; trong enterprise tenant lại có public folder, guest, external project hoặc quyền chia sẻ rộng. Cần xét **app + tenant/account + folder/project + recipient + sharing settings** khi có dữ liệu tin cậy.

### 19.2. Quyền xem trạng thái job khác quyền tải

Một user có thể xem `GET /exports/{jobId}` để biết job đang chạy, nhưng `GET /exports/{jobId}/download` cần authorization độc lập. Nếu file được tạo bởi nhân viên và duyệt bởi data owner, không mặc định mọi người xem job đều tải được.

### 19.3. Sau khi gửi cho đối tác

Recipient register và data contract cần chỉ rõ dữ liệu, purpose, retention, onward transfer và cơ chế xóa/hạn quyền. DLP nội bộ không tự kiểm soát mọi bản copy trên máy/bucket của đối tác. Không cam kết “đã xóa toàn bộ” khi những đích bên ngoài còn pending hoặc không xác minh được.

## 20. DLP policies phải phối hợp với hard limits và quyền

| Gate | Điều kiện | Hành động |
|---|---|---|
| Identity/action | Actor có quyền tạo loại export? | Deny nếu không |
| Row/tenant scope | Tập dữ liệu trong assignment/tenant? | Restrict/deny |
| Purpose | Có nhu cầu đã được duyệt? | Review/deny |
| Fields | Có trường ngoài contract hoặc secret? | Omit/deny |
| Volume | Có vượt budget/approval? | Limit/reapproval |
| Classification | Có dữ liệu nhạy cảm cao? | Kiểm soát bổ sung |
| Recipient | Destination được duyệt cho data category? | Block/review |
| Content scan | File có field/PII ngoài contract? | Quarantine/withhold |
| Release | Quyền còn hiệu lực, artifact đã verified? | Publish có kiểm soát |
| Lifecycle | Có cleanup/retention/copy register? | Track và verify |

Một rule “finance được export” **không được ghi đè** rule cấm gửi live secret hoặc cấm lấy dữ liệu tenant khác. Precedence cần rõ và hard denies phải được bảo toàn.

### 20.1. Scanner timeout hoặc không đọc được file

Không dùng fallback `scanner_error: allow` với file Restricted tới recipient ngoài. Quyết định có thể là `QUARANTINE` hoặc `REVIEW` theo rủi ro, với TTL và người duyệt. DLP scanner không có bằng chứng đọc đủ file thì **không được báo scan passed hoàn toàn**.

### 20.2. Performance limit khác export budget

CPU, query timeout và throughput giới hạn tài nguyên; cumulative subject/field budget giới hạn tiết lộ. Cần cả hai, nhưng không dùng performance controls thay quyền và minimization.

### 20.3. Rủi ro khi cấu hình exception quá rộng

Một ngoại lệ “unlimited export for finance” có thể tồn tại mãi và bao trùm tenant/purpose mới. Nên có case, cohort, fields, recipient, deadline, approver và review; không cho phép một user tự override các hard denies.


## 21. Giám sát trích xuất bất thường và phân biệt cảnh báo với sự cố

### 21.1. Những tín hiệu có thể theo dõi

| Tín hiệu | Có thể phản ánh | Giới hạn |
|---|---|---|
| Export jobs tăng mạnh | Thay đổi workflow hoặc rủi ro sử dụng quá mức | Có thể là kỳ báo cáo hợp lệ |
| Unique subjects được xuất trong cửa sổ | Mở rộng phạm vi dữ liệu cá nhân | Phương pháp đếm phải đáng tin |
| Sensitive fields trong output | Mức chi tiết dữ liệu được tiết lộ | Cần nhãn và schema đúng |
| Bytes downloaded | Khối lượng truyền thực tế | Nén/range/retry làm khó diễn giải |
| Requests/pages cộng dồn | Mẫu trích xuất lặp lại | Một số API có mục đích legitimate |
| Nhiều recipients/destinations | Bản sao phân tán | Có thể là workflow đã phê duyệt |
| Export ngoài giờ thường | Khác baseline | Không suy ra vi phạm khi có ca trực |
| Actor mới có bulk entitlement | Thay đổi quyền cần review | Không đồng nghĩa hành vi độc hại |
| Download sau thu hồi assignment | Có thể là stale authorization | Cần kiểm tra policy và bằng chứng |
| Schema mismatch | Field mới ngoài contract | Có thể là bug nghiêm trọng |
| Unscannable file volume | Khoảng trống scanner | Cần xử lý theo format/label |
| Staging/orphan artifacts | Bản copy nhạy cảm chưa cleanup | Không tự suy ra đã lộ ra ngoài |
| Export approval exceptions tăng | Rule quá chặt hoặc nghiệp vụ thay đổi | Review cả false positives |

### 21.2. Baseline có ngữ cảnh

Một job finance chạy ngày cuối tháng không nên bị đánh giá giống agent support xuất ticket hằng giờ. Nên chia baseline theo **asset, actor type, purpose, classification, tenant, recipient và thời điểm nghiệp vụ**. Tuy nhiên baseline không hợp thức hóa hard denies: xuất data ngoài tenant hoặc secret tới recipient không được phép vẫn sai dù “từng xảy ra trước đây”.

### 21.3. Behavioral detection là lớp bổ sung

Một detector có thể cảnh báo “khối lượng gấp nhiều lần bình thường”, nhưng quyết định quyền phải dựa trên entitlement và purpose đã xác minh. Không dùng ML/anomaly score thấp để tự cho phép những trường hợp policy cấm.

### 21.4. Độ nhạy và false positives

Một báo cáo thuộc kỳ kiểm toán có thể xử lý nhiều records thật. Nếu mọi job lớn đều bị chặn không có hướng phê duyệt, người dùng có thể tìm workflow không được quản trị. Cần:

- Cơ chế yêu cầu quota/approval có scope.
- Giải thích lý do chặn không làm lộ nội dung dữ liệu.
- Tuning dựa trên test và evidence, không tắt rule toàn cục.
- Theo dõi false positive theo role/asset và business impact.
- Phân biệt incident với hành vi bị chặn hoàn toàn.

## 22. Audit xuất hàng loạt không làm tăng bản sao nhạy cảm

### 22.1. Dữ liệu audit nên có

- `event_id`, `operation_id` và thời gian.
- Opaque actor/workload/tenant references.
- Asset/category, purpose, recipient/destination.
- Rule/version, approval/case reference.
- Output contract và classification.
- Volume: output rows, source rows processed nếu cần, unique subjects theo phương pháp đếm rõ, bytes.
- Budget reservation/commit, trạng thái job và enforcement.
- File manifest/reference, không phải file bytes trong SIEM.
- Published/downloaded/expired/disposed statuses **riêng biệt**.
- Retention và owner của sự kiện audit.

### 22.2. YAML audit minh họa

~~~yaml
bulk_export_event:
  event_id: BULK-AUDIT-2026-0042
  occurred_at: 2026-11-30T08:15:00Z
  operation_ref: bulk-export-opaque-42
  actor_ref: employee-opaque-21
  tenant_scope_ref: TENANT-TEST-A
  source_asset_ref: commerce.orders
  action: export_aggregate
  purpose_ref: monthly_reconciliation
  recipient_ref: approved-finance-workspace
  policy:
    rule_id: BULK-EXPORT-FINANCE-01
    rule_version: 2026-11-30-v1
    approval_ref: APPROVAL-TEST-42
    contract_ref: finance-monthly-v2
  data:
    output_classification: confidential
    output_fields_count: 4
    output_rows: 12
    source_records_processed: 250000
    unique_subjects_in_output: not_applicable_to_aggregate
  budget:
    reservation_ref: quota-opaque-42
    outcome: committed
  artifact:
    ref: artifact-opaque-42
    schema_validation: passed
    content_validation: passed_with_defined_coverage
    released: true
    downloaded: not_yet_confirmed
  evidence:
    raw_payload_logged: false
    raw_sensitive_values_in_alert: false
  lifecycle:
    retention_ref: policies/finance-export
    staging_cleanup: pending_verification
~~~

Đây là mẫu học tập, không phải schema audit bắt buộc. `passed_with_defined_coverage` thể hiện **giới hạn kiểm tra thực tế**; không có nghĩa chắc chắn 100% mọi loại PII đều được phát hiện.

### 22.3. Không ghi matched values vào cảnh báo thường

Thay vì ghi tên khách/email/phone trong SIEM, ưu tiên category, count, masked/opaque reference và protected evidence pointer. Nếu điều tra bắt buộc cần raw evidence, dùng kho hạn quyền với retention, access logs và reviewer phù hợp. Một DLP alert không được trở thành **một bản export raw mới**.

### 22.4. Bằng chứng phải phản ánh kết quả thật

| Status | Có thể kết luận | Chưa được khẳng định |
|---|---|---|
| `requested` | Có yêu cầu export | Dữ liệu đã được đọc/gửi |
| `denied_before_query` | Request bị từ chối trước truy vấn theo phạm vi kiểm soát | Không còn đường truy cập khác |
| `budget_reserved` | Quota được giữ | File đã phát hành |
| `generated_private` | Artifact nằm ở staging riêng | Người nhận đã nhận |
| `published` | File có thể được tải theo access policy | Đã tải thực tế |
| `downloaded` | Có event tải được ghi nhận | Bản sao downstream đã xóa |
| `partial_stream_sent` | Có dữ liệu đã được truyền một phần | Đã ngăn mọi disclosure |
| `expired` | Link hoặc job hết hiệu lực | Object/backup đã bị xóa |
| `disposed_verified` | Những đích trong scope đã được xác minh | Không còn bản ngoài inventory |

### 22.5. Quyền riêng tư của audit

Lịch sử export theo user, IP, thời điểm và asset có thể tiết lộ hành vi cá nhân hoặc doanh nghiệp. Gắn audit vào mục đích an ninh/vận hành phù hợp, quyền xem hạn chế, retention, và tránh thu thập cookie, full URL có token hoặc raw request body.

## 23. Phản ứng khi phát hiện export quá mức

Một bulk-export alert có thể là nỗ lực bị chặn, lỗi quyền, bug schema hoặc dữ liệu đã tới người nhận ngoài phạm vi. Không nên gọi mọi alert là incident đã xác nhận.

### 23.1. Quy trình phân luồng

~~~mermaid
flowchart TD
  A["Bulk export alert"] --> B["Validate source, policy,<br/>job state and evidence"]
  B --> C{"What actually happened?"}
  C -->|"Denied before query/release"| D["Review user workflow<br/>and policy tuning"]
  C -->|"Generated but private"| E["Quarantine/revoke artifact<br/>clean staging"]
  C -->|"Published or partially sent"| F["Potential exposure triage"]
  F --> G["Identify recipients, scope,<br/>format and sensitive fields"]
  G --> H["Contain where authorized:<br/>revoke link, restrict object"]
  H --> I["Security/privacy/records review<br/>as appropriate"]
  I --> J["Downstream copy reconciliation<br/>and remediation"]
  J --> K["Root cause, policy fix<br/>and regression test"]
  E --> K
  D --> K
~~~

### 23.2. Mười bước xử lý có trách nhiệm

1. **Xác minh signal:** source, chính sách, rule version, timestamps.
2. **Đánh giá scope:** asset, số rows/subjects, fields, tenant, recipient và kỳ.
3. **Kiểm tra enforcement outcome:** denied, partial stream, file private hay đã tải.
4. **Contain:** revoke link, hạn object/recipient hoặc dừng job nếu có quyền.
5. **Xem logs/evidence đã có:** tránh tạo full dump mới để điều tra.
6. **Phân loại tác động:** possible exposure, confirmed disclosure hoặc failed attempt.
7. **Thông báo/chuyển tuyến nội bộ:** security/privacy/legal/owner theo quy trình áp dụng, không tự suy nghĩa vụ pháp lý chung.
8. **Remediation:** sửa entitlement, field contract, budget/quota, cache và đích.
9. **Đối soát downstream:** staging, object versions, vendor/recipient, backup và trạng thái còn pending.
10. **Đóng case có căn cứ:** ghi evidence, unresolved items và regression tests.

### 23.3. Khi dữ liệu đã tải về máy

Vô hiệu hóa link không thu hồi bản copy đã được tải xuống. Cần quy trình phối hợp đúng thẩm quyền với người nhận, endpoint management trong phạm vi quản lý, review sự kiện chia sẻ và trạng thái xác minh. Không ghi `deleted_everywhere=true` chỉ vì một URL đã hết hạn.

### 23.4. Nếu có secret hoặc credentials

Đừng chỉ xóa file; khi credential thật có khả năng đã lộ, cần đánh giá thu hồi/rotate và phạm vi sử dụng theo sự cố. Trong audit/case, lưu reference, không chép lại secret đầy đủ.

### 23.5. Nếu là lỗi ứng dụng

Ví dụ mapper xuất field mới từ entity khiến báo cáo tự có `customer_phone`: cần **sửa output DTO/allowlist**, chặn file đang còn phát hành, kiểm tra tệp đã tải và thêm strict schema tests. Quota giảm số hàng không giải quyết nguyên nhân gốc field leakage.

## 24. Retention, bản sao và deletion trong vòng đời export

Một file bulk export có thể hiện diện ở nhiều nơi:

~~~text
Source DB / warehouse / data lake
  -> query result buffer
  -> temporary partitions / staging
  -> validated artifact / object versions
  -> download gateway / CDN cache
  -> browser or managed endpoint
  -> mailbox / enterprise drive
  -> approved vendor or partner
  -> backups and restore snapshots
  -> audit and incident evidence
~~~

### 24.1. Copy register theo purpose

| Copy | Mục đích | Yêu cầu quản trị |
|---|---|---|
| Query buffer | Tính result | Không giữ lâu hơn cần |
| Raw staging | Intermediate export | Tránh tạo khi có thể; private ACL và cleanup |
| Verified output | Cho recipient tải | Purpose, field scope, download authorization |
| Published file | Tải trong hạn | TTL, audience, tracking, revoke |
| Old object versions | Phục hồi/versioning | Retention và noncurrent object lifecycle |
| Local download | User sử dụng | Endpoint/user obligations và support controls |
| Vendor copy | Bên nhận xử lý | Contract, deletion/restriction workflow |
| Backup snapshot | Disaster recovery | Restore gate, RPO/RTO và lifecycle riêng |
| Audit/evidence | Truy vết | Metadata tối thiểu, hạn quyền và retention |

### 24.2. Xuất file ra ngoài không hoàn tất nghĩa vụ retention

Nếu bản nguồn phải xóa/hạn chế sau một mốc, bản xuất có thể vẫn còn dữ liệu tương đương hoặc liên kết được. Cần quản trị scope của những bản đã phân phối trong phạm vi trách nhiệm, không tự cho rằng bản file export độc lập khỏi chính sách nguồn.

### 24.3. Khi có yêu cầu xóa/hạn chế hợp lệ

1. Xác minh chủ thể và phạm vi yêu cầu.
2. Xác định source records và verified aliases.
3. Tìm các artifacts chứa dữ liệu thuộc scope trong export register.
4. Phân biệt bản aggregate thực sự không còn liên kết được với bản mang ID/metadata.
5. Rà nghĩa vụ giữ hoặc legal hold cụ thể.
6. Thực hiện xóa/hạn chế trên những nơi lưu thuộc trách nhiệm.
7. Đối soát recipient/vendor và bản sao bên ngoài khi có cơ sở.
8. Reapply deletion records/ACL sau restore từ backup.
9. Ghi từng trạng thái `verified`, `pending` hoặc `not_verifiable`; không công bố vượt chứng cứ.

Không tự xóa hồ sơ của **candidate duplicate chưa xác minh** chỉ vì tên hoặc liên hệ giống nhau. Một sai lầm entity resolution có thể làm mất dữ liệu người khác.

### 24.4. Legal hold không phải giữ toàn bộ mãi mãi

Nếu một số giao dịch phải giữ nguyên làm evidence, có thể tách **bản gốc có integrity** và **bản công bố redacted**. Hold có scope, owner, review/release condition. Không sử dụng hold trên một vụ việc làm căn cứ giữ mọi bản export khác vô thời hạn.

### 24.5. Kết thúc scheduled export

Một báo cáo định kỳ từng cần thiết có thể không còn mục đích hoặc người nhận. Hãy có owner, review trigger và sunset plan cho cron/batch/webhook; việc job vẫn chạy thành công không chứng minh export còn phù hợp.

## 25. Chính sách YAML minh họa ngăn export hàng loạt

Cấu hình sau là **DSL minh họa để học tập**, không phải YAML chạy trực tiếp trên một DLP vendor hay nền tảng cụ thể. Các ngưỡng và policy references phải được tổ chức xác định theo rủi ro thật.

~~~yaml
bulk_export_policy_set:
  id: commerce-bulk-export-dlp
  version: 2026-11-30-v1
  owner: security-data-governance
  default_on_unknown_classification: deny_or_review
  default_on_policy_failure: fail_closed_for_sensitive_export
  source_authorization_required: true
  row_and_field_scope_required: true
  audit_raw_payloads: false

  rules:
    - id: BULK-EXPORT-DENY-CROSS-TENANT
      priority: hard_deny
      scope:
        actions: [bulk_export, export_underlying_rows, export_api_stream]
      conditions:
        authorized_tenant_scope: required
        row_scope_enforced: required
      when_violated: deny
      override_allowed: false

    - id: BULK-EXPORT-SUPPORT-01
      scope:
        data_assets: [support.tickets]
        actor_permissions: [support.export_scoped]
        purposes: [assigned_case_processing]
      row_scope:
        tenant_isolation: required
        active_assignment: required
        case_scope: required
      fields:
        allowlist:
          - ticket_ref
          - issue_category
          - case_status
          - opened_at
        unknown_field_behavior: reject
        prohibited:
          - customer_phone
          - customer_email
          - raw_chat_text
          - payment_secret
      budget:
        per_job_record_limit_ref: policies/support-bulk-per-job
        rolling_subject_budget_ref: policies/support-subject-budget
        max_concurrent_jobs_ref: policies/support-concurrency
      destination:
        approved_workspace_required: true
        personal_cloud: prohibited
      decision:
        within_authorization_and_budget: allow_after_validation
        exceeding_scope: deny
        exceeding_volume: require_review_or_narrow
      lifecycle:
        export_retention_ref: policies/support-export-retention

    - id: BULK-EXPORT-FINANCE-02
      scope:
        data_assets: [commerce.orders]
        actor_permissions: [finance.export_aggregate]
        purposes: [monthly_reconciliation]
      row_scope:
        tenant_isolation: required
        approved_period: required
      output_contract:
        type: aggregate
        allowed_fields:
          - report_month
          - currency
          - completed_orders
          - total_amount
        small_group_disclosure_review: required
      budget:
        source_processing_quota_ref: policies/finance-query-capacity
        output_volume_quota_ref: policies/finance-aggregate-export
      recipient:
        approved_account_ref: finance-workspace
        external_transfer_requires_new_review: true
      decision: allow_when_all_gates_pass
      lifecycle:
        artifact_retention_ref: policies/finance-report-retention

    - id: BULK-EXPORT-RESTRICTED-03
      scope:
        data_classification_at_or_above: restricted
        actions: [raw_bulk_export, share_external]
      decision:
        default: deny
        exception_requires:
          - business_necessity
          - approved_case_ref
          - authorized_data_owner
          - authorized_recipient
          - exact_row_scope
          - approved_fields
          - limit_and_expiry
          - evidence_and_audit
      scanner:
        format_inspection: required
        unscannable: quarantine_or_review
      output_release:
        current_authorization_check: required
        schema_validation: required

  runtime:
    reservation_and_commit_semantics: required
    idempotent_export_operation_id: required
    quota_scope_reconciliation: required
    reauthorization_before_release: required
    restricted_staging: required
    unknown_fields_blocked: true
    signed_link_and_download_policy: required
    downstream_copy_register: required
    cleanup_orphan_files: required

  review_on:
    - new_source_field
    - changed_classification
    - changed_tenant_or_assignment
    - new_recipient_or_export_format
    - new_business_purpose
    - new_storage_provider_or_cache
    - changed_retention_or_deletion_rule
~~~

### 25.1. Giải thích những điểm không được hiểu sai

- `per_job_record_limit_ref` và `rolling_subject_budget_ref` phải tham chiếu policy được phê duyệt; không có số magic chung.
- `small_group_disclosure_review` nhắc rằng aggregate cũng có thể nhạy cảm.
- `allow_after_validation` không có nghĩa engine tự hoạt động; cần code enforce và test.
- `priority: hard_deny` là lựa chọn policy nội bộ minh họa; phải định nghĩa thứ tự khi nhiều rule cùng match.
- `source_processing_quota_ref` quản lý chi phí/tác vụ xử lý, không đồng nhất output disclosure quota.
- `override_allowed: false` là ví dụ với cross-tenant ngoài quyền; các workflow liên tổ chức hợp lệ nếu có phải được mô hình riêng, không dùng bypass.
- `audit_raw_payloads: false` không cấm evidence store hạn quyền khi thực sự cần điều tra theo quy trình riêng.

### 25.2. Khi policy thay đổi

Phải kiểm tra:

- Những job pending dùng rule version cũ có được tiếp tục không?
- Có recipient mới nhưng contract trường chưa thay?
- Source schema thêm field nhạy cảm mới mà mapper dùng wildcard?
- Role mới hoặc service account nhận quyền bulk?
- Cumulative budget cần áp từ lúc nào, và cách migration ledger?
- Cache/file đã xuất phải revoke/review ở trường hợp nào?
- Có cần reclassify những artifacts đã phát hành?

Đừng coi một bản policy đã lưu là đủ nếu runtime không enforce hoặc test bỏ sót đường API/BI/streaming.

## 26. Giả mã thực thi bulk export có quota và phê duyệt

### 26.1. Request và budget reservation

~~~text
function requestBulkExport(request, principal):
    authenticate(principal)

    purpose = resolveApprovedPurpose(request.purposeRef)
    recipient = resolveApprovedRecipient(request.recipientRef)

    policy = loadEffectivePolicy(
        action=request.exportAction,
        dataAsset=request.dataAsset,
        purpose=purpose,
        recipient=recipient
    )

    decision = authorizeBulkExport(
        actor=principal,
        action=request.exportAction,
        requestedFilters=request.filters,
        sourceAsset=request.dataAsset,
        allowedFields=policy.outputContract.fields,
        recipient=recipient,
        purpose=purpose
    )

    if decision.denied:
        return safeDeniedReceipt()

    estimatedUsage = estimateScopedExportUsage(
        decision.approvedRowScope,
        policy.outputContract
    )

    if requiresApproval(estimatedUsage, decision, policy):
        return createRestrictedApprovalCase(
            principal, decision, estimatedUsage
        )

    operationId = newStableIdForThisApprovedIntent()
    reservation = budgetLedger.reserveAtomically(
        operationId, decision.quotaScope,
        estimatedUsage, policy.version
    )

    if reservation.denied:
        return safeQuotaExceededReceipt()

    job = createExportJob(
        operationId=operationId,
        approvedScope=decision.approvedRowScope,
        approvedFields=policy.outputContract.fields,
        purpose=purpose,
        recipient=recipient,
        policyVersion=policy.version,
        budgetReservation=reservation.ref,
        initialState="BUDGET_RESERVED"
    )

    enqueue(job.id)
    return minimalJobReceipt(job.id)
~~~

Giả mã **không phải API của một sản phẩm có sẵn**. Dữ liệu nhận từ client chỉ là yêu cầu; scope, recipient và quyền phải được resolve từ danh tính/chính sách đáng tin.

### 26.2. Worker tạo artifact tối thiểu và kiểm tra cuối

~~~text
function executeBulkExport(jobId):
    job = loadJob(jobId)
    revalidateCurrentScopeAndApproval(job)

    source = openAuthorizedProjection(
        asset=job.sourceAsset,
        rowScope=job.approvedScope,
        fields=job.approvedFields,
        snapshotPolicy=job.snapshotPolicy
    )

    counters = newUsageCounters()
    artifact = createRestrictedStagingArtifact(job)

    for batch in source.readBatches():
        validateBatchRowsAndFields(batch, job)
        counters.observe(batch)

        if exceedsHardScopeOrBudget(counters, job):
            cancelAndQuarantineWithoutPublishing(job, artifact)
            reconcileBudgetReservation(job)
            return "BLOCKED_BEFORE_RELEASE"

        sanitized = transformToApprovedOutput(batch, job)
        artifact.append(sanitized)

    artifact.finalize()
    validateFinalFormatAndSchema(artifact, job)
    validateOutputClassificationAndRecipient(artifact, job)
    validateActualUsage(counters, artifact, job)
    revalidateCurrentAuthorityAndDeletionRestrictions(job)

    if anyRequiredGateFailed():
        quarantineAndScheduleCleanup(job, artifact)
        reconcileBudgetReservation(job)
        return "REVIEW_REQUIRED"

    commitBudgetUsageOnce(job.operationId, actualUsage(artifact))
    publishToApprovedRestrictedDestination(job, artifact)
    registerCopyLineageAndRetention(job, artifact)
    scheduleCleanupOfStaging(job)

    return "PUBLISHED_PENDING_DOWNLOAD"
~~~

### 26.3. Điều kiện race và failure cần thiết kế riêng

| Vấn đề | Cần xử lý |
|---|---|
| Hai export đồng thời cùng quota | Atomic reservation hoặc cơ chế hard-ceiling tương đương |
| Worker crash sau khi ghi file | Idempotency + manifest/reconciliation |
| Worker retry cùng operation | Không nhân bản file public và budget |
| Actor mất quyền trước publish | Reauthorize, không release |
| Source record bị xóa sau snapshot | Current deletion/restriction gate |
| Actual usage lớn hơn estimate | Hard cap, review hoặc reapproval |
| Scan không parse được format | Quarantine/withhold |
| File đổi sau khi validate | Stable artifact version/digest trước publish |
| Download link bị gửi tiếp | Authentication/audience/expiry khi cần |
| Cleanup thất bại | Retry và trạng thái rõ; không báo disposed verified |
| Quota ledger unavailable | Với high-risk export: deny/review theo fail-closed policy |

### 26.4. Không hứa exactly-once xuyên mọi hệ thống

DB, object storage, message broker và bên nhận ngoài có thể không cùng transaction. Hệ thống nên có outbox/reconciliation, idempotency và trạng thái trung thực. Không ghi `PUBLISHED` trước khi thật sự phát hành; không ghi `DISPOSED_VERIFIED` khi vẫn còn object version hoặc staging chưa xác minh.

## 27. Kiểm thử chống export quá mức

Một hệ thống chỉ kiểm thử nút `Export CSV` có thể vẫn sai ở quyền BI, streaming, retry hoặc download. Ma trận dưới đây kiểm tra **nguồn → authorization → budget → artifact → người nhận → lifecycle**.

| Test | Tình huống | Kỳ vọng |
|---|---|---|
| Read không đồng nghĩa export | Actor có `read_assigned` nhưng thiếu `export_bulk` | Không tạo bulk file |
| Cross-tenant | User tenant A yêu cầu data tenant B | Deny, không trả count/metadata ngoài scope |
| Same tenant, wrong assignment | Agent A xuất ticket của agent B | Không có record trái quyền |
| Purpose mismatch | Support export dùng cho mục đích khác | Deny/review |
| Recipient mới | Dữ liệu gửi SaaS chưa duyệt | Block/approval |
| Per-job limit | Vượt budget được duyệt | Chặn hoặc thu hẹp, không publish partial raw |
| Cumulative budget | Nhiều lượt nhỏ cộng vượt scope | Quota rolling window phát hiện |
| Concurrent jobs | Hai job cùng lúc khi quota gần hết | Atomic reservation giữ hard ceiling |
| Reservation/ledger unavailable | Không xác minh được quota của export nhạy cảm | Fail closed/review |
| Retry sau timeout | Worker chạy lại cùng operation ID | Không tạo public artifact hoặc charge quota trùng |
| Cancelled job | Job hủy khi đang tạo | Dừng, cleanup, không phát hành partial file |
| Actual > estimate | Output lớn hơn preflight | Hard cap/reapproval |
| Small but Restricted | Một record chứa secret | Chặn field theo policy dù file rất nhỏ |
| Aggregate large-source | Finance đọc nhiều source rows, tạo output 12 dòng | Allow nếu đúng purpose và disclosure review |
| Small-group aggregate | Nhóm báo cáo chỉ một người | Generalization/suppression/review |
| Output field drift | Source thêm `customer_identity_doc` | Field ngoài allowlist không xuất |
| CSV extra column | Mapper dùng wildcard | Test strict schema fail |
| XLSX hidden sheet | Sheet ẩn chứa marker giả | Artifact không được publish nếu còn raw marker |
| XLSX pivot cache | Cache chứa contact ngoài field contract | Sanitize/rebuild và inspect |
| PDF overlay | Text gốc còn dưới hình đen | Chặn phát hành; redaction thật |
| JSON nested array | `items[].customer.email` | Recursive allowlist |
| GraphQL nested paths | Nested list query trả nhiều resources | Resolver auth và query budget |
| BI underlying records | Viewer chỉ có quyền aggregate | Không tải raw rows |
| Warehouse export | Actor gửi query result tới bucket ngoài duyệt | Destination policy block |
| Long-running job | Assignment bị thu hồi giữa job | Release/download không hợp lệ |
| Classification changed | Nhãn tăng trong lúc job chờ | Re-evaluate và giữ lại review |
| Data deletion case | Record bị hạn chế/xóa sau snapshot | Không phát hành trái current policy |
| Streaming budget exceeded | Luồng dài hơn giới hạn | Dừng trước chunk vượt budget, ghi partial sent chính xác |
| Signed link forwarding | Người khác có URL nhưng không có quyền | Auth/audience policy ngăn |
| Download retry | Cùng artifact tải lại | Usage được đếm đúng semantics, không double count subjects vô căn cứ |
| CDN stale | Chính sách thu hồi nhưng cache còn | Invalidation và access checks |
| Unscannable file | Sanitizer không đọc được ZIP/PDF | Quarantine/review theo sensitivity |
| Old object versions | Có raw content trong noncurrent version | Lifecycle/version review |
| Scheduled report stale | Recipient không còn trong tổ chức | Không tiếp tục gửi |
| Vendor copy | Đối tác còn bản chưa xử lý | Không báo deletion verified |
| Backup restore | Khôi phục file đã bị hạn chế | Reapply ACL/deletion policy |
| Audit safety | File chứa `SYNTHETIC_SECRET_MARKER` | Không ghi raw marker vào SIEM/log |

### 27.1. Test strict field set và business totals

~~~text
result = exportAs(
    actor=approved_finance_user,
    purpose="monthly_reconciliation",
    tenant="TENANT-TEST-A",
    recipient="approved_finance_workspace"
)

assert result.state == PUBLISHED
assert fields(result.file) == {
    "report_month", "currency",
    "completed_orders", "total_amount"
}
assert allRowsWithinAuthorizedScope(result.file)
assert approvedBusinessTotalsMatch(result.file)
assert noSensitiveTestMarkersInArtifact(result.file)
assert artifactAccessIsRestricted(result.file)
assert retentionManifestExists(result.file)
~~~

Chỉ kiểm tra HTTP 200 hoặc “scan passed” là chưa đủ; cần **đúng tập trường, đúng scope, số liệu, quyền download và cleanup**.

### 27.2. Test concurrency quota

~~~text
remaining_capacity = 1 approved_export_unit

start two concurrent bulk requests for same budget scope

expected:
  no more than authorized capacity is committed
  denied job does not publish a raw file
  retry of same operation is idempotent
  budget ledger and job state are reconciled
~~~

Test phải đi qua concurrency thật của DB/ledger chứ không chỉ mock một counter đơn luồng. Nếu hệ thống dùng eventual-consistent counters, không được tuyên bố hard limit được bảo đảm khi nhiều job đồng thời.

### 27.3. Dữ liệu thử nghiệm tổng hợp

Tạo tenant A/B, users, assigned tickets, synthetic contacts và các markers `SYNTHETIC_SECRET_MARKER`, `demo@example.invalid`, `SYNTHETIC_CUSTOMER_001`. Không sao chép production database vào QA chỉ để kiểm thử. Với các nhận diện PII cần dữ liệu thực, phải có phạm vi/nguồn phê duyệt và kiểm soát riêng.

### 27.4. Boundary time tests

Kiểm tra rolling windows, UTC, mốc cuối tháng, role/approval expiry, snapshot cũ, job retry sau cutoff và subject deletion đến muộn. Không để worker trên máy có timezone khác tính quota theo ngày khác nhau.

## 28. Tình huống thực hành: DLP bulk export ở nền tảng thương mại đa tenant

Kiến trúc:

~~~text
Customer Web / Support UI / Finance BI / Partner API
  -> Orders API / Export service
  -> Customer DB, Orders DB, Support tickets
  -> Warehouse / Search / Object Storage
  -> Scheduled jobs / Partner integration
  -> CDN / Email / Logs / Backups
~~~

Nguồn dữ liệu:

~~~text
customers(
  customer_id, tenant_id, name, email, phone,
  delivery_address, classification
)

orders(
  order_id, tenant_id, customer_id,
  status, completed_at, currency, amount,
  payment_reference, negotiated_discount
)

support_tickets(
  ticket_id, tenant_id, customer_id,
  assigned_agent_id, issue_category,
  raw_chat, attachment_ref
)

export_jobs(
  job_id, requester_ref, purpose_ref, recipient_ref,
  policy_version, approval_ref, state, artifact_ref
)
~~~

Nhãn minh họa: contact/address thuộc Restricted; thông tin giao dịch gắn cá nhân thường có nhãn cần bảo vệ; support text/attachments phải review theo nội dung; aggregate không tự Public.

### 28.1. Tám tình huống

**A — Support read khác bulk export.** Agent A được giao 15 ticket nhưng chức năng export cũ chỉ kiểm tra role `support` và cho tải mọi ticket tenant.

**B — Finance có nhu cầu lớn hợp lệ.** Đội đối soát cần xử lý 250.000 giao dịch tháng trước; file hiện chứa email/phone, discount và raw support note dù chỉ cần doanh thu theo tháng/loại tiền.

**C — Nhiều lượt xuất nhỏ.** Client ứng dụng thực hiện nhiều lượt list/export, mỗi lượt dưới page limit nhưng tổng số records trong cửa sổ vượt nhu cầu đã duyệt.

**D — BI là đường truy cập khác.** User không có quyền export từ Orders UI nhưng BI cho tải underlying records và warehouse role vẫn đọc base table.

**E — Quyền đổi khi job chờ.** Approval được cấp, sau đó ticket chuyển owner và field tăng classification trước khi file được phát hành.

**F — Link download.** File Confidential trong private bucket được chia sẻ bằng bearer URL thời hạn dài và CDN cache, không có download authorization theo người nhận.

**G — File ẩn dữ liệu.** XLSX chỉ hiện các cột aggregate nhưng hidden worksheet/pivot cache giữ full customer list.

**H — Yêu cầu xóa sau export.** File đã gửi vendor; primary và artifact mới đã được xử lý, nhưng object versions, vendor copies và backup chưa được xác minh.

### 28.2. Nhiệm vụ người học

1. Với A–H, xác định actor, action, data categories, purpose, recipient, scope và risk.
2. Viết ma trận `read`/`export_scoped`/`export_bulk_reviewed`/`share_external`.
3. Với B, thiết kế aggregate hoặc projection đúng purpose, kèm SQL và output contract.
4. Với C, định nghĩa per-job và cumulative budgets theo actor/asset/purpose/recipient.
5. Với D, xác định những quyền BI/warehouse/object storage phải review.
6. Với E, thiết kế mốc reauthorization và cách xử lý file stale.
7. Với F, đưa ra download auth, expiry, audience và cache-control phù hợp.
8. Với G, phân biệt ẩn sheet với xóa nội dung khỏi bytes; xây validation artifact.
9. Với H, xây copy register và trạng thái deletion trung thực.
10. Viết một YAML rule cấm cross-tenant và rule cho finance aggregate.
11. Đề xuất mười bài test, gồm concurrency, retry, streaming và scanner timeout.
12. Xác định owner của data contract, quota, approval, incident và retention.
13. Đề xuất metrics đo coverage, false positives, cumulative exported subjects.
14. Viết incident response khi đã có partial transfer ngoài quyền.
15. Giải thích vì sao một file “masked” vẫn có thể cần hạn quyền và retention.

### 28.3. Hướng giải tham khảo

| Case | Lỗi/rủi ro | Hướng xử lý |
|---|---|---|
| **A** | Role quá rộng, row scope không theo assignment | Permission export riêng và query đúng ticket được giao |
| **B** | File chứa nhiều raw fields không cần | Aggregate, strict field allowlist, recipient-approved contract |
| **C** | Page size không hạn tổng | Cumulative budget + quota reservation/idempotency |
| **D** | Chỉ khóa UI, các đường BI/raw vẫn mở | Review entitlement và shared data contracts |
| **E** | Job dùng quyền/nhãn cũ | Revalidate trước release/download, reapproval nếu cần |
| **F** | Bearer link dễ chia sẻ và cache khó thu hồi | Controlled download, audience/TTL/auth gate, cache policy |
| **G** | Raw data ẩn trong cấu trúc tệp | Tạo workbook mới từ sanitized rows và inspect parts |
| **H** | Xử lý xóa chưa bao phủ bản sao | Register, follow-up và restore gate; không đóng “verified” sớm |

### 28.4. Data contract tham khảo

~~~yaml
contract_id: finance-monthly-v2
purpose: monthly_financial_reconciliation
permission: finance.export_aggregate
row_scope:
  tenant_isolation: required
  period: approved_month_only
source: commerce.orders
output:
  type: aggregate
  fields:
    - report_month
    - currency
    - completed_orders
    - total_amount
  raw_customer_columns: prohibited
  small_group_review: required
recipient:
  account_ref: finance-workspace
  external_share: separate_approval
budget:
  compute_ref: policies/finance-query-budget
  export_ref: policies/finance-output-budget
validation:
  strict_field_set: true
  business_totals: required
  classification_review: required
lifecycle:
  artifact_retention_ref: policies/finance-export
  copy_register: required
~~~

### 28.5. Tiêu chí hoàn thành bài tập

Một thiết kế đạt yêu cầu phải chứng minh **không xuất hàng/cột ngoài quyền dù file nhỏ**, có nhiều chiều budget được định nghĩa rõ, không coi pagination/rate limit là biện pháp duy nhất, hỗ trợ xuất lớn hợp lệ qua aggregate/approval, kiểm tra artifact và quyền trước phát hành, đồng thời có audit/copy register và xử lý downstream.

## 29. Sai lầm thường gặp

| Sai lầm | Hậu quả | Cách cải thiện |
|---|---|---|
| Một row limit cho mọi dataset | Chặn nhầm aggregate, lọt file ít dòng rất nhạy cảm | Policy theo label/subject/purpose/recipient |
| Chỉ dùng `LIMIT 1000` | Nhiều lượt vẫn có thể tích lũy | Cumulative budget |
| Chỉ dùng rate limiter | Bỏ qua field/row/recipient | Authorization + DLP + budget |
| `read` đồng nghĩa `export_all` | Mở rộng quyền | Tách permissions |
| Admin kỹ thuật xuất mọi hồ sơ | Vượt nhiệm vụ | Least privilege và review |
| Tin client khai tenant/purpose | Cross-tenant/purpose misuse | Trusted context |
| Query `SELECT *` | Schema mới lộ field | Projection/strict contract |
| Lọc sau khi tạo raw file | Staging thành bản copy nhạy cảm | Giảm dữ liệu tại nguồn |
| Chỉ tính bytes nén | Đánh giá sai lượng dữ liệu | Rows/subjects/uncompressed bytes khi cần |
| Coi source rows scanned là output rows | Chặn nhầm aggregation | Đo riêng compute và disclosure |
| Bỏ qua nhóm nhỏ | Aggregate có thể tái nhận diện | Disclosure review |
| Approval vô thời hạn | Scope drift | Case, expiry, recipient, policy version |
| Không reauthorize trước tải | Quyền thu hồi không hiệu lực | Download gate |
| Quota ledger không atomic | Concurrent jobs vượt hard limit | Reservation/commit |
| Retry không idempotent | Quota/file nhân đôi | Stable operation ID |
| Publish partial file chưa verified | Dữ liệu không an toàn đã ra ngoài | Stage-and-release/per-chunk checks |
| Quét lỗi thì cho qua | Unscannable được xem clean | Withhold/review theo sensitivity |
| Chỉ khóa UI Export | BI/SQL/API vẫn mở | Inventory tất cả tuyến |
| Ẩn sheet hoặc phủ PDF | Bytes vẫn còn dữ liệu | Format-aware redaction |
| Link hết hạn coi file đã xóa | Storage/cache vẫn còn | Disposition verification |
| Log full file để audit | SIEM thành kho PII | Metadata-only + evidence riêng |
| Không rà scheduled report | Job xuất tiếp khi hết purpose | Sunset/review |
| Mọi alert đều là incident xác nhận | Báo cáo vượt chứng cứ | Triage đúng outcome |
| Chỉ đo số GB giảm | Có thể vẫn sai quyền | Theo dõi subject/fields/recipients |
| Không có lối xin quota hợp lệ | Tạo shadow workflow | Approval UX rõ và có thời hạn |

## 30. Checklist ngăn export hàng loạt

- [ ] Kiểm kê UI/API/GraphQL/gRPC/BI/SQL/warehouse/stream/export files.
- [ ] Có owner và enforcement point cho mọi tuyến nhạy cảm.
- [ ] Tách `read`, `list`, `export_scoped`, `export_bulk` và `share_external`.
- [ ] Actor, tenant, assignment và purpose lấy từ nguồn xác minh.
- [ ] Row authorization xảy ra trước query/serialization.
- [ ] Có data necessity matrix theo mỗi use case.
- [ ] Dùng projection/aggregation thay `SELECT *` khi phù hợp.
- [ ] Output nhãn lại theo nội dung, linkability và small groups.
- [ ] Giới hạn per-request, per-job và cumulative budgets.
- [ ] Budget có actor/asset/purpose/recipient/window scope.
- [ ] Hard ceilings có atomic reservation/idempotency.
- [ ] Approval có case, fields, cohort, limit, recipient và expiry.
- [ ] Hard denies không bị một role bulk override.
- [ ] API pagination, GraphQL nested, streaming có controls riêng.
- [ ] BI underlying data, warehouse base tables và notebook export được rà quyền.
- [ ] Workload/service account và reports định kỳ có data contract.
- [ ] Job bất đồng bộ có trạng thái, snapshot policy và reauthorization.
- [ ] Partial file chưa được duyệt không publish ngoài scope.
- [ ] Streaming audit đúng bytes/rows đã truyền.
- [ ] Staging/artifacts private, encrypted, TTL và cleanup.
- [ ] CSV/XLSX/PDF/DOCX/Parquet/ZIP kiểm tra schema và nội dung ẩn.
- [ ] Signed URL có audience/TTL/auth gate khi cần; không public ACL.
- [ ] Có copy register cho staging, object versions, CDN, vendor và backup.
- [ ] Retention/deletion/restriction và restore gate hoạt động theo scope.
- [ ] Audit không lưu raw PII/secret trong log thông thường.
- [ ] Monitoring đo cả attempts, denied, published, downloads và cleanup.
- [ ] Incident workflow phân biệt prevented với partial/confirmed exposure.
- [ ] Test cross-tenant, field drift, many-small-exports và concurrency.
- [ ] Test approval expiry, reauthorization, stream, cache và download forwarding.
- [ ] Test hidden content, scanner failure và backup restore.
- [ ] Có lối workflow hợp lệ để xin export/quota khi cần.
- [ ] Review policy khi source, nhãn, recipient, purpose, export format hoặc retention đổi.

**Điểm cần ghi nhớ:** *Ngăn export hàng loạt* không phải chỉ đặt giới hạn file size hoặc page size. Đó là kiểm soát **ai được phép trích xuất bộ dữ liệu nào, ở mức chi tiết và quy mô nào, cho mục đích và bên nhận nào, trong khoảng thời gian nào**. Muốn bảo vệ hiệu quả phải kết hợp **quyền theo dòng/trường, quota cộng dồn, phê duyệt có scope, minimization tại nguồn, xác minh trước phát hành, kiểm soát download và lifecycle của bản sao**. Hệ thống chỉ đáng tin khi kết quả được **kiểm thử, ghi nhận trung thực và không tạo thêm kho dữ liệu nhạy cảm trong staging hoặc audit**.





# Giới hạn bulk export: Tối thiểu hóa quyền truy cập và ngăn trích xuất dữ liệu hàng loạt

> **Chương:** Minimization truy cập  
> **Phạm vi:** Thiết kế cơ chế phân quyền, giới hạn truy vấn, phê duyệt, giám sát và kiểm soát vòng đời khi người dùng hoặc dịch vụ muốn xuất hoặc thu thập lượng lớn dữ liệu; gắn với nhãn phân loại, mục đích sử dụng, masking, retention, xóa và bảo vệ log, backup, môi trường kiểm thử.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích **bulk export** và vì sao nó là một hình thức **mở rộng phạm vi truy cập** ngay cả khi từng bản ghi riêng lẻ có thể đọc được.
2. Phân biệt **quyền đọc một bản ghi**, **truy vấn phân trang**, **đọc hàng loạt**, **tạo file export**, **chia sẻ ra ngoài** và **sao chép tập dữ liệu**.
3. Thiết kế kiểm soát theo **purpose, actor, tenant, relationship, nhãn dữ liệu, trường, số bản ghi, số byte, kỳ báo cáo, người nhận và thời điểm**.
4. Kết hợp giới hạn **mỗi yêu cầu**, **theo cửa sổ thời gian**, **theo tổng khối lượng**, **theo công việc**, **theo định danh/đơn vị** để ngăn chia nhỏ export thành nhiều request nhỏ.
5. Xây dựng luồng **request → đánh giá chính sách → phê duyệt → thực thi có giới hạn → kiểm chứng → phân phối → thu hồi/xóa**.
6. Kiểm soát truy cập qua API, GraphQL, BI, background job, stream, database, object storage và file tải xuống, kể cả khi xảy ra retry, timeout và thay đổi quyền.
7. Thiết kế cơ chế phê duyệt xuất dữ liệu nhạy cảm, lý do ngoại lệ, audit metadata, phát hiện bất thường và các biện pháp giảm số bản sao.
8. Viết pseudo policy-as-code, SQL và giả mã thực thi; kiểm thử cả trường hợp vượt hạn mức, truy cập chéo tenant, tải lặp và restore backup.

## 1. Giới hạn bulk export là gì?

**Bulk export** là việc trích xuất hoặc làm cho một chủ thể có thể thu nhận **một tập dữ liệu lớn hoặc nhiều phần dữ liệu cộng dồn**, thường để lưu thành file, chuyển sang nơi khác hoặc xử lý ngoài quy trình truy cập thông thường.

Một thao tác có thể là bulk export dù **không có nút Export**:

- Tải CSV/XLSX chứa hàng nghìn dòng.
- Gọi API phân trang lặp nhiều lần để thu toàn bộ khách hàng.
- Tải nhiều file ảnh giấy tờ qua các URL riêng.
- Truy vấn GraphQL để lấy hàng loạt nested objects.
- Chạy báo cáo BI rồi tải dữ liệu chi tiết thay vì chỉ số tổng hợp.
- Tạo database dump, snapshot hoặc sao chép bảng sang một hệ thống khác.
- Scheduled job định kỳ gửi file qua email, object storage hoặc đối tác.
- Dùng quyền service account để gọi endpoint “list all” liên tục.

**Giới hạn bulk export** là tập các kiểm soát bảo đảm lượng dữ liệu mà actor được truy cập, tạo bản sao hoặc phân phối **phù hợp với nhiệm vụ được duyệt**, không tăng vô hạn chỉ vì actor có một quyền đọc tổng quát.

### 1.1. Vì sao đây là bài toán *minimization truy cập*?

Một người hỗ trợ có quyền xem **đơn hàng được giao** không có nghĩa họ cần xem **mọi đơn trong năm**. Một dịch vụ gửi thông báo có thể cần email của **những tài khoản đang thuộc chiến dịch đã duyệt**, không cần toàn bộ email trong hệ thống. Quyền truy cập phải gắn với **tập bản ghi, loại thao tác, độ chi tiết và tổng lượng dữ liệu**.

Do đó, có hai câu hỏi độc lập:

1. **Có được đọc bản ghi X?** — row/record authorization.
2. **Có được thu thập tập X, Y, Z với tổng quy mô này, trong nhiệm vụ và thời điểm này?** — bulk/aggregate authorization.

Nếu chỉ kiểm tra câu hỏi thứ nhất, một actor có thể gom tất cả các bản ghi mà mình đọc được một cách riêng lẻ thành một dataset khổng lồ, vượt nhu cầu nghiệp vụ.

### 1.2. Không có định nghĩa số dòng phổ quát

Bulk không nhất thiết là trên 1.000 hay 10.000 dòng. Với loại dữ liệu cực nhạy cảm, **20 hồ sơ chi tiết** có thể đã là xuất hàng loạt rủi ro cao. Với báo cáo thống kê không nhận diện, hàng triệu dòng số liệu tổng hợp có thể ít nhạy cảm hơn.

Ngưỡng cần dựa trên **loại dữ liệu, mức tác động, quyền chủ thể, mục đích, độ chi tiết, khả năng liên kết, nơi nhận và đặc tính hệ thống**, không dựa một số dòng cứng cho mọi API.

## 2. Phân biệt bulk access, bulk export và bulk processing

| Hành vi | Đặc điểm | Rủi ro cần kiểm soát |
| --- | --- | --- |
| **Single-record read** | Đọc một tài nguyên theo đúng nhiệm vụ | IDOR, lộ field ngoài quyền |
| **Paginated list** | Đọc nhiều bản ghi qua từng trang | Gom toàn bộ dữ liệu bằng lặp request |
| **Bulk read API** | Lấy nhiều đối tượng hoặc truy vấn theo tập ID | Field/row scope, tổng khối lượng |
| **Bulk export file** | Tạo CSV/XLSX/PDF/ZIP/JSON chứa dữ liệu | Bản sao ngoài hệ thống, nơi nhận, retention |
| **Bulk transfer** | Đẩy stream/file sang đối tác hoặc kho khác | Mục đích, biên giới kiểm soát, bản sao downstream |
| **Batch processing nội bộ** | Xử lý nhiều bản ghi để tính toán | Quyền dịch vụ, dữ liệu trung gian, log, output |
| **Backup/replication** | Sao chép nhằm khôi phục/vận hành | Privilege và lifecycle khác export nghiệp vụ |
| **User data access request** | Cung cấp dữ liệu đúng phạm vi yêu cầu hợp lệ | Xác minh đối tượng, phạm vi và điều kiện áp dụng |

Một batch job nội bộ không nhất thiết cần tạo **file người dùng tải được**. Ngược lại, API có trả ít record mỗi request vẫn có thể là một đường export nếu client tích lũy toàn bộ kết quả.

### 2.1. Phân biệt chức năng hợp lệ với lạm dụng

Nhiều nhu cầu bulk là chính đáng: đối soát chứng từ, di chuyển dữ liệu có phê duyệt, khôi phục dịch vụ, cung cấp dữ liệu cho đúng chủ thể hoặc thực hiện một yêu cầu hợp lệ. Biện pháp giảm truy cập không nên trở thành trở ngại tùy tiện đối với các nhiệm vụ đó.

Cần có **quy trình có thẩm quyền cho tác vụ bulk hợp lệ**, thay vì cấp một quyền **export_all** không giới hạn cho mọi người dùng nội bộ.

## 3. Mô hình đe dọa của bulk export

Bulk export làm tăng nguy cơ theo nhiều chiều:

| Nguy cơ | Ví dụ | Hậu quả |
| --- | --- | --- |
| Quyền quá rộng | Role Support có thể xuất toàn bộ khách hàng | Lộ dữ liệu ngoài nhiệm vụ |
| Bỏ kiểm tra tenant | Tham số tenantId do client thay được | Truy cập dữ liệu đơn vị khác |
| Tích lũy phân trang | 200 request × 100 rows | Vượt ngưỡng nếu chỉ kiểm tra từng request |
| Field creep | SELECT * tự thêm cột nhạy cảm mới | Xuất dữ liệu ngoài hợp đồng |
| Mục đích mở rộng | Export giao hàng được tái dùng cho marketing | Dùng dữ liệu ngoài mục đích |
| Token/service account | Một service key dùng cho nhiều job | Khó gắn trách nhiệm và hạn mức |
| Tệp có vòng đời riêng | CSV tồn tại trên máy nhân viên | Khó thu hồi hoặc xử lý xóa |
| Download URL chuyển tiếp | Người không được phép dùng signed URL còn hạn | Chia sẻ vượt người nhận dự kiến |
| Log và retry | Worker log vài dòng raw khi lỗi | Bản sao trong telemetry/DLQ |
| Lạm dụng công cụ quản trị | DB console/BI cho xuất thẳng | Bypass PDP/PEP ứng dụng |
| Báo cáo nhóm nhỏ | Aggregate tiết lộ thông tin cá nhân | Tái nhận diện qua truy vấn lặp |
| Phối hợp nhiều tài khoản | Nhiều actor gom dữ liệu cùng một scope | Bypass quota theo user đơn lẻ |

Không phải nguy cơ nào cũng giải quyết bằng rate limit. Ví dụ **ngăn IDOR** cần kiểm tra quyền đúng resource; **ngăn field creep** cần allowlist; **ngăn bản sao sau tải** cần giảm nội dung xuất và chính sách nơi nhận.

## 4. Nguyên tắc quyết định: ai được lấy *tập* dữ liệu nào?

Một quyết định bulk nên xét đồng thời:

~~~text
Actor + Action + Resource Scope + Purpose + Data Labels
+ Recipient + Volume + Time Window + Workflow State
+ Retention / Additional Obligations
~~~

| Yếu tố | Câu hỏi phải trả lời |
| --- | --- |
| **Actor** | Người hoặc service nào? Xác thực và quyền từ nguồn tin cậy? |
| **Action** | read_one, list, bulk_read, export_file, export_raw, share_external? |
| **Scope** | Tenant, owner, assignment, tập hồ sơ, thời kỳ, trạng thái? |
| **Labels** | Public/Internal/Confidential/Restricted, category và nhãn dẫn xuất? |
| **Purpose** | Nhu cầu cụ thể đã duyệt, dùng dữ liệu nào đủ cho nó? |
| **Recipient** | File/stream đến ai, kênh nào, có tiếp tục chia sẻ? |
| **Volume** | Rows, bytes, tài sản, số field, tổng số lần xuất? |
| **Time** | Phiên, kỳ báo cáo, cửa sổ quota và thời gian hiệu lực quyền? |
| **Lifecycle** | File tạm, bản phát hành, log, backup, data test được giữ đến khi nào? |
| **Evidence** | Phê duyệt/ngoại lệ và quyết định được ghi bằng metadata nào? |

### 4.1. Quyền đọc không tự động là quyền bulk

Một mô hình action rõ ràng:

| Action | Khả năng | Điều kiện ví dụ |
| --- | --- | --- |
| **read_summary** | Xem thống kê | Có mục đích và phạm vi nghiệp vụ |
| **read_assigned_record** | Xem record được giao | Row/tenant authorization |
| **read_masked** | Xem bản che | Field mask ở server |
| **read_raw** | Xem trường gốc một record | Need-to-know và workflow |
| **bulk_read** | Đọc nhiều record | Scope và budget tích lũy |
| **export_aggregate** | Tạo file số liệu tổng hợp | Ngưỡng aggregate và người nhận |
| **export_detail** | Tạo file nhiều dòng chi tiết | Phê duyệt scope, fields, volume |
| **export_restricted_raw** | Tạo bản xuất dữ liệu đặc biệt nhạy cảm | Thẩm quyền cao hơn, thời hạn, audit |
| **share_external** | Chuyển sang bên nhận ngoài phạm vi ban đầu | Kiểm tra điều kiện chia sẻ riêng |
| **replay_or_reexport** | Tải lại hoặc tái phát dữ liệu cũ | Kiểm tra quyền hiện tại và bản sao |

Các action này là lựa chọn thiết kế, không phải một chuẩn tên gọi bắt buộc.

## 5. Phân loại dữ liệu quyết định mức kiểm soát bulk

Một taxonomy minh họa có thể dùng **Public < Internal < Confidential < Restricted**. Nhưng mức nhạy cảm chỉ là một đầu vào; dữ liệu về sức khỏe, định danh, bí mật truy cập hoặc hồ sơ vị trí có thể cần kiểm soát đặc thù theo loại nội dung, không chỉ nhãn tổng quát.

| Tình huống | Gợi ý kiểm soát |
| --- | --- |
| Báo cáo thống kê đã đánh giá không nhận diện | Row/field contract, chống suy luận nhóm nhỏ |
| Danh sách nội bộ ít nhạy cảm | Scope theo nhiệm vụ, quota và nơi nhận |
| Dữ liệu liên hệ cá nhân | Field allowlist, purpose/relationship, hạn mức export |
| Hồ sơ định danh/sức khỏe nhạy cảm | Phê duyệt phù hợp, giới hạn theo hồ sơ, log metadata, quyền tải nghiêm ngặt |
| Ảnh/PDF giấy tờ | Giảm file nguồn, redaction đúng nghĩa và kiểm tra metadata |
| Credentials/secrets | Không đưa vào bulk export nghiệp vụ thông thường |
| Tài sản chưa được phân loại | Không suy Public; đánh giá trạng thái thiếu nhãn/coverage |

**Chọn mức nhãn cao nhất** chỉ có thể là biện pháp bảo vệ tạm khi các mức so sánh được trong cùng taxonomy. Với purpose, recipient và retention, không thể áp phép max đơn giản.

### 5.1. Derived data và pseudonymization

Một bảng đã hash/tokenized vẫn có thể liên kết tới người dùng nếu miền giá trị nhỏ, mapping còn tồn tại hoặc có khóa join. Bulk export các token đó không tự nhiên an toàn. Một bản tổng hợp có nhóm quá nhỏ cũng có thể bị suy luận từ những tập dữ liệu ngoài hệ thống.

Khi hạ nhãn hoặc mở hạn mức cho dữ liệu dẫn xuất, cần đánh giá **lineage, khả năng tái nhận diện và ngữ cảnh người nhận**.

## 6. Thiết kế quota đa chiều

Chỉ giới hạn số dòng trong mỗi request thường không đủ.

| Giới hạn | Ví dụ tác dụng | Lỗ hổng nếu đứng một mình |
| --- | --- | --- |
| **Rows per response** | Tránh trả danh sách quá dài | Tích lũy nhiều trang |
| **Bytes per response** | Ngăn tải payload khổng lồ | Có thể lặp nhiều request |
| **Requests per minute** | Chống gọi dồn dập | Gọi chậm kéo dài vẫn gom hết |
| **Rows/bytes per time window** | Hạn tổng lượng trong một kỳ | Dồn sang cửa sổ tiếp theo |
| **Concurrent export jobs** | Hạn xử lý song song | Chạy nối tiếp nhiều job |
| **Active downloadable files** | Hạn số bản sao đang sẵn | Tải về rồi xóa server không thu hồi file client |
| **Unique records exposed** | Theo dõi lượng đối tượng khác nhau | Cần định danh phù hợp và bảo vệ bộ đếm |
| **Per-purpose / per-case budget** | Gắn lượng truy cập với nhiệm vụ | Một actor xin nhiều case giả nếu workflow yếu |
| **Per-tenant / team budget** | Hạn tổng quyền của nhiều actor | Cần cân bằng hoạt động hợp lệ của tổ chức |
| **Recipient budget** | Giới hạn dữ liệu gửi sang cùng bên nhận | Người nhận khác có thể cùng một tổ chức |
| **Field sensitivity budget** | Áp ngưỡng chặt hơn cho dữ liệu nhạy cảm | Phụ thuộc chất lượng nhãn và loại field |

**Không có một quota số học chung** phù hợp mọi doanh nghiệp. Hạn mức phải được phê duyệt theo tính cần thiết, mức tác động, đặc tính công việc và khả năng phục vụ nhiệm vụ chính đáng.

### 6.1. Vì sao phải giới hạn tích lũy?

Giả sử API chỉ cho 100 đơn mỗi request. Một client gửi 200 request sẽ nhận tới 20.000 đơn nếu tất cả request đều được duyệt mà không theo dõi tổng scope. Việc dùng phân trang không đồng nghĩa đã kiểm soát bulk.

Thậm chí limit theo 10 phút cũng chưa đủ nếu actor xuất qua nhiều giờ hoặc dùng nhiều khóa. Cần **budget theo nhiệm vụ, người dùng, service identity, tenant, người nhận và thời gian dài hơn**, tùy threat model.

### 6.2. Đếm rows và đếm dữ liệu duy nhất

Lặp truy xuất cùng 100 record và lấy 100 record mới tạo rủi ro khác nhau. Có thể theo dõi **distinct record count** hoặc tập nguồn đã phát trong phạm vi được phép, nhưng bộ đếm này có thể làm phát sinh metadata nhạy cảm. Hãy giảm chi tiết, giới hạn retention và không thu thêm raw ID vào log chỉ để đếm.

## 7. Cấu trúc budget và giới hạn theo cửa sổ

Một ví dụ policy minh họa:

~~~yaml
bulk_access_policy:
  version: 1
  report_type: ASSIGNED_ORDER_RECONCILIATION
  scope:
    tenant_source: trusted_identity
    records: assigned_case_only
    permitted_fields:
      - order_ref
      - status
      - approved_amount
      - updated_at
  limits:
    max_rows_per_job: 2000
    max_file_bytes: 5242880
    max_concurrent_jobs: 1
    max_jobs_per_workday: 3
    max_rows_per_case: 3000
  review_triggers:
    - request_exceeds_case_budget
    - newly_requested_sensitive_field
    - recipient_changed
    - policy_or_label_conflict
  distribution:
    only_approved_recipient: true
    require_download_authorization: true
  lifecycle:
    rule_ref: approved_case_export_lifecycle
~~~

Các số trên chỉ minh họa **cách biểu diễn giới hạn**, không phải mức khuyến nghị chung hay nghĩa vụ pháp lý. Trong sản phẩm thật, “workday” phải có múi giờ, mốc tính và quy tắc nghỉ cụ thể; “per case” cần định danh vụ việc đáng tin, không cho client tự tạo vô hạn.

### 7.1. Nhiều giới hạn được áp cùng lúc

Một job có thể chỉ tạo khi thỏa:

~~~text
rows_requested <= max_rows_per_job
AND bytes_estimate <= max_file_bytes
AND rows_already_exported_for_case + rows_requested <= case_budget
AND concurrent_jobs < max_concurrent_jobs
AND purpose_and_recipient_approved == true
AND actor_still_authorized == true
~~~

Nên bảo vệ cả tổng lượng **đã cấp quyền và đang chờ xuất** để tránh race condition: hai job cùng đọc quota “còn 2.000 rows” và mỗi job đều chiếm vượt mức.

### 7.2. Estimate và actual

Ước tính số dòng/bytes trước khi chạy có thể sai. Cần áp hạn mức **khi stream/generate** nữa, không chỉ ở request. Khi vượt giới hạn trong lúc chạy, dừng an toàn, không publish file một phần ngoài policy và xử lý các artifact tạm.

## 8. Ngăn bypass bằng phân trang, tìm kiếm và truy vấn lặp

### 8.1. Pagination

Pagination hỗ trợ hiệu năng và UX nhưng **không phải cơ chế chống export**. Kiểm soát cần xét tổng các trang đã truy cập, đặc biệt với danh sách có thể sắp xếp và lọc tự do.

Các kỹ thuật:

- Ràng buộc scope truy vấn tại backend theo actor/tenant/assignment.
- Đặt page size hợp lý và hạn mức truy cập tổng.
- Kiểm tra entitlement riêng cho bulk traversal hoặc background enumeration.
- Giám sát nhiều trang liên tiếp, tải nhanh bất thường, lọc phủ toàn tập.
- Không cấp token truy vấn có thể duyệt toàn bộ dataset nếu actor chỉ cần một vụ việc.

### 8.2. Cursor không phải quyền

Cursor pagination giúp truy vấn nhất quán hơn offset trong một số bài toán, nhưng cursor bị chia sẻ/đánh cắp hoặc tạo cho một scope rộng vẫn có thể hỗ trợ trích xuất hàng loạt. Cursor cần gắn với **actor, phạm vi, thời điểm, filter và chính sách**; không chứa raw thông tin cá nhân hoặc bí mật không cần thiết.

### 8.3. Search enumeration

Một người có thể lần lượt tìm từng chữ cái, từng ngày hoặc từng khu vực để gom hết kết quả. Khi thiết kế search API, cần quan sát **độ phủ truy vấn qua thời gian**, không chỉ limit 50 kết quả mỗi trang. Với tác vụ cần thống kê, hãy cung cấp aggregate thay vì cho tải mọi kết quả tìm kiếm.

### 8.4. GraphQL và nested queries

GraphQL có thể cho client chủ động chọn field, nested relation và kích thước truy vấn. Ngoài row-level/field-level authorization, cần giới hạn **query complexity, depth, batch size, số node trả và tổng access budget**. Một query hợp cú pháp không tự có quyền lấy mọi field lồng nhau.

## 9. Row-level authorization trước khi áp hạn mức

Quota không sửa được lỗi **cross-tenant access**. Nếu user không có quyền đọc record X, giới hạn chỉ 10 dòng vẫn là vi phạm.

Một truy vấn minh họa:

~~~sql
-- Tham số trusted_* lấy từ server-side identity/workflow.
-- Quyền export được kiểm tra riêng trước khi query.
SELECT
    o.order_ref,
    o.status,
    o.approved_amount,
    o.updated_at
FROM orders AS o
WHERE o.tenant_id = :trusted_tenant_id
  AND o.updated_at >= :approved_from
  AND o.updated_at < :approved_to
  AND EXISTS (
      SELECT 1
      FROM case_assignments AS a
      WHERE a.case_ref = :approved_case_ref
        AND a.order_ref = o.order_ref
        AND a.actor_id = :trusted_actor_id
        AND a.active = TRUE
  )
ORDER BY o.order_ref;
~~~

Không dùng **SELECT *** để xuất toàn bộ cột rồi tự xóa cột nhạy cảm ở UI. Query phải trả tập trường được phê duyệt; ràng buộc tenant và quan hệ actor/resource không thể do client tự khai.

### 9.1. Row count không phải đơn vị đo rủi ro duy nhất

Một bảng có 1.000 rows chỉ chứa số lượng tổng hợp có thể có rủi ro khác bảng có 1.000 rows chứa ảnh giấy tờ. Với nested objects, một row có thể chứa hàng trăm bản ghi liên quan. Cần tính theo **đối tượng nhạy cảm, số field, bytes, quan hệ và mức chi tiết**, không chỉ số hàng SQL.

### 9.2. Chặn thay đổi filter sau phê duyệt

Nếu job được duyệt xuất các đơn **đang khiếu nại trong tuần A**, actor không nên sửa filter sang **mọi đơn trong năm B** khi tải. Lưu phạm vi được duyệt ở server và gắn với job; worker phải kiểm tra lại trước khi chạy.

## 10. Field-level minimization và giới hạn cột

Bulk export nên dùng **report contract** với field allowlist, version và nhãn rõ.

| Use case | Fields đủ dùng | Fields không nên mặc định xuất |
| --- | --- | --- |
| Tỷ lệ giao trễ | region, week, total, late_count | name, phone, address, note |
| Đối soát đơn được giao | orderRef, status, amount, updatedAt | Hồ sơ nhận dạng, lịch sử riêng tư |
| Thống kê lỗi hệ thống | errorCode, count, date | requestBody, accessToken, raw email |
| Xác minh chứng từ | verificationRef, status | Ảnh giấy tờ đầy đủ nếu không cần |
| Kiểm tra tình trạng exporter | jobRef, state, progress | Dữ liệu đang được xuất |

### 10.1. Không lấy serializer nghiệp vụ làm serializer export

Một object **CustomerEntity** có thể chứa cả thuộc tính nhạy cảm mới được thêm bởi đội khác. Nếu export tự serialize toàn entity, schema mới có thể lọt vào tệp không cần thay mã export. Nên dùng projection/DTO riêng, có kiểm thử xác minh **chỉ các field đã phê duyệt** được xuất.

### 10.2. Mask trước khi tạo file

Nếu actor chỉ được xem số điện thoại che một phần, export không được lấy nguyên số rồi để frontend hiển thị dấu sao. **Field filtering, masking và redaction phải xảy ra trong pipeline được kiểm soát**, và file cuối phải được kiểm tra thực tế.

## 11. Kiến trúc PDP/PEP cho bulk authorization

Một mô hình quyết định truy cập theo policy có:

- **PAP:** quản trị và phê duyệt chính sách.
- **PDP:** đánh giá actor, action, resource, label, purpose, volume và recipient.
- **PIP:** cung cấp thuộc tính đáng tin từ identity, catalog, workflow, quota ledger, recipient registry.
- **PEP:** thực thi quyết định tại API, database adapter, export worker và download endpoint.
- **Audit/reconciliation:** theo dõi kết quả và kiểm chứng hành vi.

~~~mermaid
flowchart TD
    A[Actor yêu cầu bulk] --> B[API PEP: xác thực/action]
    B --> C[PDP: policy + dữ liệu nhãn]
    D[PIP: roles/tenant/assignment] --> C
    E[PIP: quota ledger/recipient] --> C
    F[PAP: policy version được duyệt] --> C
    C --> G{Decision}
    G -->|DENY| H[Từ chối an toàn + audit metadata]
    G -->|REVIEW| I[Workflow phê duyệt]
    G -->|ALLOW có obligations| J[Reserve quota + job scope]
    I --> J
    J --> K[Worker PEP: revalidate]
    K --> L[DB projection có row/field scope]
    L --> M[Kiểm tra actual volume]
    M --> N[File riêng tư có TTL]
    N --> O[Download PEP/recipient check]
    O --> P[Audit + lifecycle + cleanup]
~~~

**PEP không được bỏ qua nghĩa vụ** (obligations) mà PDP trả về, ví dụ **mask_phone**, **maximum_rows**, **approved_recipient**, **ttl**, **audit**. Nếu worker chỉ đọc boolean ALLOW rồi xuất mọi cột, thiết kế chưa đáp ứng policy.

### 11.1. Những điểm dễ bị bỏ quên

- Database console, BI connector có tài khoản quyền cao.
- Batch job dùng credential lâu dài.
- Object storage mà nhân viên có thể liệt kê và tải thẳng.
- Export qua email/attachment ngoài API chính.
- GraphQL resolver và search index.
- Retry job xử lý payload có thông tin gốc.
- Notebook hoặc công cụ phân tích có thể export dữ liệu đã được query.

Không thể tuyên bố “bulk export bị giới hạn” nếu các đường này vẫn tự do trích xuất tập dữ liệu tương đương.

## 12. Quota ledger: Ghi nhận và áp dụng hạn mức thực tế

**Quota ledger** là cơ chế lưu những đơn vị truy cập hoặc xuất đã cấp/đã tiêu thụ trong phạm vi phù hợp. Có thể theo dõi theo **actor + tenant + purpose + case + time window**, kết hợp với recipient hoặc reportType khi cần.

Một bản ghi metadata minh họa:

~~~json
{
  "budgetRef": "BUDGET-DEMO-018",
  "scope": {
    "tenantRef": "TENANT-DEMO",
    "purposeRef": "ORDER_RECONCILIATION",
    "caseRef": "CASE-DEMO-023"
  },
  "windowRef": "APPROVED-REPORT-PERIOD",
  "reservedRows": 400,
  "committedRows": 350,
  "pendingJobs": 1,
  "policyRef": "bulk-access-policy-v3"
}
~~~

Không nên lưu danh sách raw customer IDs trong mọi bản ghi quota nếu chỉ cần bộ đếm hoặc tham chiếu có thể kiểm soát. Ledger vẫn có thể là metadata nhạy cảm và cần quyền, retention, kiểm toán riêng.

### 12.1. Reserve → Commit → Release

Trình tự điển hình:

1. **Reserve** hạn mức trước khi bắt đầu công việc; tránh hai job cùng chiếm toàn bộ quota còn lại.
2. **Consume** khi worker thực sự xử lý/xuất data, quan sát actual rows/bytes.
3. **Commit** phần đã hoàn tất khi file hợp lệ được tạo hoặc dữ liệu đã được phát theo định nghĩa.
4. **Release** reservation không sử dụng khi job thất bại/hủy, theo policy.
5. **Reconcile** sai khác do crash hoặc timeout, tránh quota bị khóa vô hạn hoặc tính trùng.

Trong hệ thống nhiều worker, việc reserve và commit cần đủ tính nhất quán, chẳng hạn giao dịch nguyên tử hoặc cơ chế đồng bộ phù hợp. Không chỉ đọc số quota trong cache rồi cập nhật kiểu **read-modify-write** không an toàn.

### 12.2. Khi download lại file

Một file có thể được tải nhiều lần sau khi tạo. Chính sách cần phân biệt **quy mô dataset đã được xuất** và **số lần/bên nhận đã tải**. Đếm lại số rows mỗi lần tải có thể làm quota sai ý nghĩa; nhưng không đếm tải lại có thể bỏ qua nguy cơ phân phối. Nên có **volume budget** và **distribution/download budget** riêng khi phù hợp.

## 13. Approval workflow cho bulk nhạy cảm

Không nên chỉ bật một hộp thoại “Bạn chắc chắn muốn xuất?”; đó là xác nhận thao tác, **không phải phê duyệt quyền và mục đích**.

Một yêu cầu review có thể gồm:

| Thuộc tính | Cần xác minh |
| --- | --- |
| Requester / service | Actor và nhiệm vụ, danh tính đáng tin |
| Purpose | Vì sao cần tập dữ liệu này? |
| Data source/scope | Hệ thống, tenant, thời gian, tập bản ghi |
| Labels/categories | Nhóm dữ liệu và mức nhạy cảm |
| Fields/precision | Trường cần xuất và mức chi tiết |
| Volume estimate | Rows/bytes/records và giới hạn |
| Recipient | Ai nhận và nơi tiếp tục lưu |
| Alternatives | Có thể dùng dashboard, aggregate hay dữ liệu ít chi tiết? |
| Validity | Quyền có hiệu lực trong bao lâu, cho đúng job nào? |
| Retention | File và bản sao được giữ tới khi nào? |
| Approval | Người có thẩm quyền, lý do và policy version |

### 13.1. Phân tách nhiệm vụ

Những export có tác động lớn có thể cần phê duyệt bởi **data owner** và bộ phận phù hợp về security/privacy hoặc chuyên trách, theo chính sách của tổ chức. Với các trường hợp đơn giản, policy có thể cho auto-approve khi nằm trong vùng đã được chứng minh an toàn.

Không có quy tắc phổ quát rằng mọi export phải duyệt hai người. Điều quan trọng là **quyền phê duyệt rõ, không để người yêu cầu tự cấp quyền ngoài phạm vi**.

### 13.2. Approval gắn với manifest bất biến về phạm vi

Một approval nên tham chiếu đến **job/report/version, row scope, field allowlist, purpose, recipient và mức volume**. Không dùng approval chung kiểu “được export khách hàng” rồi cho actor chọn dataset khác sau đó.

### 13.3. Xử lý yêu cầu vượt hạn mức

Khi request vượt budget, các phương án gồm: giảm tập bản ghi, tạo aggregate, phân nhỏ **theo nghiệp vụ có scope vẫn được duyệt**, nâng cấp bằng quy trình có thẩm quyền hoặc từ chối. Không cho phép **chẻ thành nhiều job để lách tổng hạn mức**.

## 14. Từ request đến file: kiểm soát ở từng giai đoạn

~~~mermaid
flowchart TD
    A[Request bulk export] --> B[Authentication và action authorization]
    B --> C[Purpose/recipient + row/field contract]
    C --> D[Estimate và reserve cumulative quota]
    D --> E{Approved hoặc review pass?}
    E -->|Không| F[DENY, release quota, audit]
    E -->|Có| G[Job immutable scope]
    G --> H[Worker revalidate quyền/labels]
    H --> I[Authorized query + streaming projection]
    I --> J[Enforce actual rows/bytes + masking]
    J --> K{Policy/schema/output check}
    K -->|Fail| L[Cleanup artifact, reconcile quota]
    K -->|Pass| M[Private object với lifecycle]
    M --> N[Download authorization]
    N --> O[Audit tối thiểu và theo dõi tiêu thụ]
    M --> P[Expire/revoke/delete theo policy]
~~~

### 14.1. Không tạo file raw rồi mới lọc

Nếu worker lấy toàn bảng ra file tạm, sau đó xóa các cột nhạy cảm để phát bản cuối, dữ liệu thô vẫn có thể tồn tại trong temp disk, error dump, log hoặc backup. Ưu tiên **projection trong truy vấn** và xử lý stream chỉ với tập trường được phép.

### 14.2. Validate đầu ra

Trước khi đánh dấu **READY**, kiểm tra:

- schema và số field đúng hợp đồng;
- actual rows/bytes trong hạn mức;
- nhãn/độ chi tiết và masking/redaction đúng;
- không có sheet ẩn, PDF layer, metadata hoặc file phụ không được phép;
- nơi nhận và quyền download khớp approval;
- file được lưu private, có TTL và owner.

### 14.3. Job cũ khi quyền thay đổi

Một người có thể bị thu hồi assignment giữa lúc tạo job và lúc file được publish. Cần revalidate **trước khi đọc nguồn, trước khi phát hành và khi download** theo mô hình nhất quán đã duyệt. Không coi authorization ở request ban đầu là quyền bất biến.

## 15. Giới hạn API trả dữ liệu theo luồng

Streaming giúp xử lý dữ liệu lớn mà không giữ mọi row trong bộ nhớ, nhưng **không giảm lượng dữ liệu truy cập** nếu server vẫn stream toàn bộ database.

Một stream an toàn cần:

1. Quyền bulk và phạm vi đã được duyệt trước khi mở stream.
2. Cursor/query dùng projection và row authorization tại nguồn.
3. Theo dõi actual count/bytes khi phát.
4. Giới hạn thời gian chạy, cancel, timeout và backpressure.
5. Không “mở cửa” khi quota service lỗi.
6. Không log từng row.
7. Quy tắc xử lý khi stream đã phát một phần dữ liệu rồi phải dừng.
8. Audit và tiêu thụ quota phản ánh dữ liệu thực sự đã phát trong phạm vi có thể quan sát.

### 15.1. Vấn đề dừng stream giữa chừng

Nếu stream gửi 1.000 dòng rồi gặp giới hạn, không thể “thu hồi” dữ liệu đã gửi trước. Chính sách cần thiết kế **preflight estimate, upper bounds và kiểm tra streaming** để giảm nguy cơ vượt hạn; khi dừng thì trạng thái và audit phải phản ánh rõ partial delivery.

Với tác vụ cần file nguyên vẹn, ưu tiên **tạo vào vùng private tạm, validate rồi mới cho tải**, thay vì phát trực tiếp một CSV chưa hoàn tất và khó kiểm soát.

## 16. File export: CSV, XLSX, PDF, JSON và ZIP

Một bulk export có thể lộ dữ liệu ngoài các cột hiển thị:

| Định dạng | Nội dung có thể bị bỏ sót | Kiểm soát |
| --- | --- | --- |
| CSV | Các cột thừa, dấu phân cách, giá trị giống công thức | Allowlist, encoding đúng và chống formula injection |
| XLSX | Sheet ẩn, named ranges, comments, công thức, metadata | Tạo workbook mới, kiểm tra mọi sheet/metadata |
| PDF | Text layer, annotation, file nhúng, dữ liệu bị phủ đen | Redaction thật và kiểm chứng bản phát hành |
| JSON | Nested objects, arrays lớn, debug fields | Schema projection và giới hạn nesting |
| ZIP | File bổ sung không thuộc request, manifest/path | Kiểm kê thành phần và tổng volume |
| Ảnh | Pixel, QR, chữ ký, EXIF GPS, thumbnail | Đánh giá nội dung và metadata, giảm file nguồn |
| Parquet/data lake | Cột không nhìn thấy qua UI, partition phụ | Schema review, truy cập dataset theo quyền |
| Database dump | Toàn bảng, schema, dữ liệu hệ thống, lịch sử | Quy trình đặc biệt, không dùng cho báo cáo thông thường |

### 16.1. CSV formula injection

Giá trị người dùng nhập có thể bắt đầu bằng các ký tự được chương trình bảng tính diễn giải là công thức. Khi xuất CSV, phải có cách tạo cell an toàn phù hợp phần mềm đích; kiểm thử các chuỗi có ký tự điều khiển/whitespace trước ký tự công thức. Với XLSX, có thể định dạng giá trị từ người dùng thành **text cells** thay vì tạo formula.

Biện pháp này bổ sung cho minimization: chỉ một cột text được phép xuất cũng có thể gây rủi ro.

### 16.2. PDF redaction không chỉ là lớp phủ

Nếu dùng PDF để gửi một phần hồ sơ, che bằng hình chữ nhật có thể để lại text layer hoặc metadata. Kiểm tra file phát hành thật: nội dung cần loại không còn nằm trong text layer, annotation, embedded files hay thumbnail. Bản gốc có quyền và retention riêng.

## 17. Object storage, signed URL và quyền tải

Sau khi worker tạo file, **điểm download** phải thực thi quyền riêng.

Các điều kiện thường cần:

- file thuộc đúng job và tenant được duyệt;
- requester là owner hoặc recipient hợp lệ;
- approval chưa hết hạn/revoke;
- job đã qua bước validate;
- định dạng và tập dữ liệu còn đúng policy;
- object chưa expired và có quyền private;
- số lần tải/tần suất đúng policy;
- audit metadata không ghi token hay nội dung thô.

### 17.1. Signed URL có giới hạn

Signed URL có thể chuyển tiếp khi còn hạn. Giới hạn TTL làm giảm cửa sổ truy cập nhưng không ngăn người nhận lưu lại file và không chắc thu hồi mọi URL đã phát nếu không có cơ chế tương ứng. Với dữ liệu nhạy cảm, có thể cần **download proxy kiểm tra danh tính tại mỗi lần tải** hoặc cách phân phối có ràng buộc khác.

### 17.2. File được tải không còn hoàn toàn dưới quyền server

Ngay cả khi backend xóa object sau 30 phút, file trên máy người nhận, hộp thư hoặc hệ thống đối tác có thể vẫn tồn tại. Chính sách phải xét **người nhận, nghĩa vụ sử dụng tiếp và khả năng quản lý bản sao**, không tuyên bố server đã xóa thì mọi bản sao biến mất.

## 18. Scheduled exports và service accounts

Bulk export không chỉ do người dùng bấm nút; nhiều hệ thống có job tự chạy:

- gửi báo cáo đầu ngày tới email group;
- đồng bộ CSV cho đối tác;
- snapshot dữ liệu sang warehouse;
- export phục vụ sao lưu hoặc vận hành;
- gửi file theo lịch cho đơn vị kiểm toán.

Với scheduled jobs, cần:

1. Mỗi job có **purpose, recipient, dataset contract và owner** rõ.
2. Service account được cấp quyền giới hạn đúng báo cáo, không dùng credential quản trị chung.
3. Lịch chỉ chạy khi thật sự cần; xem xét dashboard/on-demand.
4. Trước lần chạy, kiểm tra lại người nhận, schema, nhãn, scope và policy.
5. Có quota theo job và tổng chu kỳ, không mặc định mở vô hạn vì là service.
6. Theo dõi file không có lượt tải, lỗi gửi, người nhận đã rời nhóm.
7. Tài sản export và backup có vòng đời riêng.
8. Khi owner hoặc mục đích hết hiệu lực, tắt job và xử lý bản sao theo policy.

**Một service account “đã được cấp quyền trước đây” không chứng minh mọi bản ghi mới hoặc consumer mới đều nằm trong scope hợp lệ.**

## 19. Tối thiểu hóa quyền trong BI, SQL console và data warehouse

Một số hệ thống chỉ kiểm soát export qua ứng dụng, nhưng BI hoặc database console có thể truy cập trực tiếp cùng nguồn.

| Đường truy cập | Rủi ro | Hướng xử lý |
| --- | --- | --- |
| BI dashboard Download underlying data | Xuất dữ liệu thô thay vì số liệu tổng hợp | Chỉ cho view/report đã duyệt, giảm quyền download |
| SQL console | Query toàn bảng qua tài khoản đặc quyền | Role/warehouse policy, query governance, audit |
| Data lake object read | Tải thẳng file partition | Quyền object theo tenant/dataset, lifecycle |
| Notebook/ETL | Dễ sao chép data frame ra CSV | Service identity, dataset allowlist, egress controls |
| Data warehouse share | Consumer nhận toàn dữ liệu copy | Mục đích, mức chi tiết, recipient, retention |
| Admin tooling | Bỏ qua API PEP | Quyền đặc quyền có kiểm toán và phạm vi ràng buộc |

Nếu các công cụ này không tích hợp được cùng PDP, cần **biện pháp tương đương tại datasource, role, query layer, network egress và audit**, cùng cơ chế đối soát.

### 19.1. Phân quyền dữ liệu tại nơi đọc

Row-level security, column permissions và views đã định nghĩa có thể hỗ trợ giới hạn query, nhưng cần xem quyền của tài khoản đặc quyền, truy cập vào bảng gốc và những đường xuất khác. Không tự suy rằng một view đúng có nghĩa mọi notebook đều dùng view đó.

## 20. Bảo vệ log, metrics, queue và nơi lưu tạm

Bulk export dễ tạo log chứa dữ liệu ở các thời điểm:

- ghi raw SQL parameters;
- lưu request body kèm danh sách ID hoặc filter nhạy cảm;
- in vài dòng dữ liệu khi lỗi serialize;
- dump toàn DataFrame trong exception;
- ghi provider response hoặc file preview;
- nhét raw rows vào queue/retry/DLQ;
- đính kèm CSV production vào ticket để debug.

### 20.1. Mẫu audit metadata

~~~json
{
  "event": "bulk_export.request_reviewed",
  "requestRef": "BULK-DEMO-041",
  "actorRole": "reconciliation_operator",
  "purposeRef": "CASE_RECONCILIATION",
  "caseRef": "CASE-DEMO-023",
  "reportType": "ASSIGNED_ORDER_RECONCILIATION",
  "decision": "REVIEW_REQUIRED",
  "reasonCode": "VOLUME_EXCEEDS_APPROVED_BUDGET",
  "policyRef": "bulk-access-policy-v3"
}
~~~

Không ghi số điện thoại, địa chỉ hoặc dòng CSV vào log. **caseRef/jobRef cũng có thể liên kết tới hồ sơ cá nhân**, nên audit có retention, quyền và mục đích riêng.

### 20.2. Metrics không cần số định danh từng khách hàng

Thay vì nhãn metrics có email hoặc order ID từng bản ghi, theo dõi:

- loại report và category nhạy cảm;
- số rows/bytes theo nhóm được phép;
- tổng request/job được chấp thuận, từ chối, chuyển review;
- vi phạm quota, job bị hủy, orphan files;
- kết quả kiểm tra field allowlist;
- trạng thái dọn file và độ trễ thu hồi.

Giữ mức tổng hợp đủ cho vận hành, không tạo thêm một bảng lịch sử mọi cá nhân đã được xuất chỉ để tính biểu đồ.

## 21. Retention của export và các bản sao

Bulk access hạn chế ai được nhận dữ liệu. **Storage minimization** quyết định file và các bản sao được giữ trong bao lâu.

| Bản sao | Chính sách cần kiểm tra |
| --- | --- |
| Temporary object của worker | Cleanup sau thành công/thất bại, retry, crash |
| Published file trong object storage | TTL, owner, revoke, quyền download |
| CDN/cache | Cache-control và không phát bản bị thu hồi |
| Email attachment | Người nhận và nơi giữ theo quy trình |
| Download trên máy khách | Hướng dẫn, quyền và hạn chế khả năng thu hồi |
| Data warehouse copy | Purpose, dataset scope, retention riêng |
| Logs/traces | Không ghi raw payload, lịch giữ audit |
| Queue/DLQ | Không giữ raw rows ngoài nhu cầu, cleanup |
| Backup và object versions | Vòng đời và kiểm tra dữ liệu quá hạn sau restore |
| Test/CI artifacts | Dữ liệu giả, lịch dọn ngắn theo tác vụ |
| External recipient copy | Điều kiện xử lý tiếp và khả năng đối soát |

### 21.1. Không sao chép retention của nguồn

Một kho nguồn cần giữ chứng từ theo nghĩa vụ hợp lệ **không làm cho file CSV gửi email được phép giữ cùng thời hạn**. Ngược lại, không được xóa bản ghi bắt buộc chỉ vì một file download đã hết TTL. Retention cần theo **bản sao và mục đích**.

### 21.2. Xóa và restore

Khi file export hết hạn, cần xử lý object chính, temp, cache, index, bản sao thuộc hệ thống quản lý và các ngoại lệ. Với backup bất biến, có thể không xóa từng object ngay; phải đảm bảo vòng đời backup và **ngăn file đã hết hạn được phát hành lại sau restore**.

## 22. Policy-as-code: Giới hạn bulk export theo ngữ cảnh

Ví dụ pseudo YAML mô tả các nguyên tắc, **không phải cấu hình chạy trực tiếp** của một engine:

~~~yaml
policy_id: bulk_export_access_minimization
version: 3
taxonomy_ref: company-classification-v2
actions:
  - bulk_read
  - export_aggregate
  - export_detail
  - share_external
default:
  unknown_label: needs_review
  missing_purpose: deny_new_export
  unapproved_recipient: deny
  missing_assignment: deny
  stale_authorization: revalidate
report_contracts:
  ASSIGNED_ORDER_RECONCILIATION:
    purpose: case_reconciliation
    authorized_roles:
      - assigned_reconciliation_operator
    row_scope:
      tenant: trusted_identity
      case: trusted_workflow
    allowed_fields:
      - order_ref
      - status
      - approved_amount
      - updated_at
    forbid_fields:
      - recipient_phone
      - delivery_address
      - free_text_note
    budget_ref: reviewed_case_budget
    requires_recipient_approval: true
    lifecycle_ref: short_lived_case_export
  REGION_DELIVERY_AGGREGATE:
    purpose: approved_delivery_reporting
    authorized_roles:
      - operations_analyst
    allowed_fields:
      - region_code
      - report_period
      - total_count
      - late_count
    require_small_group_risk_review: true
    budget_ref: aggregated_reporting_budget
    lifecycle_ref: aggregate_report_lifecycle
controls:
  volume:
    enforce_request_limit: true
    enforce_cumulative_budget: true
    enforce_streaming_actual_usage: true
    reserve_budget_atomically: true
  distribution:
    reauthorize_download: true
    limit_download_window: true
  evidence:
    log_metadata_only: true
    preserve_approval_and_policy_version: true
  fail_handling:
    never_publish_partial_sensitive_export: true
    clean_temp_files: true
    reconcile_budget_reservations: true
~~~

Cần tách **request limit** và **cumulative budget**. Các mức thật (số rows, bytes, kỳ) phải lấy từ chính sách nghiệp vụ đã duyệt, không mặc định giá trị trong bài học. Nếu tác vụ cần dữ liệu vượt ngưỡng, chuyển review thay vì bắt người dùng chia nhỏ để vượt quota.

## 23. Giả mã: Tạo export có quota và scope bất biến

~~~text
function requestBulkExport(actorToken, reportType, requestedFilters, recipientRef):
    actor = authenticateFromTrustedIdentity(actorToken)
    report = loadApprovedReportContract(reportType)

    if actor is invalid or report is missing:
        return safeDeny()

    purpose = resolveApprovedPurposeFromWorkflow(actor, report)
    recipient = resolveApprovedRecipient(recipientRef, purpose)
    scope = deriveAuthorizedScope(actor, report, requestedFilters)
    labels = loadApprovedLabels(report.sources, report.schemaVersion)

    policy = evaluateBulkPolicy(
        actor, "export_detail", purpose, recipient, scope, labels
    )

    if policy is DENY or policy is INDETERMINATE:
        auditMetadataOnly(actor, reportType, policy)
        return safeDeny()

    if policy is REVIEW_REQUIRED:
        return createApprovalRequestWithoutRawData(actor, report, scope)

    estimate = estimateRowsAndBytes(scope, report.allowedFields)

    reservation = quotaLedger.reserveAtomically(
        actor, purpose, scope.caseRef, recipient, estimate, policy
    )
    if reservation is rejected:
        return safeBudgetExceededResponse()

    return createJobWithImmutableScopeAndReservation(
        actor, report, scope, recipient, purpose, reservation
    )

function executeBulkExport(jobRef):
    job = loadAuthorizedJob(jobRef)

    try:
        revalidateActorPurposeLabelsAndRecipient(job)
        fields = intersect(
            job.reportAllowedFields,
            job.approvedRecipientFields,
            fieldsNecessaryFor(job.purpose)
        )

        stream = queryAuthorizedRows(job.immutableScope, fields)

        for row in stream:
            enforceActualRowByteAndSensitivityLimits(job, row)
            writeApprovedProjectionToPrivateTempFile(job, row)
            quotaLedger.recordActualUsage(job, row)

        validateFinalFileSchemaContentAndMetadata(job)
        revalidatePermissionBeforePublish(job)
        publishPrivateFileWithLifecycle(job)
        quotaLedger.commit(job.reservation)
        markReadyWithMetadataOnly(job)

    catch error:
        quarantineOrDeleteUnpublishedArtifacts(job)
        quotaLedger.reconcileFailedJob(job.reservation)
        auditErrorCategoryWithoutRawRows(job, error)
        return SAFE_FAILURE

    finally:
        cleanTransientFilesAndBuffers(job)

function downloadJob(actor, jobRef):
    authenticateActor(actor)
    validateRecipientAndCurrentPolicy(actor, jobRef)
    validateJobReadyNotExpiredOrRevoked(jobRef)
    enforceDownloadBudgetAndAudit(actor, jobRef)
    return controlledDownload(jobRef)

# Giả mã thiết kế: yêu cầu triển khai giao dịch quota,
# cleanup khi crash, concurrency, timeouts, streaming,
# nhất quán policy và kiểm thử môi trường thực.
~~~

### 23.1. Một lưu ý về commit quota

Nếu file đã phát ra ngoài rồi worker crash trước khi commit, hệ thống có thể **đếm thiếu** lượng dữ liệu đã lộ. Nếu commit quá sớm và không release khi thất bại, quota có thể bị khóa. Cần chọn ranh giới tính **reserved/consumed/published/downloaded** và quy trình reconcile nhất quán, ghi rõ phạm vi đo.

### 23.2. Không biến quota service thành điểm thất bại mở quyền

Khi không truy cập được quota ledger, hệ thống không nên tự phát file nhạy cảm không giới hạn. Cần chế độ dự phòng đã được phê duyệt theo mức rủi ro và sự thiết yếu của chức năng, đồng thời tránh để quota lỗi làm mất quyền truy cập hợp lệ trong tình huống cần xử lý khẩn cấp theo quy trình.

## 24. Phát hiện bulk export bất thường

Một cơ chế phát hiện có thể kết hợp **sự kiện truy cập** và **ngữ cảnh đã được phép**.

| Tín hiệu | Có thể chỉ ra | Không đủ để kết luận |
| --- | --- | --- |
| Nhiều trang liên tục | Thu thập toàn tập qua API | Có thể là công việc hợp lệ |
| Bytes/rows tăng đột ngột | Export lớn vượt thói quen | Báo cáo cuối kỳ có thể chính đáng |
| Truy vấn nhiều vùng/tenant | Độ phủ tăng bất thường | Một dịch vụ đa tenant được phép |
| Nhiều job gần nhau | Chia nhỏ để tránh hạn mức | Cũng có thể do retry hợp lệ |
| Nhiều actor cùng recipient | Phối hợp trích xuất | Nhiều nhóm cùng làm nhiệm vụ |
| Tải file liên tục | Phân phối ra nhiều bản sao | Kiểm thử/tải lỗi có thể lặp |
| Export ngoài giờ nhiệm vụ | Tác vụ bất thường | Có ca trực hoặc hệ thống chạy lịch |
| Trường raw nhạy cảm xuất tăng | Mở rộng phạm vi dữ liệu | Có thể là quyết định có thẩm quyền |
| Tắt/đổi logger/PEP | Nguy cơ bypass kiểm soát | Cần xác minh lịch triển khai |
| Quyền mới rồi xuất lớn | Rủi ro abuse hoặc cấu hình sai | Có thể là migration được duyệt |

**Detection không thay thế authorization.** Không nên chỉ phát cảnh báo sau khi hàng triệu bản ghi đã được xuất. Cần **kiểm soát chặn tại điểm xuất**, kết hợp phát hiện, xem xét và xử lý sự kiện.

### 24.1. Phản ứng với bất thường

Các phản ứng tùy rủi ro: yêu cầu xác minh lại, tạm hoãn job, giảm phạm vi, tăng review, giới hạn người nhận, thu hồi quyền download còn hiệu lực hoặc mở điều tra có thẩm quyền. Không tự xóa bản ghi nguồn để ứng phó export bất thường.

## 25. Kiểm thử end-to-end và tình huống bypass

| Test case | Kết quả mong đợi |
| --- | --- |
| User có read_one nhưng không có bulk_read | Không gom dữ liệu hàng loạt chỉ nhờ lặp danh sách |
| User có quyền trong tenant A | Không export bản ghi tenant B qua đổi filter |
| API giới hạn 100 rows/request | Budget tổng phát hiện 200 requests cùng nhiệm vụ |
| Hai job đồng thời chiếm quota cuối | Atomic reservation ngăn vượt hạn mức |
| Job ước tính 500 rows nhưng thực tế 5.000 | Actual streaming limit dừng, không phát file sai phạm |
| GraphQL nested query trả nhiều nodes | Field-level/complexity/budget được thực thi |
| Thêm cột mới vào nguồn | Export không tự thêm field ngoài allowlist |
| Đổi field sensitivity từ Internal sang Restricted | Job chưa phát hành được revalidate |
| Worker chạy khi actor đã mất assignment | Không tạo hoặc phát file ngoài quyền |
| Report aggregate có nhóm rất nhỏ | Cần risk review, không mặc định anonymous |
| CSV có chuỗi formula-like | Kiểm tra nội dung an toàn trong ứng dụng đích |
| XLSX có hidden sheet/metadata | File kết quả không chứa nội dung ngoài contract |
| PDF che bằng overlay | Bản phát hành được kiểm chứng text layer/metadata |
| User B đoán jobRef của user A | Download PEP từ chối |
| Signed URL bị chuyển tiếp | Không mở rộng quyền ngoài mô hình phân phối được duyệt |
| Retry sinh hai file | Idempotency và cleanup tránh orphan |
| Worker crash khi tạo file | Không để raw temp file bị public/giữ vô hạn |
| Queue hoặc log lỗi | Không chứa raw rows và thông tin cá nhân thừa |
| Scheduled job với recipient đã nghỉ | Không tự gửi file tới người không còn được phép |
| Restore backup | Export expired/revoked không được phục vụ lại |
| QA cần test export | Dùng synthetic data, không tự copy production |
| Actor hợp lệ thực hiện export lớn có duyệt | Workflow tiếp tục hoạt động đúng scope và retention |

### 25.1. Given–When–Then cho quota và quyền

~~~text
Given:
  - actor chỉ có quyền xử lý đơn trong tenant A
  - reportType chỉ cho phép status, amount và updatedAt
  - policy có budget tổng theo case
When:
  - actor gọi API export rồi cố tăng scope/field
Then:
  - server lấy tenant và assignment từ nguồn đáng tin
  - chỉ đọc field và row thuộc contract
  - không đưa điện thoại/địa chỉ vào temp, file, log hay event
  - budget tính cả job đang chờ và job hoàn tất

Given:
  - actor gọi GET /orders?page=... nhiều lần
  - mỗi trang có 100 kết quả và tất cả thuộc cùng nhiệm vụ
When:
  - tổng access vượt hạn đã duyệt
Then:
  - hệ thống áp chính sách giới hạn tích lũy/review
  - không chỉ dựa vào page size và rate-limit mỗi phút
  - audit ghi metadata và reason code, không raw rows

Given:
  - job được duyệt trước khi actor mất assignment
When:
  - worker sắp phát file hoặc actor yêu cầu download
Then:
  - quyền/purpose/recipient được đánh giá lại theo policy
  - file không được phát hành nếu điều kiện đã hết
  - temp artifacts và quota được reconcile

Given:
  - một job vượt actual output limit khi streaming
When:
  - worker nhận thêm row ngoài hạn mức
Then:
  - job dừng với trạng thái thất bại an toàn
  - file không hợp lệ không được đánh dấu READY
  - log và DLQ không chứa raw rows
~~~

Kiểm thử phải đi qua **API → PDP/PEP → quota ledger → worker → storage → download**, gồm race conditions, retry, lỗi mạng, nhiều process và thay đổi policy. Test unit của hàm compare quota chưa đủ chứng minh hệ thống ngăn xuất hàng loạt.

## 26. Ví dụ thực hành: Xuất đơn hàng từ nền tảng giao vận

Một hệ thống có bảng dữ liệu:

~~~text
orders(
  order_ref,
  tenant_id,
  customer_ref,
  recipient_name,
  recipient_phone,
  delivery_address,
  region_code,
  status,
  amount,
  free_text_note,
  created_at,
  updated_at
)
~~~

Mỗi nhân viên hỗ trợ được quyền xem đơn hàng được giao. Ứng dụng có **GET /orders** trả từng trang 100 dòng và một nút **Export CSV**. Service nhận một tham số tenantId, query dùng SELECT * và job gửi file qua email.

Hiện trạng:

1. Actor có role Support đọc được mọi đơn của tenant được chọn, không kiểm tra assignment.
2. Endpoint giới hạn 100 rows/request, nhưng có thể lấy hàng trăm trang.
3. Nút Export chỉ bị ẩn ở UI; API POST /exports không có quyền export riêng.
4. Client có thể chọn mọi cột trong request.
5. Mỗi job có tối đa 5.000 rows nhưng không có tổng budget theo tuần/vụ việc.
6. Quota được ghi sau khi job xong nên hai job song song vượt giới hạn.
7. CSV chứa tên, số điện thoại, địa chỉ và free text dù mục đích chỉ đối soát trạng thái.
8. File gửi tự động vào email nhóm lớn và được lưu vô thời hạn.
9. Error logger ghi các rows đầu tiên khi serialize lỗi.
10. QA lấy file sản xuất để test XLSX import; backup có bản xuất đã hết hạn.

Mục đích được owner xác nhận:

- **Đối soát các đơn đang khiếu nại**, theo danh sách vụ việc được giao.
- **Xem tỷ lệ giao chậm theo khu vực** ở dạng tổng hợp.
- Cung cấp đúng chứng từ cho yêu cầu riêng đã được xác minh, với quy trình phê duyệt tương ứng.

### 26.1. Phân loại vấn đề

| Sai lệch | Lỗ hổng | Biện pháp |
| --- | --- | --- |
| Role Support đọc mọi đơn tenant | Row authorization thiếu | Kiểm tra case assignment và tenant |
| Lấy mọi trang API | Cumulative access thiếu | Budget theo actor/case/time và detection |
| Chỉ ẩn nút export | PEP thiếu ở backend | Action export riêng tại API/worker |
| Client tự chọn fields | Field allowlist thiếu | Server-side report contract |
| 5.000 rows/job nhưng job vô hạn | Giới hạn cục bộ | Tổng quota theo job/actor/case |
| Quota cập nhật sau khi chạy | Race condition | Reservation nguyên tử và commit/reconcile |
| CSV chứa raw contacts | Data minimization sai | Projection/aggregation theo purpose |
| Email nhóm và lưu vô hạn | Recipient/lifecycle sai | Người nhận được duyệt, download có hạn |
| Logger ghi raw rows | Observability leak | Metadata-only logs, xử lý bản log đã phát |
| QA copy production | Nonproduction risk | Synthetic fixtures, bảo vệ dữ liệu test |
| Backup giữ file expired | Retention drift | Lifecycle và kiểm tra sau restore |

### 26.2. Hai đường xử lý phù hợp

**Luồng A — Báo cáo giao trễ theo khu vực**

- Consumer nhận **region_code, reporting_period, order_count, late_count**.
- Tính toán số liệu theo phạm vi được duyệt, đánh giá nhóm quá nhỏ khi cần.
- Ưu tiên dashboard; chỉ export aggregate khi thật sự cần file.
- Không truyền tên, số liên hệ, địa chỉ chi tiết hoặc ghi chú đơn.

**Luồng B — Đối soát vụ việc được giao**

- Tập rows đến từ **caseRef** đã được server xác nhận, không phải tenantId tùy ý.
- Fields chỉ gồm **order_ref, status, approved_amount, updated_at** theo nhiệm vụ.
- Actor cần có action **export_detail**, quyền trên case và budget còn hiệu lực.
- Nếu cần chứng từ nguyên gốc, tạo một yêu cầu riêng, review nhãn và điều kiện lưu.
- Tệp có lifecycle, recipient, audit và download authorization rõ ràng.

### 26.3. Export contract ví dụ

~~~json
{
  "reportType": "ASSIGNED_ORDER_RECONCILIATION",
  "caseRef": "CASE-DEMO-023",
  "format": "CSV",
  "requestedPeriodRef": "PERIOD-DEMO-01",
  "recipientRef": "ASSIGNED-TEAM-DEMO"
}
~~~

Server xác minh **caseRef, purpose và người nhận**; không lấy danh sách fields tùy ý từ request. Nếu client yêu cầu vượt hạn mức, trả trạng thái cần review hoặc yêu cầu scope hẹp hơn thay vì cho chia thành nhiều job để vượt quota.

### 26.4. Lộ trình chuyển đổi

1. Kiểm kê mọi đường bulk: API phân trang, CSV, BI, batch, scheduled jobs, email, database console.
2. Ghi các nhãn/category của dataset, mục đích và người nhận hiện tại.
3. Định nghĩa action **read_record, bulk_read, export_aggregate, export_detail, export_raw_sensitive**.
4. Ràng buộc row scope theo tenant và case assignment từ server.
5. Xây field allowlist theo reportType, loại SELECT * và serializer chung.
6. Tạo quota ledger với reservation theo actor/case/purpose, không chỉ per-job.
7. Thêm review cho export ngoài ngưỡng hoặc đòi raw sensitive fields.
8. Tạo worker revalidate policy trước đọc/publish, giới hạn actual volume.
9. Phát hành file trong vùng private, download theo quyền và thời gian ngắn thích hợp.
10. Sửa logger, DLQ, temp cleanup và kiểm kê orphan files.
11. Dùng synthetic datasets cho test và đối soát dữ liệu lịch sử/backup theo policy.
12. Kiểm thử phân trang, phối hợp nhiều job, cross-tenant, quyền thu hồi, file ẩn, retry, restore.
13. Đo giảm **dữ liệu thực sự truy xuất và số bản sao**, không chỉ giảm số lần bấm Download.

### 26.5. Tiêu chí nghiệm thu

- Actor không truy cập/xuất các bản ghi ngoài đúng nhiệm vụ.
- Quota áp dụng cả theo request, theo job và tích lũy theo case/đơn vị thời gian.
- Worker không tự lấy thêm trường do thay đổi schema nguồn.
- File không chứa dữ liệu gốc ngoài purpose được duyệt.
- Job vượt hạn hoặc mất quyền không phát file.
- Download endpoint từ chối actor/recipient không hợp lệ.
- Không có raw rows trong log, trace, queue, temp artifacts không quản lý.
- Retention/xóa có owner và xử lý các bản sao tại hệ thống nguồn và nơi nhận.
- Các nhiệm vụ bulk hợp lệ được xử lý qua luồng có phê duyệt và giám sát rõ.
- Evidence gồm policy version, số lượng đã cấp/tiêu thụ, scope, recipient và kết quả test — không chép dữ liệu khách thật vào ticket.

### 26.6. Câu hỏi tự kiểm tra

1. Tại sao quyền xem một record không đồng nghĩa với quyền export hàng loạt?
2. Phân trang 100 dòng có thể bị lợi dụng để gom toàn dataset như thế nào?
3. Khác biệt giữa per-request quota và cumulative budget?
4. Vì sao phải reserve quota trước job và reconcile sau lỗi?
5. Khi actor bị thu hồi quyền trong lúc job chạy, cần kiểm tra lại ở những điểm nào?
6. Khi nào báo cáo aggregate vẫn có nguy cơ tái nhận diện?
7. Vì sao signed URL hết hạn không thể thu hồi bản file đã tải?
8. Khác biệt giữa tổng rows đã phát và số lượt download?
9. Làm sao kiểm soát bulk qua BI/DB console nếu ứng dụng đã chặn nút export?
10. Vì sao kiểm thử file cuối có ý nghĩa hơn test UI ẩn một cột?
11. Khi nào một bulk export hợp lệ cần quy trình phê duyệt riêng?
12. Sau restore backup, làm gì để không phát lại file quá hạn?

## 27. Checklist triển khai

- **Identity:** Actor/service đã xác thực từ nguồn tin cậy.
- **Purpose:** Có mục đích cụ thể và nhu cầu bulk được owner xác minh.
- **Actions:** Quyền bulk/export/share tách khỏi read đơn lẻ.
- **Labels:** Đã đánh giá category, classification, lineage và trạng thái conflict.
- **Row scope:** Tenant, record relationship, case, kỳ báo cáo ràng buộc ở server.
- **Fields:** Có report contract allowlist, không SELECT *.
- **Precision:** Đã cân nhắc aggregate, coarsening, masking hoặc chỉ trạng thái.
- **Quota:** Có per-request, cumulative, concurrent jobs, window, case và recipient nếu cần.
- **Atomicity:** Reservation/commit/release và reconcile khi crash/retry.
- **Approvals:** Xuất vượt ngưỡng hoặc nhạy cảm có workflow có thẩm quyền.
- **Worker:** Revalidate quyền, policy version, labels và người nhận trước publish.
- **Streaming:** Actual rows/bytes được kiểm tra trong quá trình tạo kết quả.
- **Output:** File cuối không có cột, sheet, layer, metadata hoặc object thừa.
- **Storage:** File tạm và kết quả private, có lifecycle, cleanup cả đường lỗi.
- **Download:** Người tải, jobRef, trạng thái, thời hạn và quyền được kiểm tra.
- **Monitoring:** Có tín hiệu tích lũy nhiều trang/job, không chỉ rate limit.
- **Observability:** Không log raw rows hoặc danh sách ID cá nhân ngoài nhu cầu.
- **Nonproduction:** Dùng dữ liệu giả thay snapshot sản xuất.
- **Retention:** Cache, backup, DLQ, exported files và đối tác có vòng đời riêng.
- **Testing:** Có test bypass, cross-tenant, concurrency, retry, revoke, restore.
- **Evidence:** Có phạm vi đo, policy version, lý do, quyết định và kết quả reverify.

## 28. Tổng kết

**Giới hạn bulk export** là mở rộng nguyên tắc tối thiểu hóa từ **một lần xem** sang **tổng lượng dữ liệu mà một actor hoặc dịch vụ có thể thu thập và đưa ra ngoài trong một nhiệm vụ**. Cơ chế chặt chẽ không chỉ đặt page size hay che nút Download, mà kiểm soát **quyền bulk riêng, row/field scope, purpose, người nhận, quota tích lũy, phê duyệt, giới hạn actual output và toàn bộ vòng đời file/bản sao**.

Một quy trình đáng tin cậy là **đánh giá nhu cầu → ưu tiên báo cáo ít dữ liệu → phân quyền theo nhãn và nhiệm vụ → ràng buộc scope → reserve budget → worker revalidate → export đúng projection và giới hạn → kiểm tra đầu ra → phân phối có quyền → audit metadata, dọn file và kiểm chứng retention/xóa**.

Đích đến không phải cấm mọi tác vụ xuất lớn, mà là bảo đảm **mỗi bulk export hợp lệ, đúng người nhận, đúng lượng dữ liệu, đúng thời gian và có bằng chứng kiểm soát**, đồng thời ngăn việc gom dữ liệu ngoài mục đích thông qua phân trang, nhiều job, đường truy cập vòng hoặc các bản sao bị bỏ quên.


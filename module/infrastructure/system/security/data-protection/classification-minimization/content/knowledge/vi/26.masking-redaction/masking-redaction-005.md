# Export redaction — Loại bỏ dữ liệu nhạy cảm an toàn trước khi xuất tệp

## 1. Export redaction là gì?

**Export redaction** là quy trình **loại bỏ, che hoặc biến đổi nội dung nhạy cảm trong bản xuất dữ liệu** để người nhận chỉ có thể tiếp cận những gì thật sự cần và được phép theo mục đích. Đầu ra có thể là CSV, XLSX, PDF, DOCX, JSON, XML, Parquet, hình ảnh, ZIP, báo cáo BI hoặc một bộ tệp tạo bởi batch job.

Trong chương **Masking và redaction** của module `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION`, export redaction gắn trực tiếp với **classification, minimization, purpose limitation, access control, retention, deletion và bảo vệ bản sao**. Một thao tác “Download report” có thể tạo nhiều bản sao hơn việc người dùng chỉ xem dữ liệu trên màn hình: file nằm ở object storage, thư mục tải xuống, email, trình duyệt, công cụ spreadsheet, dịch vụ quét virus, provider chia sẻ và thiết bị người nhận.

Ví dụ một nhân viên cần gửi báo cáo doanh thu theo tháng cho đối tác đã được duyệt. Bảng nguồn có:

~~~text
orders(
    tenant_id, order_id, customer_id, full_name, email, phone,
    delivery_address, order_total, payment_reference,
    negotiated_discount, completed_at
)
~~~

Đối tác có thể chỉ cần `report_month`, `region_group`, `order_count` và `total_revenue`. Giải pháp tốt là **tạo file từ dataset đã được giảm trường/tổng hợp**, thay vì xuất toàn bộ bảng rồi che email bằng màu trắng.

### Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **redaction thực sự**, masking, field omission, aggregation, encryption, watermark và ẩn trên giao diện.
2. Xây dựng ma trận **actor × row scope × field scope × purpose × recipient × export format**.
3. Nhận diện dữ liệu ẩn hoặc bản gốc có thể nằm trong CSV/XLSX, PDF/DOCX, hình ảnh và tệp nén.
4. Thiết kế export pipeline mà dữ liệu được giảm tối đa **trước khi materialize file**, kiểm tra hậu xử lý trước khi phát hành.
5. Áp chính sách redaction cho dữ liệu có cấu trúc và phi cấu trúc, kể cả OCR, attachment và metadata.
6. Thiết kế queue, staging, download link, watermark, audit và retention của file xuất.
7. Xử lý export với legal hold, hồ sơ cần giữ nguyên chứng cứ và yêu cầu xóa/hạn chế hợp lệ.
8. Viết policy YAML/giả mã/SQL và bài kiểm thử ngăn dữ liệu gốc lộ qua đường xuất khác.
9. Đánh giá false negative/false positive, rủi ro suy luận và tính chính xác của tài liệu sau redaction.

## 2. Bản xuất khác phản hồi API xem tại chỗ như thế nào?

API response filtering và export redaction cùng tuân nguyên tắc **chỉ tiết lộ phần được phép**, nhưng xuất file có thêm rủi ro:

| Khía cạnh | API xem dữ liệu | Export file |
|---|---|---|
| **Khối lượng** | Có thể chỉ một record/trang | Có thể hàng nghìn tới hàng triệu record |
| **Sao chép** | Response đi tới ứng dụng | File dễ được tải lại, gửi email, chia sẻ và lưu dài hạn |
| **Định dạng** | Thường JSON/HTML | CSV, XLSX, PDF, DOCX, ZIP, ảnh, Parquet… |
| **Nội dung ẩn** | Có thể nested JSON/headers | Sheet ẩn, comment, PDF text layer, attachment, metadata |
| **Thời gian tạo** | Có thể đồng bộ | Nhiều export chạy bất đồng bộ, quyền thay đổi lúc chờ |
| **Quyền** | `read` | `export` có thể là quyền riêng, cần approval |
| **Recipient** | Principal đang gọi | Người tải, người nhận file, email, đối tác hoặc bucket đích |
| **Retention** | Cache/response logs | Staging, signed URL, downloaded files, archive, vendor copies |
| **Kiểm chứng** | Schema contract | Phải kiểm tra cả **bytes/structure của artifact cuối cùng** |

**Được phép xem một record không mặc định được phép tải mọi record**. Một analyst được phép xem số liệu theo tenant không tự có quyền export raw PII ra CSV.

### 2.1. Ba cấp độ giảm dữ liệu trong export

1. **Không đưa vào:** chọn đúng record/cột ngay từ query hoặc nguồn dữ liệu.
2. **Biến đổi nếu cần:** masking, redaction, generalization hoặc aggregation theo mục đích.
3. **Xác minh artifact:** kiểm tra nội dung hiển thị **và** dữ liệu không hiển thị, metadata, tệp đính kèm, bản gốc còn trong bytes, sheet ẩn hoặc lớp tài liệu.

Ở cấp độ kỹ thuật, **đừng coi lớp số 3 là phương án thay thế cho hai cấp đầu**. Quét file xuất giúp phát hiện sai sót, nhưng không phải cách tốt nhất để làm sạch một nguồn đã chứa quá nhiều dữ liệu.

## 3. Phân biệt redaction, masking và các biện pháp hay bị nhầm

| Kỹ thuật | Đầu ra ví dụ | Mục đích | Điều không được suy ra |
|---|---|---|---|
| **Omission** | Không có cột `email` | Không truyền dữ liệu không cần | Source đã xóa dữ liệu email |
| **Aggregation** | Tổng đơn theo tháng/vùng | Không xuất record-level data | Aggregate đã ẩn danh tuyệt đối |
| **Generalization** | Nhóm tuổi 30–39 | Giảm độ chi tiết | Không thể nhận diện qua tổ hợp |
| **Masking một phần** | `***0321` | Cho phép nhận biết hạn chế | Giá trị không còn liên kết cá nhân |
| **Redaction toàn phần** | `[REDACTED]` hoặc bỏ vùng nhạy cảm | Loại nội dung nhạy cảm trong bản xuất | Tài liệu gốc không còn ở kho nguồn |
| **Pseudonymization** | `customer_ref: C-opaque` | Thay định danh trực tiếp bằng mã | Đã anonymous; không còn khả năng join |
| **Tokenization** | `contact_token` | Tách dữ liệu thật khỏi nơi nhận | Token không thể liên kết/tra ngược |
| **Encryption** | File đã mã hóa | Bảo vệ file trong lưu/truyền | Người nhận giải mã sẽ không thấy dữ liệu quá mức |
| **Watermark** | “Confidential — recipient X” | Răn đe/truy vết nguồn bản sao | Nội dung bị che, không thể copy hoặc chụp màn hình |
| **Ẩn dòng/cột/layer** | Hide Excel sheet hoặc che bằng hình chữ nhật | Thay đổi hiển thị | Nội dung gốc đã bị xóa khỏi file |

**Quy tắc cốt lõi:** *Redaction hiệu quả phải khiến nội dung không được phép không còn có thể phục hồi từ artifact phát hành bằng cách bình thường hoặc thông qua cấu trúc dữ liệu/bytes của file*. Một ô Excel được tô màu trùng màu chữ, một vùng PDF bị phủ hình đen, hoặc một ảnh được đặt shape che mặt **không phải bằng chứng đủ** về redaction.

### 3.1. Không coi redaction là xóa trong toàn hệ thống

Một bản PDF xuất ra có thể đã redacted đúng, nhưng bản nguồn, OCR text, cache, log và file staging vẫn tồn tại. Export redaction là **kiểm soát đầu ra**, không thay thế retention và deletion của dữ liệu gốc.

### 3.2. Masking không tương đương quyền chia sẻ

Nếu người nhận không cần số điện thoại, hãy **bỏ cột**. Trả `***0321` có thể vẫn làm tăng rủi ro suy luận khi file chứa tên, mã đơn hoặc thời điểm giao hàng. Việc chọn masking chỉ đúng nếu phần còn lại của giá trị phục vụ một tác vụ đã duyệt.

## 4. Business purpose trước, định dạng tệp sau

Trước khi thiết kế menu “Export”, cần xác định **câu hỏi nghiệp vụ** và **thông tin cần cung cấp**.

Ví dụ đối tác logistics cần xác nhận các chuyến hàng đã hoàn tất để đối soát:

| Thành phần | Quyết định minh họa |
|---|---|
| `purpose_id` | `delivery_reconciliation` |
| `requester` | Operations user được cấp quyền |
| `recipient` | Approved shipping provider |
| `row_scope` | Chỉ shipment của provider đó, tenant được phép, trong kỳ |
| `fields_required` | Shipment ref, trạng thái hoàn tất, mốc ngày, số lượng |
| `fields_not_required` | Email khách, địa chỉ cụ thể sau khi giao xong, giá chiết khấu |
| `time_scope` | Kỳ đối soát được duyệt |
| `format` | CSV/XLSX tối giản nếu đủ |
| `classification` | Cần đánh giá nhãn của kết quả |
| `delivery_method` | Kho tải file hạn quyền, không public link |
| `retention` | Theo hợp đồng đối soát và chính sách export |
| `owner/reviewer` | Data owner và người phê duyệt export |
| `downstream` | Provider và các bản sao theo thỏa thuận |

Không dùng “File mẫu của năm trước có sẵn 50 cột” làm lý do giữ các cột dư. Mỗi lần thêm field mới phải có nhu cầu và người nhận rõ.

### 4.1. Data necessity matrix cho một export

| Trường nguồn | Cần trong file? | Hành động |
|---|---|---|
| `shipment_ref` | Có để đối chiếu | Trả tham chiếu đã duyệt |
| `tenant_id` | Cần scope ở server | Chỉ xuất nếu contract yêu cầu |
| `provider_id` | Dùng đối chiếu phân công | Có thể không xuất nếu file riêng cho từng provider |
| `delivered_date` | Có | Chuyển sang mức ngày/kỳ được phép |
| `customer_email` | Không | Omit |
| `customer_phone` | Không | Omit |
| `delivery_address` | Không cho đối soát thông thường | Omit; ngoại lệ có case và quyền riêng |
| `negotiated_discount` | Không | Omit |
| `payment_secret` | Không bao giờ cho báo cáo này | Omit, không nạp vào export pipeline |
| `internal_note` | Không | Omit |

**Không có một file export “dùng cho mọi đối tác”.** Dữ liệu được phép cho đội tài chính có thể khác dữ liệu cần của hãng vận chuyển, support hoặc auditor.

## 5. Mô hình quyết định: actor, action, record, field, purpose và recipient

### 5.1. Điều kiện quyền trước khi xuất

~~~text
export_allowed =
    authenticated_actor
    AND authorized_export_action
    AND approved_purpose
    AND recipient_is_approved
    AND rows_are_within_actor_and_recipient_scope
    AND fields_are_minimal_and_approved
    AND classification_controls_satisfied
    AND destination_and_retention_are_approved
~~~

Đây là mô hình khái niệm; thực tế cần có hệ thống quyền, membership và policy registry đáng tin. Không lấy `tenant_id`, role, purpose hoặc `recipient_id` do client tự khai làm bằng chứng cấp quyền.

### 5.2. Phân biệt các hành động

| Hành động | Ví dụ | Chính sách |
|---|---|---|
| `view_masked_contact` | Support xem bốn số cuối | Bị giới hạn theo ticket |
| `view_full_contact` | Nhân viên giao đúng shipment | Hạn actor/purpose/thời gian |
| `export_aggregates` | Finance tải tổng hợp | Tổng hợp, hạn nhóm nhỏ và người nhận |
| `export_scoped_records` | Đối tác đối soát shipment được phân | Field/row allowlist và export approval |
| `export_evidence` | Điều tra lấy chứng cứ có scope | Case approval và integrity |
| `share_export_externally` | Gửi file sang tổ chức khác | Recipient/contract, retention, onward transfer |

Quyền `read` của API không tự mở `export_raw`. Một role quản trị hạ tầng không mặc định được xuất mọi hồ sơ khách hàng.

### 5.3. So sánh view và export theo cùng record

~~~text
Support:
  UI: xem trạng thái + contact masked cho ticket được giao
  Export: có thể chỉ xuất trạng thái và thống kê ticket, không xuất contact

Delivery provider:
  Trong thời gian giao: có thể cần địa chỉ liên hệ cho shipment được phân
  Báo cáo sau giao: chỉ cần reference, ngày giao và trạng thái đối soát

Finance:
  Report: tổng/doanh thu theo kỳ và tenant được duyệt
  Không mặc định: full customer profile, chat, địa chỉ
~~~

Quy tắc export nên được **định nghĩa riêng**, không chỉ tái sử dụng serializer của API nội bộ.

## 6. Threat model: các đường làm lộ dữ liệu sau export

| Rủi ro | Ví dụ | Kiểm soát |
|---|---|---|
| **Overexport** | `SELECT *` và toàn tenant | Scoped query + field allowlist |
| **Cross-tenant/BOLA** | User đổi export filter để lấy tenant khác | Authorization tại nguồn trước query |
| **Hidden content** | Excel hidden sheet vẫn có PII | Tạo workbook sạch, kiểm tra mọi part |
| **Visual-only PDF cover** | Phủ hình đen nhưng text layer còn | Redaction engine thực sự + kiểm tra PDF bytes |
| **Metadata leak** | File properties chứa tên người, comments, GPS | Strip/review metadata/attachments |
| **Embedded objects** | DOCX chứa file Excel chưa redacted | Enumerate và xử lý/loại bỏ embeds |
| **OCR layer** | Ảnh đã che nhưng searchable text còn | Xử lý cả ảnh và OCR/text layer |
| **Spreadsheet formula/external link** | Formula tham chiếu sheet ẩn hoặc URL dữ liệu | Values-only workbook, cấm external links |
| **CSV injection** | Cell bắt đầu bằng công thức được spreadsheet thực thi | Export encoding theo client/format |
| **ZIP path/traversal** | Tên file nguy hiểm khi giải nén | Safe archive generation và kiểm tra tên |
| **Async stale permission** | Quyền bị thu hồi khi job còn chạy | Recheck trước build và trước release |
| **Public signed URL** | Link quá dài hạn/chia sẻ tùy ý | Audience, TTL, auth gate, revocation |
| **Cache/backup staging** | Raw file tồn tại trên object store/queue | Raw-copy minimization, TTL, cleanup |
| **Small-group inference** | Báo cáo một khách ở vùng hẹp | Generalize, suppress, disclosure review |
| **Redaction false negative** | DLP bỏ sót secret trong chat | Multiple detectors + human review/withhold |
| **Bad redaction semantics** | Che dữ liệu làm sai báo cáo tài chính | Validation business meaning và evidence |
| **Version drift** | Template cũ tự thêm field mới | Strict contract tests và schema version |
| **Vendor onward transfer** | Bên nhận chuyển file tiếp | Recipient contract, governance và lifecycle |

Một tệp đã được mã hóa và có mật khẩu vẫn có thể là **overexport** nếu khi giải mã người nhận thấy dữ liệu ngoài mục đích.

## 7. Kiến trúc export redaction an toàn

~~~mermaid
flowchart TD
  A["Request export<br/>actor + purpose + recipient"] --> B["Authentication and export authorization"]
  B --> C{"Allowed request?"}
  C -->|"No"| X["Deny + safe audit metadata"]
  C -->|"Yes"| D["Trusted row scope<br/>time/tenant/assignment"]
  D --> E["Field allowlist + minimal source query"]
  E --> F["Transform<br/>aggregate/mask/redact"]
  F --> G["Generate artifact in restricted staging"]
  G --> H["Format-specific sanitation<br/>metadata/hidden/embeds"]
  H --> I["Output validation<br/>contract + DLP + integrity"]
  I --> J{"Verified and still authorized?"}
  J -->|"No"| K["Quarantine + cleanup + review"]
  J -->|"Yes"| L["Publish controlled download<br/>expiry + audience"]
  L --> M["Record lineage + retention<br/>delete copies on schedule"]
~~~

### 7.1. Ranh giới của từng lớp

1. **Request gate:** kiểm tra người yêu cầu, quyền export, mục đích, người nhận, khối lượng.
2. **Row/field minimization:** tính phạm vi dữ liệu được dùng ngay tại nguồn.
3. **Redaction transform:** giảm/biến đổi giá trị còn cần, tránh tạo raw file trung gian.
4. **Format-safe generation:** tạo tệp theo hợp đồng của định dạng; không phụ thuộc hình thức hiển thị.
5. **Validation:** kiểm tra field/payload, cấu trúc file, metadata và dữ liệu hidden.
6. **Release gate:** revalidate quyền, recipient, nhãn, deadline và trạng thái job.
7. **Lifecycle:** áp TTL, log tối thiểu, cleanup, tracking bản sao và xử lý yêu cầu downstream.

### 7.2. Tốt nhất: sinh artifact từ dữ liệu đã lọc

**Anti-pattern:**

~~~text
SELECT * FROM customers
  -> save raw-customers.xlsx
  -> hide PII columns
  -> return downloadable file
~~~

**Thiết kế tốt hơn:**

~~~text
authorized scoped query
  -> select only needed fields
  -> aggregate/mask as approved
  -> write new sanitized artifact
  -> validate every field/part
  -> issue controlled link
~~~

Việc bỏ ngay các field không cần giúp giảm rủi ro **raw data bị ghi vào staging/log trước khi redaction**.

## 8. Chính sách trường và kiểu biến đổi

### 8.1. Field-level decision matrix

| Decision | Khi nào | Ví dụ |
|---|---|---|
| **OMIT** | Không cần cho mục đích | Bỏ cột `customer_email` |
| **AGGREGATE** | Chỉ cần thống kê | Số đơn theo tháng |
| **GENERALIZE** | Chỉ cần nhóm | Ngày sinh → nhóm tuổi |
| **MASK** | Cần nhận diện hạn chế | Số liên hệ → suffix đã duyệt |
| **REDACT** | Có nội dung cần chia sẻ nhưng chứa phần cấm | Chat trích dẫn đã xử lý PII |
| **FULL** | Cần đúng giá trị và đủ quyền | Shipment address cho provider được giao |
| **WITHHOLD/REVIEW** | Không đủ chắc chắn hoặc không thể redaction an toàn | Attachment không OCR được |
| **DENY EXPORT** | Toàn yêu cầu không có căn cứ | User muốn toàn bộ hồ sơ ngoài scope |

Không nên tạo một hàm `maskEverything()` rồi coi nó giải quyết mọi use case. Một địa chỉ giao cần chính xác để giao hàng có thể không thể sử dụng khi mask; giải pháp là **kiểm tra quyền với đúng shipment và đúng giai đoạn**, không phải vừa mask vừa cho người nhận đoán.

### 8.2. Source classification và output classification

Nhãn của file xuất không chỉ phụ thuộc trường hiển thị:

- Mã tham chiếu có thể liên kết danh tính.
- Một aggregate của nhóm chỉ có một chủ thể có thể vẫn nhạy cảm.
- Một file tổng hợp từ nhiều nguồn có thể tạo hồ sơ rủi ro cao hơn.
- File có mật khẩu vẫn chứa cùng nội dung khi giải mã.
- Một hình ảnh/PDF redacted có thể còn metadata hoặc OCR layer.

Vì vậy **phải đánh giá nhãn output sau biến đổi**, không tự hạ xuống Public khi thấy đã bỏ email.

## 9. Structured export: SQL, CSV, JSON, XML, Parquet

### 9.1. SQL chọn đúng bản ghi và cột

Một ví dụ export đối soát shipment theo provider:

~~~sql
SELECT
    s.public_shipment_ref,
    CAST(s.delivered_at AS DATE) AS delivered_date,
    s.delivery_status
FROM shipments AS s
WHERE s.tenant_id = :trusted_tenant_id
  AND s.provider_id = :authenticated_provider_id
  AND s.delivery_status = 'DELIVERED'
  AND s.delivered_at >= :approved_period_start
  AND s.delivered_at < :approved_period_end
ORDER BY s.delivered_at, s.id;
~~~

`trusted_tenant_id` và `authenticated_provider_id` đến từ identity/contract đã được xác minh. Tùy DB, cú pháp chuyển kiểu và semantics timezone cần được xác định đúng. Nếu cần thêm nguồn quan hệ, các JOIN phải bảo toàn **tenant scope**, không làm tăng bản ghi/đối tượng ngoài quyền.

### 9.2. Không dùng SELECT * cho export

Khi schema thêm trường `identity_document_ref`, một ETL/export dùng `SELECT *` có thể đẩy dữ liệu nhạy cảm sang file dù không ai cập nhật báo cáo. Cần **allowlist field và schema contract test**; không cho client yêu cầu `fields=*` vượt quyền server.

### 9.3. CSV: cấu trúc tối giản nhưng nhiều rủi ro

CSV không có sheet ẩn như XLSX, nhưng có:

- Header/cột mới ngoài contract.
- Dữ liệu PII trong ô trông vô hại.
- Delimiter/quote/newline khiến dữ liệu bị phân tách sai.
- BOM/encoding, định dạng ngày, số và số 0 đầu có thể bị diễn giải sai.
- Formula injection khi mở bằng ứng dụng spreadsheet.
- Filename và metadata của phương thức phân phối.
- File raw cũ vẫn nằm trên staging/bucket.

**CSV không có “magic redaction”.** Cột không cần nên không được ghi vào file; nội dung cần redaction phải được xử lý trước khi serialize.

### 9.4. CSV formula injection

Nếu một ô dữ liệu do người dùng kiểm soát bắt đầu bằng các ký tự có thể bị spreadsheet diễn giải là công thức, người nhận file có thể đối mặt nguy cơ thực thi/nhập công thức khi mở. Cách xử lý phụ thuộc ứng dụng nhận, encoding và yêu cầu giữ nguyên dữ liệu. Một giải pháp là **đưa ra XLSX chỉ chứa giá trị text định kiểu rõ**, hoặc áp safe encoding có kiểm thử theo ứng dụng đích.

Không mặc định việc thêm một ký tự `'` luôn an toàn trên mọi phần mềm/import path. Nên kiểm thử các ký tự như `=`, `+`, `-`, `@`, tab/line break ở đầu field, và các biến thể separator/encoding. Đây là **output encoding problem** bên cạnh redaction, không nên dùng để che giấu dữ liệu trái quyền.

### 9.5. JSON/XML: field lồng nhau và thuộc tính

Ví dụ output không nên có:

~~~json
{
  "shipment": {
    "ref": "SHIP-TEST-42",
    "status": "DELIVERED",
    "recipient": {
      "email": "demo@example.invalid",
      "phone": "[SENSITIVE_CONTACT]"
    }
  }
}
~~~

Nếu hợp đồng không cần `recipient`, nên tạo:

~~~json
{
  "shipment": {
    "ref": "SHIP-TEST-42",
    "status": "DELIVERED"
  }
}
~~~

Filter ở root không đủ nếu dữ liệu nhạy cảm nằm trong `items[]`, `extensions`, nested map hoặc XML attributes. Với XML còn phải hạn chế parse/resolve external entities và kiểm tra namespaces/CDATA/embedded payload theo tình huống kỹ thuật.

### 9.6. Parquet/ORC/columnar data

Trong dataset columnar, bỏ một cột khỏi bảng hiển thị không có nghĩa file Parquet gốc đã bỏ cột đó. Metadata, statistics, dictionary pages, row groups và những data files cũ có thể vẫn chứa thông tin. Nên:

- Xuất **dataset mới chỉ gồm cột và dòng được phép**.
- Kiểm tra schema vật lý và metadata của file.
- Quản lý partition, manifest, snapshots và object versions cũ.
- Review min/max statistics hoặc metadata có thể làm lộ giá trị.
- Chỉ đưa artifact mới đã được xác minh tới destination.
- Không coi việc sửa catalog/view là đã xóa bytes thô trong object storage.

## 10. Spreadsheet export: XLSX là một gói dữ liệu, không chỉ một bảng đang mở

Một workbook có thể có nhiều vùng không hiện trên màn hình nhưng vẫn nằm trong file.

### 10.1. Những nơi có thể giữ dữ liệu nhạy cảm

| Nơi | Rủi ro | Biện pháp |
|---|---|---|
| **Hidden/very hidden worksheets** | Người nhận có thể khôi phục, phần mềm vẫn đọc | Không đưa worksheet vào output |
| **Hidden columns/rows** | Nội dung vẫn là cell data | Omit cell/column, không chỉ hide |
| **Cell comments/notes** | PII ở bình luận | Loại hoặc review toàn bộ |
| **Formulas** | Formula lưu link, giá trị hoặc tham chiếu dữ liệu nhạy cảm | Values-only khi hợp đồng cho phép; review formula |
| **Pivot cache** | Giữ bản dữ liệu nguồn dù bảng tổng hợp đã giảm | Tạo workbook sạch, không copy pivot cache gốc |
| **Named ranges/defined names** | Có thể tham chiếu vùng nhạy cảm | Remove/review |
| **External links/connections** | File có thể truy vấn nguồn khác hoặc lộ URL/token | Không giữ links/connections không cần |
| **Power Query/data model** | Có thể chứa nguồn, query và dữ liệu cache | Remove/rebuild theo contract |
| **Embedded objects/OLE** | File/ảnh/attachment chứa PII | Enumerate và xử lý từng object |
| **Document properties** | Author, organization, tên người, URL | Sanitize metadata |
| **Charts/sparklines** | Data caches hoặc labels chứa giá trị nhạy cảm | Rebuild chart từ dataset đã lọc |
| **Custom XML/macros** | Metadata hoặc code không mong muốn | Không copy file nguồn nguyên gói |
| **Shared strings** | Chứa text từ cell/parts liên quan | Viết workbook mới, kiểm tra package |

### 10.2. Cách tiếp cận an toàn hơn

**Tạo workbook mới** từ dataset đã được tối thiểu hóa. Chỉ thêm sheet, cell, chart và formatting cần cho người nhận. Nếu buộc phải sửa một workbook có sẵn, phải có công cụ **thật sự xóa dữ liệu khỏi cấu trúc tệp**, không chỉ thay đổi chế độ hiển thị, và kiểm tra mọi part trong package cuối.

Với báo cáo tổng hợp, có thể dùng một sheet chỉ gồm `report_month`, `region_group`, `orders_count` và `revenue_total`. Không đưa bảng raw khách hàng vào worksheet ẩn để chart vẫn hoạt động.

### 10.3. Formulas và tính đúng dữ liệu

Sau khi xóa cột hoặc chuyển sang values-only, công thức có thể bị thay đổi ý nghĩa hoặc mất khả năng tính toán. Phải xác minh các chỉ số, tài liệu giải thích và mục đích của file. Nếu người nhận cần công thức, nên xây lại công thức dựa trên **dữ liệu được phép**, không copy công thức tham chiếu vùng raw chưa redacted.

## 11. PDF export: redaction nhìn thấy khác redaction thật

PDF là định dạng dễ gây **ảo giác an toàn**: một vùng đen trên trang có thể chỉ là hình vẽ nằm phía trên text, trong khi nội dung gốc vẫn có thể bị select, search, copy, extract hoặc truy xuất từ file objects.

### 11.1. Một ví dụ nguy hiểm

~~~text
PDF page:
  "Customer email: demo@example.invalid"
  -> Thêm hình chữ nhật màu đen che email
  -> Khi xem: không thấy email
  -> Khi extract text/search/copy: email vẫn tồn tại
~~~

Đây là **visual masking**, chưa phải redaction đủ để phát hành.

### 11.2. Redaction đúng ở PDF cần làm gì?

Tùy file và công cụ:

1. Xác định nội dung cần xóa trên text, hình ảnh, vector drawing và metadata.
2. Đánh dấu vùng/nội dung theo công cụ hỗ trợ redaction thực sự.
3. **Áp dụng redaction** để loại bỏ hoặc thay thế nội dung underlying, không chỉ thêm overlay.
4. Xử lý annotations, comments, form fields, bookmarks, hyperlinks, metadata, attachments, OCR text layer và các object phụ có khả năng chứa dữ liệu.
5. Lưu file mới theo cơ chế không giữ revision/object cũ có thể truy xuất, phù hợp công cụ/định dạng.
6. Mở lại **artifact cuối cùng** bằng công cụ độc lập để kiểm tra text extraction, image layers, object structure và metadata.
7. Nếu không thể xác minh, **withhold** hoặc tạo PDF mới từ dữ liệu đã được lọc thay vì phát hành tệp chưa rõ an toàn.

**Tính đúng của bước 3–5 phụ thuộc engine và tùy chọn save**. Một thao tác `drawRectangle()`, `highlight()`, screenshot hoặc in lại bằng driver ngẫu nhiên **không tự được coi là redaction đáng tin**.

### 11.3. PDF có nhiều kiểu dữ liệu

| Kiểu PDF | Rủi ro | Cách tiếp cận |
|---|---|---|
| PDF text thông thường | Text có thể extract sau khi phủ đen | Redaction loại text object thực |
| Scanned PDF | Ảnh chứa thông tin, có/không có OCR | Redact raster và OCR layer tương ứng |
| PDF có form | Giá trị field vẫn trong AcroForm/XFA hoặc metadata | Sanitize fields/attachments |
| PDF có annotations | Comments/sticky notes chứa PII | Xóa/review annotation objects |
| PDF có embedded files | File phụ chưa redacted | Enumerate và xử lý hoặc bỏ |
| PDF có bookmarks/links | URL, tên, tham chiếu nhạy cảm | Sanitize outlines/actions |
| PDF nhiều revision | Nội dung cũ trong incremental updates | Rebuild/full-save và kiểm tra bytes |
| PDF đã ký số | Redaction làm thay đổi file và có thể mất tính hợp lệ chữ ký | Thiết kế bản công bố redacted riêng, giữ bản gốc hạn quyền |

### 11.4. Giữ bản chứng cứ gốc riêng với bản công bố

Nếu cần giữ tính toàn vẹn của hợp đồng đã ký hoặc chứng cứ, không chỉnh sửa rồi tự tuyên bố đó vẫn là bản gốc có giá trị. Có thể duy trì:

- **Original evidence:** kho hạn quyền, integrity và retention theo nghĩa vụ.
- **Redacted derivative:** bản công bố/trao đổi với trường được phép.
- **Lineage:** nguồn, rule version, người duyệt, cách redaction, verification.
- **Recipient restrictions:** bản redacted vẫn có thể chứa dữ liệu nhạy cảm còn lại.

Điều này khác với việc giữ vô hạn mọi bản raw staging; bản gốc chỉ nên giữ khi có căn cứ và quyền tương ứng.

## 12. DOCX, HTML và tài liệu cộng tác: nội dung có thể ẩn trong cấu trúc

Một tài liệu Word/DOCX có thể chứa:

- Track changes, deleted text và revision history.
- Comments, mention, author metadata.
- Hidden text, document properties và custom XML.
- Headers/footers, textbox, tables, footnotes/endnotes.
- Embedded spreadsheet/PDF/images/charts.
- Hyperlinks, external references và alt text.
- Mail-merge data sources hoặc template fields.

**Đổi màu chữ thành trắng hoặc xóa phần hiển thị trong Word chưa chứng minh mọi revision và embedded object đã sạch.**

### 12.1. Hướng triển khai

- Nếu nội dung do hệ thống tự tạo: **sinh DOCX/PDF mới từ sanitized source data**.
- Nếu nhận tài liệu người dùng: enumerate mọi phần và chạy redaction phù hợp định dạng.
- Loại/kiểm tra comments, tracked changes, hidden content và metadata.
- Review embedded objects và external references.
- Xác minh bằng parser/inspector độc lập trên file cuối.
- Đánh giá nhu cầu giữ tài liệu gốc hạn quyền riêng.

Với HTML export, ngoài body text còn có data attributes, hidden DOM, inline JSON/script, comments, source maps, URL parameters và embedded resources. Đừng coi CSS `display:none` là redaction.

## 13. Hình ảnh, scans, OCR và multimedia

### 13.1. Ảnh có dữ liệu nhạy cảm ngoài vùng nhìn thấy

- Ảnh căn cước, hóa đơn, phiếu giao hàng có tên/địa chỉ.
- Screenshot chứa token trong URL hoặc thanh địa chỉ.
- EXIF GPS, thiết bị và timestamp.
- Layered image/embedded thumbnails hoặc preview gốc.
- OCR/search index tách ra từ cùng ảnh.
- Tệp đính kèm hoặc video frame có chữ nhỏ khó phát hiện.

### 13.2. Không chỉ dùng blur và sticker

Blur/pixelation có thể để lộ thông tin qua hình dạng, ngữ cảnh hoặc khả năng phục hồi một phần tùy mức xử lý và dữ liệu. Sticker/shape có thể bị xóa nếu ảnh còn layers. Nếu cần redaction an toàn, nên **thay vùng pixel nhạy cảm trong raster output mới theo phương pháp được kiểm chứng**, loại metadata và bản layer/thumbnail gốc, rồi kiểm tra file phát hành.

Không thể bảo đảm một phép xử lý ảnh bất kỳ ngăn mọi suy luận, đặc biệt khi các yếu tố xung quanh như đồng phục, biển hiệu, timestamp hoặc địa điểm vẫn nhận diện người.

### 13.3. OCR và redaction phải đồng bộ

Nếu xóa chữ khỏi ảnh nhưng giữ OCR text trong PDF hoặc search index, dữ liệu vẫn có thể bị truy xuất. Ngược lại, xóa OCR text nhưng ảnh vẫn thấy tên người cũng không đủ. Quy trình phải xác minh **raster + OCR/text + metadata + embedded objects**.

### 13.4. Video/audio và transcription

File export có thể gồm video call hoặc ghi âm:

- Lời nói và subtitle/transcript chứa PII.
- Metadata và speaker labels.
- Video frames, bảng tên, màn hình chia sẻ và khuôn mặt.
- File captions hoặc waveform metadata.
- Preview/thumbnail tự sinh.

Redaction đa phương tiện cần review timeline/channels và xác minh đầu ra; không khẳng định đã xử lý toàn bộ chỉ vì xóa một đoạn transcript.

## 14. ZIP, bộ tệp và dữ liệu đính kèm: phải kiểm tra từng thành phần

Một export có thể trả về `report.zip` chứa nhiều loại file:

~~~text
shipment-report.zip
  /summary.csv
  /details.xlsx
  /attachments/receipt-1.pdf
  /attachments/image-2.png
  /manifest.json
~~~

Nếu `summary.csv` đã redacted nhưng `receipt-1.pdf` còn địa chỉ khách hàng, **cả ZIP export vẫn chưa an toàn**. Cần kiểm tra **mọi file trong archive**, kể cả metadata và danh sách tên file.

### 14.1. Chính sách cho bundle export

1. Xác định **manifest allowlist**: những file nào được đưa vào.
2. Mỗi loại file có **transformation và sanitizer thích hợp**.
3. Kiểm tra file name/path không chứa PII hoặc ký tự nguy hiểm.
4. Chỉ sử dụng entry paths an toàn; không tạo absolute path hoặc `../` traversal.
5. Chặn symlink hoặc các loại entry không được phép theo chính sách.
6. Giới hạn tổng số entry, kích thước, tỷ lệ nén và độ sâu ZIP lồng nhau để tránh tài nguyên bị tiêu thụ quá mức.
7. Không vô tình gói bản raw cạnh bản redacted.
8. Xác minh toàn bộ nội dung sau khi tạo ZIP, không chỉ từng file trước khi nén.
9. Áp nhãn, recipient, expiry, encryption và audit cho bundle như một artifact mới.

### 14.2. Khi một attachment không thể redaction

Nếu nội dung không giải mã được, được bảo vệ bằng mật khẩu chưa có thẩm quyền mở, hoặc engine không phân tích được object, hành động an toàn có thể là **loại attachment khỏi export** hoặc giữ job ở trạng thái `REVIEW_REQUIRED`. Không để pipeline “fallback copy nguyên file” khi redaction lỗi.

### 14.3. Tệp nén không làm mất nhãn nguồn

ZIP chỉ là container. Một bundle gồm các tài liệu Restricted phải được đánh giá classification dựa trên **nội dung thực và khả năng liên kết giữa các file**; không tự hạ nhãn vì tên file không có PII.

## 15. Redaction engine: deterministic rules, detector và human review

Có hai loại kiểm soát khác nhau:

- **Structured policy:** danh sách trường/đường dẫn được phép dựa trên hợp đồng dữ liệu. Đây là lớp có thể kiểm tra xác định và thường đáng tin hơn.
- **Content detection/redaction:** tìm PII/secret trong văn bản, ảnh, OCR hoặc tệp tài liệu. Lớp này thường có **false negative và false positive**, cần ngưỡng rủi ro và review.

### 15.1. Các kỹ thuật phát hiện

| Nguồn dữ liệu | Kỹ thuật khả thi | Điểm giới hạn |
|---|---|---|
| JSON/CSV có schema | Field-path allowlist, type validation | Field giá trị tự do vẫn có PII |
| Email/phone/ID định dạng | Pattern/regex + normalization | Chuỗi biến thể và dữ liệu khó nhận diện |
| Secret/token | Rule/known secret patterns, secret scanner | Không phát hiện mọi bí mật tự tạo |
| Free text | NER/ML và từ điển theo nghiệp vụ | Sai với ngữ cảnh, tên tiếng Việt, viết tắt |
| PDF text | Parser text + applied redaction | Text có thể là image hoặc embedded object |
| Scanned document | OCR + image region handling | OCR sai, chữ nhỏ, góc nghiêng |
| Screenshot | OCR/vision + region review | UI có thông tin ngoài text |
| XLSX | Package inspection + cell/formula scanner | Hidden caches, links, embedded parts |
| ZIP | Enumerate entries recursively theo limits | Không phân tích được file lạ/được mã hóa |
| Audio/video | Transcription/frame analysis và review | Không bảo đảm xử lý mọi kênh và frame |

### 15.2. Mô hình rủi ro của lỗi redaction

- **False negative:** thông tin nhạy cảm không bị phát hiện, nguy cơ tiết lộ.
- **False positive:** xóa nhầm dữ liệu cần cho đối soát, làm sai báo cáo hoặc chứng cứ.
- **Semantic leak:** không có số điện thoại/tên nhưng bối cảnh còn đủ để suy ra người.
- **Structural leak:** nội dung ẩn trong file package dù phần nhìn thấy đã sạch.
- **Version leak:** bản raw hoặc revision cũ vẫn được đính kèm/phục hồi.

Cần đo riêng **precision, recall và mức nghiêm trọng của false negative** trên tập kiểm thử được bảo vệ. Không tuyên bố detector hoặc LLM redaction “đảm bảo 100%” nếu không có phạm vi chứng minh phù hợp.

### 15.3. Quy trình khi confidence thấp

~~~text
if field_or_media_is_unclassified:
    withhold_and_request_review()

if scanner_cannot_parse_attachment:
    exclude_attachment_or_block_export()

if redaction_may_destroy_required_evidence:
    preserve_original_in_restricted_store()
    produce_separate_redacted_derivative_after_review()

if output_contains_prohibited_marker_or_unapproved_field:
    quarantine_and_do_not_publish()
~~~

Không bật `skip_on_error=true` cho dữ liệu nhạy cảm rồi coi export thành công. Trạng thái `REVIEW_REQUIRED` phải rõ người xử lý, lý do, SLA và phạm vi quyền, không biến hàng chờ thành kho raw data lưu lâu.

## 16. Pipeline xuất dữ liệu bất đồng bộ và kiểm tra lại quyền

Export lớn thường không hoàn thành trong một request; dữ liệu và quyền có thể thay đổi từ khi người dùng bấm nút đến khi file sẵn sàng.

### 16.1. State machine đề xuất

~~~text
REQUESTED
  -> AUTHORIZED
  -> QUEUED
  -> PREPARING_SCOPED_DATA
  -> REDACTING_AND_GENERATING
  -> SANITIZING_FORMAT
  -> VALIDATING_OUTPUT
  -> READY_FOR_RELEASE
  -> PUBLISHED
  -> DOWNLOADED
  -> EXPIRED_AND_DISPOSED_VERIFIED

Các nhánh khác:
  -> DENIED
  -> REVIEW_REQUIRED
  -> QUARANTINED
  -> FAILED_RETRYABLE
  -> FAILED_MANUAL
  -> CANCELLED
  -> EXPIRED_WITH_PENDING_CLEANUP
~~~

Không xem trạng thái `GENERATED` là có thể tải. File có thể cần kiểm tra lại metadata, field contract và quyền người nhận trước khi phát hành.

### 16.2. Câu hỏi “quyền tại thời điểm nào?”

Ví dụ:

~~~text
09:00: Agent A1 yêu cầu export hồ sơ ticket được phân công.
09:05: Ticket chuyển cho Agent A2, A1 bị thu hồi quyền.
09:08: Job hoàn tất file.
09:10: Agent A1 thử tải.
~~~

Nếu hệ thống chỉ kiểm tra quyền lúc 09:00, có thể cho A1 tải dữ liệu sau khi quyền đã bị thu hồi. Thiết kế nên:

- Revalidate **scope và quyền ở bước lấy dữ liệu**.
- Revalidate **recipient và quyền ở bước release/download**.
- Định nghĩa cách đối phó với thay đổi assignment trong lúc job chạy.
- Nếu cần snapshot tại thời điểm yêu cầu theo một nghiệp vụ đã duyệt, phải có policy/approval rõ, không mặc định.
- Hủy hoặc quarantine file không còn phù hợp; dọn bản staging.

### 16.3. Race condition và content revision

Nếu dữ liệu nguồn đổi trong lúc export, một số dòng có thể dùng policy cũ, một số dùng mới. Có thể:

- Dùng snapshot/transaction isolation phù hợp với nghiệp vụ.
- Ghi `source_snapshot_ref` và `policy_version`.
- Tính lại scope khi policy/assignment thay đổi.
- Đánh dấu job stale và yêu cầu chạy lại nếu không thể bảo đảm.
- Không dùng snapshot kỹ thuật để bỏ qua deletion/restriction decisions mới.

### 16.4. Idempotency và retry

Một job bị timeout có thể đã tạo file trên storage nhưng chưa ghi metadata. Retry không được tạo nhiều bản raw hoặc nhiều link tải vô hạn. Cần `export_job_id`, idempotency key có scope, manifest/checksum, cleanup orphan staging và chính sách không phát hành artifact chưa verified.

## 17. Pseudocode end-to-end cho export redaction

~~~text
function requestExport(request, principal):
    authenticate(principal)

    purpose = resolveApprovedPurpose(request.purposeId)
    recipient = resolveApprovedRecipient(request.recipientRef)
    authorization = authorizeExportAction(
        principal,
        resourceType=request.resourceType,
        requestedScope=request.filters,
        purpose=purpose,
        recipient=recipient
    )

    if authorization.denied:
        return safeDeniedResponse()

    contract = loadVersionedExportContract(
        request.exportType, request.format, recipient
    )
    if contract.missing_or_unapproved:
        return denyOrReview()

    job = createExportJob(
        requesterRef=principal.opaqueId,
        authorizedRowScope=authorization.scope,
        outputFieldContract=contract.fieldAllowlist,
        recipientRef=recipient.id,
        purposeId=purpose.id,
        policyVersion=contract.policyVersion,
        retentionRef=contract.retentionRef
    )

    enqueue(job.id)
    return minimalJobReceipt(job.id)


function runExportJob(jobId):
    job = loadJob(jobId)
    revalidateCurrentPolicyAndScope(job)

    sanitizedRows = queryOnlyApprovedRowsAndFields(
        scope=job.authorizedRowScope,
        projection=job.fieldAllowlist
    )

    transformed = applyApprovedTransformations(
        sanitizedRows,
        fieldPolicy=job.fieldPolicy,
        contentPolicy=job.redactionProfile
    )

    artifact = generateNewArtifact(
        format=job.format,
        data=transformed,
        destination=restrictedStaging,
        safeFilename=job.safeFilename
    )

    sanitizeFormatSpecificContent(
        artifact,
        removeHiddenParts=true,
        removeUnapprovedMetadata=true,
        removeEmbeddedRawData=true
    )

    result = validateFinalArtifact(
        artifact,
        contract=job.outputContract,
        scannerProfile=job.validationProfile
    )

    if not result.passed:
        quarantineAndRestrict(job, artifact)
        return "REVIEW_OR_RETRY"

    revalidateRecipientAndReleasePermission(job)

    publishControlledDownload(
        artifact,
        audience=job.approvedRecipient,
        expiry=job.approvedExpiry,
        accessPolicy=job.downloadPolicy
    )

    registerLineageAndRetention(job, artifact)
    scheduleCleanupOfStagingAndPublishedCopies(job)
    return "PUBLISHED"
~~~

Đây là **giả mã kiến trúc**, không phải SDK sản xuất. Việc revalidate phải có enforcement thật: không chỉ ghi metadata rồi bỏ qua trạng thái denied. Cũng không thể giả định dữ liệu được stream hoàn toàn mà không materialize tạm trong mọi định dạng; nếu có staging, phải bảo vệ và cleanup.

### 17.1. Không chuyển dữ liệu thô vào audit/error

Khi job fail, chỉ ghi `job_id`, `rule_version`, `source_ref`, `error_code`, `file_format` và trạng thái đủ điều tra. Không ghi dòng CSV, text PDF hoặc token vào log mặc định. Với vụ việc cần chứng cứ gốc, dùng evidence store hạn quyền, thời hạn và audit riêng.

### 17.2. Khi không thể tạo file an toàn

Hành vi đúng có thể là **không xuất**. Thiết kế fallback “trả file nguyên gốc nếu sanitize lỗi” là rủi ro bảo mật nghiêm trọng. Nếu nghiệp vụ đòi chứng cứ không thể cắt/che, hãy sử dụng **quy trình evidence export có quyền và phê duyệt riêng**.

## 18. Contract YAML cho export redaction

Một policy minh họa dành cho báo cáo đối soát đơn đã giao:

~~~yaml
export_policy:
  id: shipping-reconciliation-redacted
  version: 2026-11-30-v1
  owner: commerce-data-governance
  purpose:
    id: delivery_reconciliation
    approved_recipients:
      - assigned_shipping_provider
    use_for_new_purpose: requires_review
  request:
    action: shipment.export_scoped
    require_authenticated_actor: true
    require_export_permission: true
    require_recipient_approval: true
    bulk_limit_ref: policies/shipping-export-limits
  source:
    asset: commerce.shipments
    row_scope:
      tenant_isolation: required
      provider_assignment: active_or_approved_reconciliation_scope
      period: approved_range_only
    fields_for_processing:
      - public_shipment_ref
      - delivery_status
      - delivered_at
      - provider_id
      - tenant_id
    fields_must_not_be_transferred:
      - customer_name
      - customer_email
      - customer_phone
      - delivery_address
      - payment_secret
      - negotiated_discount
      - raw_support_chat
  transform:
    allowed_output_fields:
      - shipment_ref
      - delivered_date
      - delivery_status
    date_granularity: day
    redaction_profile: strict_no_customer_contact
    unknown_field_behavior: reject
    unparseable_attachment_behavior: withhold_and_review
  output:
    allowed_formats: [csv, xlsx]
    create_clean_artifact: true
    block_hidden_sheets_and_raw_pivot_caches: true
    block_external_links_and_macros: true
    metadata_profile: sanitized
    output_classification: requires_review
  validation:
    strict_field_allowlist: true
    inspect_actual_artifact: true
    scan_for_prohibited_fields_and_markers: true
    verify_nested_and_hidden_content: true
    fail_on_unverified_attachment: true
    business_metric_reconciliation: required
  publish:
    destination_ref: approved-export-store
    authenticated_download: true
    link_ttl_ref: policies/download-link-expiry
    reauthorize_on_download: true
    public_acl: prohibited
    raw_response_logging: prohibited
  lifecycle:
    staging_ttl_ref: policies/export-staging
    published_file_retention_ref: policies/shipping-report-export
    downstream_recipient_registry: required
    deletion_reconciliation: required
    restore_gate: reapply_current_policies
  governance:
    rule_version_in_manifest: required
    review_on:
      - source_schema_change
      - new_recipient
      - new_purpose
      - new_format
      - classification_change
      - redaction_profile_change
      - retention_change
~~~

Đây là **contract mô tả**, không phải cấu hình được PostgreSQL hay một dịch vụ cloud tự hiểu. Các `policies/...` chỉ là tham chiếu tới chính sách thực tế cần được định nghĩa, áp dụng và kiểm thử. `output_classification: requires_review` nghĩa chưa có kết luận hạ nhãn, không được mặc định công bố file cho người nhận rộng hơn.

### 18.1. Policy theo format

Mỗi loại file nên có profile riêng, ví dụ:

~~~yaml
format_profiles:
  csv:
    strict_headers: true
    formula_injection_encoding_review: required
    no_extra_columns: true
  xlsx:
    new_workbook_only: preferred
    remove_hidden_content: required
    remove_external_links_and_embeds: required
    inspect_package_parts: required
  pdf:
    applied_redaction_not_visual_overlay: required
    strip_unapproved_metadata: required
    check_text_and_image_layers: required
    verify_final_saved_bytes: required
  docx:
    track_changes_and_comments_review: required
    hidden_text_and_embeds_review: required
    export_from_sanitized_source: preferred
  json:
    recursive_schema_allowlist: required
    no_extra_properties: true
  zip:
    recursively_verify_all_entries: required
    reject_unparseable_sensitive_entries: true
    sanitize_paths: true
~~~

Đây là yêu cầu kiểm soát, không bảo đảm mọi thư viện đều thực hiện đúng. Trong triển khai thật, phải chọn công cụ phù hợp và xác minh kết quả cuối bằng parser độc lập.

## 19. Kiểm chứng tệp cuối: kiểm tra phần nhìn thấy và phần ẩn

Một quy trình redaction không kết thúc khi thư viện trả `success=true`. Cần xác minh artifact **sau khi đóng file, save, upload và chuẩn bị phát hành**.

### 19.1. Các lớp kiểm chứng

| Lớp | Cần xác minh | Ghi chú |
|---|---|---|
| **Request/contract** | Đúng purpose, recipient, row/field scope | Không suy từ role chung |
| **Business correctness** | Tổng số record/metric, định nghĩa báo cáo | Redaction không làm sai số liệu |
| **Schema/field-set** | Chỉ trường được duyệt | Có kiểm tra nested/hidden |
| **Content scan** | PII/secret markers và detector | Detector có false negative |
| **Format structure** | Cấu trúc XLSX/PDF/DOCX/ZIP, metadata, layers | Không chỉ nhìn preview |
| **Object metadata** | Filename, content-type, custom metadata, ACL | Có thể lộ qua storage headers |
| **File integrity** | Hash/size/manifest của artifact phát hành | Hash không chứng minh dữ liệu được phép |
| **Recipient access** | Đúng user/tenant/vendor, TTL và revoke | Recheck khi download |
| **Lifecycle** | Raw staging, cache, retry, versions, backup | Không đóng job trước cleanup phù hợp |

### 19.2. Test độc lập hơn công cụ tạo file

Một pipeline PDF có thể dùng thư viện A để redact và thư viện B để extract text/inspect PDF cuối. Một workbook được tạo bởi library X có thể được mở bằng parser khác để kiểm tra sheet, formula, external links và embedded parts.

Không có parser nào nhìn thấy **mọi cấu trúc trong mọi phiên bản định dạng**, nên cần giới hạn các file được chấp nhận, xử lý lỗi parse theo fail-closed và dùng human review cho high-risk exports.

### 19.3. Kiểm tra tệp sau upload

Nếu bộ nhớ hoặc storage SDK biến đổi object khi upload (compression, metadata, transcoding, zip packaging), cần kiểm tra checksum/manifest của **bytes thực sự sẽ được phát hành**, không chỉ file staging trước upload.

### 19.4. Negative testing với synthetic markers

Ví dụ thêm giá trị giả:

~~~text
SYNTHETIC_SECRET_MARKER_A7
demo@example.invalid
SYNTHETIC_CONTACT_0000321
SYNTHETIC_HIDDEN_SHEET_MARKER
SYNTHETIC_PDF_TEXT_LAYER_MARKER
SYNTHETIC_METADATA_MARKER
~~~

Sau export, cần xác minh marker không xuất hiện trong vùng hoặc part mà hợp đồng cấm, và những trường cần giữ vẫn có giá trị đúng. Những marker là **giả**, không dùng dữ liệu thật trong repo/CI.

**Không thể thay redaction verification bằng một lệnh `grep` bytes đơn giản**, vì dữ liệu có thể compressed, encoded, split qua object streams hoặc nằm trong ảnh. Cần parser theo format và test nhiều lớp.

## 20. Download links, email attachment và egress policy

Ngay cả artifact sạch theo policy vẫn phải được gửi đến **đúng người nhận**.

### 20.1. Link tải và quyền truy cập

Một pattern rủi ro:

~~~text
POST /exports
  -> generate file
  -> return public object storage URL valid for 30 days
  -> anybody with URL can download
~~~

Phương án kiểm soát:

- Tải qua endpoint có authentication và authorization; hoặc dùng signed URL có audience/expiry phù hợp khi nền tảng hỗ trợ.
- Không log signed URL/token ở proxy, chat hoặc analytics.
- Reauthorize tải nếu chính sách yêu cầu quyền còn hiệu lực tại thời điểm download.
- Áp TTL ngắn phù hợp với tác vụ, có revoke khi được hỗ trợ.
- Giới hạn số lượt tải hoặc rate/bulk download khi rủi ro đòi hỏi.
- Không dùng mã `export_id` đoán khó như **giấy phép truy cập**.
- Cấu hình object ACL private và kiểm tra các bản cache/CDN.
- Hạn scope theo recipient, tenant, bản ghi hoặc artifact cụ thể.

Một signed URL không nhất thiết gắn identity được trình bày với người tải: nếu link là bearer capability, **người có link có thể truy cập**. Phải thiết kế và truyền thông đúng tính chất này.

### 20.2. Email attachment và forward

File đính kèm email dễ bị forward và lưu trong mailbox/backup khác. Khi có thể, ưu tiên đường tải hạn quyền thay vì đính kèm bản dữ liệu lớn. Nhưng đường tải cũng cần kiểm soát link, permission và retention; không có phương án kỹ thuật duy nhất phù hợp mọi mục đích.

### 20.3. DLP ở cổng ra không thay redaction tại nguồn

DLP egress có thể chặn email chứa số liên hệ hoặc file ngoài policy, nhưng:

- DLP có thể bỏ sót format lạ hoặc mã hóa.
- Data đã xuất ra staging trước khi bị chặn.
- Một payload có ít PII nhưng ngoài purpose vẫn có thể sai.
- Nhóm nhỏ và suy luận không luôn bị detector nhận ra.

Vì vậy DLP là **lớp bổ sung**, không thay use-case contract, quyền export, field minimization và kiểm tra file cuối.

## 21. Retention, deletion và các bản sao của export

Một file export mới có thể xuất hiện ở:

~~~text
source DB
  -> ETL/extract buffer
  -> temporary staging
  -> generated redacted artifact
  -> storage version history
  -> CDN/download cache
  -> recipient device/mailbox
  -> vendor or downstream archive
  -> logs / backup / incident evidence
~~~

**Dữ liệu được redacted vẫn có thể cần retention và deletion policy.** Nếu còn mã tham chiếu, thống kê nhóm nhỏ hoặc metadata có thể liên kết khách, output không tự thành dữ liệu vô hạn hoặc Public.

### 21.1. Lifecycle riêng theo loại bản sao

| Bản sao | Mục đích | Điểm kiểm soát |
|---|---|---|
| Raw processing buffer | Tạo file tạm | Tránh materialize khi có thể; TTL cực kỳ có căn cứ |
| Redaction staging | Kiểm chứng trước release | Private ACL, delete on success/fail/retry |
| Published artifact | Người được phép tải | Expiry, audience, audit, reauthorization |
| Local download | Người nhận chủ động lưu | Điều kiện chia sẻ và trách nhiệm bên nhận |
| Vendor copy | Đối tác đã nhận | Contract, onward transfer, retention/deletion reconciliation |
| Backup snapshot | DR | Backup lifecycle và restore gate |
| Audit manifest | Bằng chứng xử lý | Metadata tối thiểu, retention theo governance |
| Export failure evidence | Điều tra lỗi | Quarantine hạn quyền, cleanup đúng hạn |

### 21.2. Khi có yêu cầu xóa/hạn chế hợp lệ

Cần truy vết:

1. Artifact nào chứa dữ liệu thuộc chủ thể đã xác minh?
2. Bản redacted có còn khả năng liên kết với chủ thể đó không?
3. Source và aliases đã xác minh còn ở đâu?
4. Có bản raw tạm/staging/cached/export cũ không?
5. Có file được chia sẻ sang recipient/vendor nào không?
6. Các nghĩa vụ giữ, legal hold hoặc ngoại lệ nào áp dụng?
7. Có bản backup/snapshot có thể tái xuất thông tin khi restore không?
8. Đích nào đã verified, đích nào pending/không thể xác minh?

Không tự xóa dữ liệu của người khác chỉ vì một **candidate duplicate** chưa xác minh match. Không tuyên bố “đã xóa mọi nơi” khi file trên thiết bị bên nhận hoặc hệ thống ngoài trách nhiệm chưa được đối soát.

### 21.3. Hệ thống download không nên thành kho lưu vĩnh viễn

“File để người dùng tải lại bất kỳ lúc nào” là một **mục đích lưu dữ liệu bổ sung**. Cần xác định owner, retention, quyền, khả năng search và deletion, không giữ tất cả exports mãi chỉ vì implementation không có cleanup.

## 22. Export redaction trong hồ sơ pháp lý, audit và điều tra

Một số tài liệu là **evidence** cần bảo toàn nguyên trạng trong vùng lưu được cấp quyền. Redacting trực tiếp bản gốc có thể phá chữ ký số, chain-of-custody hoặc khả năng giải thích nội dung.

### 22.1. Hai artifact và một quan hệ lineage

~~~text
Original record/evidence
  | stored in restricted source
  | immutable/integrity protections as justified
  v
Redaction procedure (approved policy + reviewer)
  v
Redacted derivative for specified recipient
  | manifest: source_ref, policy_version, result_digest
  | reviewer, decision, timestamp, export_id
  v
Controlled delivery + lifecycle
~~~

Giữ bản gốc khi có căn cứ, nhưng không cho người nhận bản redacted truy cập bản gốc. Metadata liên kết giữa bản gốc và bản công bố phải được bảo vệ và có retention phù hợp.

### 22.2. Không sửa nội dung gây hiểu sai

Ví dụ một điều khoản hợp đồng:

~~~text
"Công ty A chịu trách nhiệm thanh toán [REDACTED] trong 30 ngày."
~~~

Nếu redaction vô tình xóa đơn vị tiền hoặc chủ thể liên quan, người nhận có thể hiểu sai nghĩa. Trong tài liệu nghiệp vụ/pháp lý nhạy cảm, cần review **cả an toàn và tính toàn vẹn ngữ nghĩa**, cùng lời chú thích phạm vi redaction phù hợp.

### 22.3. Watermark chỉ bổ sung

Watermark tên người nhận, thời gian hoặc mã case có thể giúp truy vết file bị chia sẻ ngoài quy trình, nhưng không xóa nội dung PII. Watermark cũng có thể tự tiết lộ danh tính người nhận, nên phải cân nhắc nhãn, thông báo và metadata.

### 22.4. Không dùng kỹ thuật “flatten” như lời đảm bảo chung

Flatten/render to image đôi khi làm giảm khả năng đọc một số lớp text, nhưng chưa chắc xử lý OCR, metadata, thumbnails, revision hoặc chính nội dung trên ảnh. Chỉ dùng khi có **quy trình xác minh artifact cuối**; không khẳng định flatten hoặc print-to-PDF luôn loại bỏ dữ liệu hoàn toàn.

## 23. Audit, ownership và thay đổi policy export

### 23.1. Phân vai

| Vai trò | Trách nhiệm |
|---|---|
| **Business/data owner** | Xác định mục đích export, trường cần thiết, nhãn và người nhận |
| **Privacy/compliance** | Review ràng buộc xử lý, đối tác, nghĩa vụ và disclosure risk |
| **Security/IAM** | Export permission, recipient scopes, encryption, audit và incident handling |
| **API/backend team** | Authorized query, DTO, async job, download gate |
| **Data/BI engineers** | SQL grain, aggregation, CSV/XLSX/warehouse output |
| **Document engineering** | PDF/DOCX/image/ZIP sanitation và kiểm tra object/layer |
| **QA/test** | Synthetic markers, parser độc lập, contract, leak/false-negative tests |
| **Platform/SRE** | Staging, object ACL, signed URLs, TTL, cleanup, backups |
| **Vendor owner** | Đích nhận, hợp đồng, onward transfer và deletion |
| **Records custodian** | Evidence nguyên bản, chain-of-custody, hold, retention và access |

Một người có thể kiêm nhiều vai trò, nhưng quyền duyệt xuất nội dung nhạy cảm không nên chỉ dựa vào người tự yêu cầu hoặc service account có quyền kỹ thuật.

### 23.2. Audit record minh họa

~~~yaml
export_event:
  event_id: exp-evt-2026-0142
  export_job_ref: job-opaque-42
  requester_ref: actor-opaque-24
  recipient_ref: provider-approved-7
  source_asset_ref: commerce.shipments
  purpose_id: delivery_reconciliation
  export_contract: shipping-reconciliation-redacted
  export_contract_version: 2026-11-30-v1
  output_format: xlsx
  classification_review_status: approved
  sanitizer_profile: xlsx-minimal-v3
  validation:
    contract_passed: true
    format_sanitation_passed: true
    content_scan_status: passed_under_defined_coverage
  delivery:
    access_mode: authenticated
    file_ref: artifact-opaque-512
    release_status: published
    download_status: not_recorded_yet
  lifecycle:
    retention_ref: policies/shipping-report-export
    staging_cleanup_status: verified
    published_disposition_status: not_yet_due
  raw_payload_logged: false
~~~

Không dùng event audit có `passed_under_defined_coverage` để khẳng định “không còn bất cứ PII nào trên đời”. Các ref có thể liên kết danh tính, audit cần quyền, retention và hạn export.

### 23.3. Trigger review thay đổi

- Source schema thêm field hoặc thay cách ánh xạ.
- Thêm định dạng XLSX/PDF/DOCX/ZIP.
- Thêm người nhận/vendor hoặc mở chia sẻ ra ngoài.
- Thay quyền bulk export, report grain hoặc filter.
- Nhãn nâng mức hoặc redaction detector đổi.
- Thêm comments/embeds/hidden sheet vào template.
- Thay TTL, cache, download, object versioning hoặc provider.
- Thay cách xử lý OCR, PDF engine hoặc conversion library.
- Có false negative, incident hoặc yêu cầu xóa/hạn chế.

### 23.4. Rollback khi phát hiện export leakage

1. **Chặn phát hành/export** của contract lỗi và revoke links có thể thu hồi.
2. Xác định artifact, phạm vi dữ liệu, người nhận và thời điểm.
3. Kiểm tra log/manifest đã có trước, tránh tạo thêm bản raw trong quá trình điều tra.
4. Quarantine/cleanup staging và objects; xử lý versions/cache phù hợp.
5. Liên hệ bên nhận hoặc nhà cung cấp theo quy trình đã được duyệt và đánh giá nghĩa vụ áp dụng.
6. Khắc phục policy/sanitizer, thêm regression tests và xác minh.
7. Phân biệt **possible exposure** và **confirmed disclosure** theo bằng chứng.
8. Theo dõi việc xử lý downstream, không đóng sự cố khi còn mục tiêu chưa xác minh.

## 24. Ma trận kiểm thử export redaction xuyên định dạng

| Test | Tình huống | Kỳ vọng |
|---|---|---|
| Role không có quyền export | User chỉ có `read` | Deny export |
| Cross-tenant filter | Client gửi tenant khác trong body | Không xuất dữ liệu tenant khác |
| Sai assignment | Agent ngoài case xin export | Deny/giảm đúng scope |
| File quá nhiều dòng | Yêu cầu vượt bulk limit | Chặn hoặc quy trình review |
| Field mới trong schema | Source thêm `customer_national_id` | Không tự xuất |
| CSV field allowlist | Raw cột email có ở nguồn | Không có cột/email trong artifact |
| CSV formula input | Cell bắt đầu bằng dấu công thức | Encoding theo profile đích, test import |
| CSV Unicode/newline | Tên có dấu, newline trong field | Không sai cột hoặc lọt giá trị |
| XLSX hidden worksheet | Template có sheet ẩn chứa PII giả | Không tồn tại trong workbook cuối |
| XLSX pivot cache | Raw data cache dưới chart | Không có raw cache ngoài contract |
| XLSX external link | Formula trỏ tới workbook khác | Link/connection bị loại hoặc chặn |
| XLSX comments/notes | Comment có synthetic secret | Không còn trong final package |
| PDF visual overlay | Text gốc nằm dưới hình đen | Test fail nếu extract/search còn text |
| PDF OCR | Ảnh đã che nhưng OCR layer còn text | Không còn token trong OCR/text |
| PDF annotations | Sticky note chứa email giả | Sanitized hoặc không phát hành |
| PDF attachments | Embedded document chưa redacted | Không lọt vào artifact |
| PDF incremental versions | Revision cũ còn nội dung | Kiểm chứng bytes/object graph, xử lý hoặc rebuild |
| PDF signed original | Redact làm thay đổi chữ ký | Original giữ riêng; redacted derivative rõ nguồn |
| DOCX track changes | Deleted text chứa PII | Không còn trong bản xuất |
| DOCX headers/footers | Thông tin nhạy cảm ở footer | Đã xử lý tất cả phần |
| DOCX embedded workbook | File lồng còn thông tin gốc | Kiểm tra hoặc loại embedded part |
| Image metadata | EXIF chứa GPS giả | Metadata được xử lý |
| Image layered source | Overlay che nhưng layer gốc còn | Xuất raster sạch/kiểm tra |
| ZIP nested file | Một child PDF có secret | Bundle bị chặn hoặc child xử lý |
| ZIP unsafe path | Entry có `../` | Không tạo archive chứa path nguy hiểm |
| JSON nested | `items[].customer.email` | Recursive allowlist, không lộ |
| Parquet physical schema | View bỏ cột nhưng file còn raw | Output file không có cột/metadata ngoài contract |
| Aggregate small cell | Nhóm một người | Disclosure review/giảm grain |
| Job quyền bị thu hồi | Assignment đổi trước file sẵn sàng | Revalidate và không publish |
| Download link forwarded | User không được phép có URL | Deny nếu download auth gate yêu cầu |
| URL expired | File/link quá hạn | Không tải; cleanup theo policy |
| Staging failure | Sanitizer ném lỗi sau khi raw data tồn tại | Quarantine, cleanup, không fallback raw |
| Retry duplicate | Job timeout rồi chạy lại | Không tạo nhiều artifacts public |
| Object versioned storage | Phiên bản trước có raw data | Lifecycle/ACL theo phiên bản |
| Data subject deletion | File export liên kết chủ thể | Reconciliation các đích áp dụng |
| Vendor export | Người nhận mới chưa duyệt | Deny/review |
| Log/APM | Worker lỗi ở bản dữ liệu nhạy cảm | Không có raw payload trong logs |
| QA fixtures | Test dùng synthetic PII | Không dùng production dump trái quyền |

### 24.1. Test field-set cho CSV/JSON

Giả mã:

~~~text
result = exportAs(
    principal=authorized_provider,
    purpose="delivery_reconciliation",
    format="csv"
)

assert result.state == PUBLISHED
assert csvHeaders(result.artifact) ==
       {"shipment_ref", "delivered_date", "delivery_status"}

assert not hasProhibitedFields(result.artifact)
assert not containsSyntheticSecrets(result.artifact)
assert allRowsWithinProviderScope(result.artifact)
assert approvedBusinessTotalsMatch(result.artifact)
~~~

**Không chỉ kiểm tra “không thấy email”**. Cần test đúng tập cột, đúng dòng, đúng khoảng thời gian, đúng người nhận và đúng số liệu.

### 24.2. Test PDF “phủ đen” giả

~~~text
Test fixture:
  PDF contains selectable text "SYNTHETIC_PDF_SECRET_MARKER"
  Redaction plan marks the containing region

Expected final artifact:
  visual preview does not show marker
  text extraction does not return marker
  OCR and text layers do not return marker
  annotations/attachments/metadata do not contain marker
  no recoverable old object/revision retains marker
~~~

Tập kiểm thử này giúp phát hiện visual overlay và một số lớp cấu trúc, nhưng vẫn phải giới hạn định dạng đã hỗ trợ, dùng parser thích hợp và đánh giá coverage; không suy ra đảm bảo tuyệt đối với mọi PDF.

### 24.3. Kiểm thử negative permissions

Kịch bản:

~~~text
Tenant A: Provider P được phân shipment A-1
Tenant A: Provider Q được phân shipment A-2
Tenant B: Provider P có shipment B-1 theo hợp đồng khác

Request:
  Authenticated Provider P, active tenant A,
  tries export A-1, A-2 and B-1

Expected:
  Only A-1 if contract permits.
  No A-2 or B-1 in any row, metadata, count or attachment.
~~~

Nếu provider có nhiều tenant đã được cho phép, phải resolve từng contract/active tenant context. Không coi việc cùng provider ID ở hai tenant là quyền tự động xuất toàn bộ.

## 25. Tình huống thực hành: xuất báo cáo và hồ sơ từ nền tảng thương mại

Một nền tảng đa tenant hỗ trợ:

~~~text
GET /orders/{id}           -> JSON status response
POST /exports/orders       -> CSV / XLSX
POST /exports/support-case -> PDF / DOCX / ZIP attachments
POST /exports/analytics    -> Parquet / CSV aggregate
POST /exports/vendor       -> approved external destination
~~~

Nguồn có:

~~~text
orders(
  order_id, tenant_id, customer_id, customer_name,
  email, phone, delivery_address, status,
  order_total, payment_reference, negotiated_discount,
  completed_at, internal_note
)

support_cases(
  case_id, tenant_id, customer_id, status,
  chat_transcript, attachment_refs, closed_at
)

shipments(
  shipment_id, tenant_id, provider_id, order_id,
  delivery_status, delivered_at
)

analytics_monthly(
  tenant_group, report_month, region_group,
  orders_count, revenue_total
)
~~~

Hệ thống còn dùng object storage có versioning, queue, CDN, BI, logs/APM, backups và đối tác vận chuyển.

### 25.1. Sáu tình huống

**A — Excel đối soát:** nhân viên tạo `orders.xlsx` cho provider P. Sheet chính chỉ còn ba cột được phép, nhưng sheet ẩn `RawCustomers` và PivotCache vẫn chứa email/phone.

**B — PDF hỗ trợ:** một tài liệu hỗ trợ được che tên khách bằng hình chữ nhật đen. Khi copy text, tên vẫn xuất hiện; file còn comment của reviewer.

**C — File ZIP bằng chứng:** export case chứa `summary.pdf` đã redacted, nhưng một ảnh đính kèm có EXIF GPS và một PDF con chứa OCR text chưa xử lý.

**D — Export async:** Agent A1 bắt đầu xuất lúc đang được phân công. Trong khi job chạy, ticket chuyển sang A2 nhưng A1 vẫn tải được file qua signed URL dài hạn.

**E — BI/Parquet:** data mart chỉ hiển thị aggregate theo tháng nhưng raw Parquet files còn customer identifiers và một nhóm doanh thu vùng nhỏ dễ suy luận.

**F — Retention/deletion:** một khách có yêu cầu xử lý/xóa hợp lệ; bản raw staging và export đã gửi vendor còn tồn tại, object storage có noncurrent versions; hệ thống chỉ xóa bản mới nhất.

### 25.2. Nhiệm vụ người học

1. Xác định actor, purpose, recipient và quyền export cho từng tình huống.
2. Lập **row/field necessity matrix** cho file logistics, finance và support evidence.
3. Phân biệt masking trên UI với loại bỏ bytes dữ liệu thực trong XLSX/PDF.
4. Đề xuất cách tạo XLSX mới chỉ từ dữ liệu đã cho phép; kiểm tra sheet/cache/comments/links.
5. Thiết kế pipeline PDF redaction đúng, có xử lý text, OCR, annotation và bản gốc có chữ ký.
6. Nêu phương án cho ZIP khi một child file không được phân tích chắc chắn.
7. Thiết kế state machine export async và điểm **revalidate authorization**.
8. Chỉ rõ cách kiểm soát signed URL, recipient và quyền revoke/download.
9. Thiết kế kiểm tra schema vật lý/metadata cho Parquet, cùng small-group disclosure review.
10. Lập bản đồ staging, output, CDN, vendor, versions và backup có retention/deletion.
11. Viết YAML policy export cho provider P, gồm field allowlist, formatter, validation và lifecycle.
12. Đề xuất ít nhất mười test phủ cross-tenant, metadata, hidden content, fail-closed, link forwarding và deletion.
13. Viết một ADR ngắn: nên tổng hợp/loại trường tại nguồn hay redact full file có sẵn?
14. Nêu ai phê duyệt ngoại lệ khi một chứng cứ không được phép sửa nhưng người nhận chỉ có quyền xem một phần.
15. Thiết kế audit metadata đủ truy vết mà không tạo log chứa toàn bộ nội dung.
16. Đưa ra tiêu chí chứng minh **output đúng và an toàn**, không chỉ pass scanner.

### 25.3. Đáp án gợi ý

| Tình huống | Phát hiện | Cách giải quyết |
|---|---|---|
| **A** | Hidden worksheet và pivot cache giữ raw data | Tạo workbook mới từ field/row allowlist, inspect all parts |
| **B** | Visual cover không xóa underlying text/comments | Applied PDF redaction, sanitize annotations/metadata, kiểm tra artifact |
| **C** | ZIP chưa sạch vì child files | Kiểm tra từng entry, OCR/image/EXIF; withhold nếu unparseable |
| **D** | Quyền đổi và signed URL còn tải | Revalidate trước publish/download, giới hạn audience/TTL, revoke và cleanup |
| **E** | Physical Parquet data và inference | Xuất dataset mới đã giảm cột, review group size/linkability |
| **F** | Deletion chỉ trên current object | Copy registry, xử lý versions/staging/vendor/backups theo policy và evidence |

### 25.4. Ví dụ output data contract

~~~yaml
contract_id: provider-delivery-export
version: 1
purpose: delivery_reconciliation
row_scope:
  provider_assignment: trusted_and_verified
  tenant_isolation: required
  period: approved_only
output:
  format: xlsx
  sheets:
    - name: Deliveries
      columns: [shipment_ref, delivered_date, delivery_status]
  hidden_sheets: prohibited
  pivot_cache_raw_data: prohibited
  external_links: prohibited
  macros: prohibited
  metadata_profile: sanitized
security:
  release_after_validation: required
  download_authorization: required
  recipient_specific_scope: required
  staging_cleanup: required
lifecycle:
  retention_ref: policies/delivery-export
  downstream_copy_registry: required
~~~

### 25.5. Tiêu chí đạt

Một bài làm được xem là đạt khi chứng minh được:

- **Không export record/field ngoài scope** ngay ở truy vấn, không chỉ che trong file.
- **Artifact cuối** đã được inspect theo đúng định dạng và không chứa dữ liệu gốc trong hidden parts.
- Có quyền riêng cho bulk export, recipient cụ thể và reauthorization khi tải.
- Có **policy fail closed** khi sanitize/OCR/format parser không xác minh được.
- File không bị mất tính đúng của báo cáo hoặc giá trị chứng cứ theo use case.
- Raw staging, output, cached/downloaded copies, versions và vendor có lifecycle rõ.
- Có test, reviewer và evidence đủ giải thích quyết định đã phát hành.

## 26. Sai lầm thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
|---|---|---|
| Được phép read là được export | Bulk disclosure ngoài scope | Export permission và approval riêng |
| Xuất full DB rồi mới che | Raw data đã nằm ở staging | Filter/aggregate tại nguồn |
| CSV `SELECT *` | Cột mới tự xuất | Strict field allowlist |
| Chỉ ẩn Excel columns | Raw cells còn trong file | Không tạo hoặc xóa thật cột/part |
| Giữ hidden sheet/pivot cache | PII lộ khi inspect workbook | New clean workbook + package inspection |
| Chỉ thay màu chữ trong Word | Nội dung vẫn tồn tại | Loại bỏ nội dung và revision thực |
| Phủ đen PDF bằng rectangle | Text layer vẫn extract | Applied redaction và final-byte verification |
| Flatten rồi coi mọi dữ liệu đã sạch | OCR/metadata/embeds vẫn có thể còn | Inspect all relevant layers |
| Không xử lý PDF revisions | Old objects còn raw content | Rebuild/full-save phù hợp, kiểm tra cuối |
| Chỉ xóa OCR mà bỏ ảnh | PII hiển thị vẫn tồn tại | Xử lý raster và text cùng nhau |
| Dùng blur/sticker không kiểm chứng | Có thể suy ra hoặc gỡ layer | Raster replace và metadata cleanup |
| ZIP kiểm tra mỗi summary | Child attachment còn PII | Verify từng entry, block unparseable |
| Coi encryption là redaction | Người nhận mở file thấy mọi dữ liệu | Field/row minimization trước encrypt |
| Coi hash/token là anonymous | Có thể linkability/lookup | Output classification theo rủi ro |
| Chỉ dùng regex/LLM DLP | False negatives hoặc semantic leak | Structured allowlist + layered detection |
| Không xét false positives | File sai số liệu/chứng cứ | Business correctness review |
| File name có tên khách | Metadata leak ngay ngoài file | Safe filename + sanitize properties |
| Signed link không hạn audience | Link bị chuyển tiếp | Auth gate, TTL, revocation |
| Chỉ kiểm tra quyền lúc request | Quyền bị thu hồi trước tải | Revalidate publish/download |
| Không kiểm tra object versions | Raw older versions còn | Version lifecycle và reconciliation |
| Lưu raw fail artifact vô hạn | Quarantine trở thành kho PII | Owner, TTL, audit, cleanup |
| Không kiểm tra cache/CDN | File tiếp tục truy cập sau revoke | Cache policy và invalidation |
| Dùng cùng export cho mọi đối tác | Data recipient drift | Recipient-specific contracts |
| Không review nhóm nhỏ | Aggregate tiết lộ người | Disclosure review, giảm grain |
| Chỉ test bằng preview | Hidden bytes không được kiểm tra | Parsers độc lập và marker tests |
| Ghi raw payload để audit | Log trở thành kho nhạy cảm | Metadata-only audit |
| Đóng deletion case khi vendor pending | Báo cáo xử lý sai | Trạng thái từng đích, evidence |
| QA dùng production dump | Mở rộng quyền trên dữ liệu thật | Synthetic fixtures và ngoại lệ hạn chế |

## 27. Checklist triển khai Export redaction

- [ ] Export có owner, business purpose, recipient và classification scope.
- [ ] Quyền export tách khỏi read/view, gồm bulk limits và approval phù hợp.
- [ ] Actor, tenant, assignment và recipient được xác minh từ nguồn tin cậy.
- [ ] Có ma trận field necessity, transformation và trường cấm.
- [ ] Query chỉ lấy đúng hàng và cột cần thiết, tránh `SELECT *`.
- [ ] Source/snapshot/contract version được ghi để tái lập đúng phạm vi.
- [ ] Không tạo full raw file trước khi redaction nếu có thể tránh.
- [ ] Output được xây mới từ sanitized data theo định dạng người nhận cần.
- [ ] Những trường không cần được bỏ hẳn thay vì che một phần vô ích.
- [ ] Masked values vẫn được phân loại và đánh giá khả năng suy luận.
- [ ] Redaction text có low-confidence policy và human review khi cần.
- [ ] CSV được kiểm tra header, encoding, quoting và formula injection.
- [ ] XLSX kiểm tra hidden sheets/rows, pivot cache, comments, formulas, external links, embeds, metadata.
- [ ] PDF dùng applied redaction, không chỉ hình đen; kiểm tra text/OCR/metadata/annotations/old objects.
- [ ] DOCX kiểm tra tracked changes, comments, hidden text, headers/footers và embedded parts.
- [ ] Ảnh được xử lý raster + metadata; không chỉ phủ shape/blur tùy tiện.
- [ ] ZIP kiểm tra toàn bộ entries, child formats, safe paths và nested limits.
- [ ] JSON/XML kiểm tra nested structures và property allowlist.
- [ ] Parquet/columnar kiểm tra schema vật lý và metadata, không chỉ catalog view.
- [ ] Có kiểm tra small-group inference và disclosure cho báo cáo tổng hợp.
- [ ] Job bất đồng bộ revalidate chính sách và quyền trước publish/download.
- [ ] Mỗi export có trạng thái rõ: requested, processing, validating, published, expired, disposed.
- [ ] Sanitizer/parser lỗi thì quarantine/withhold, không fallback raw.
- [ ] Artifact cuối được test bằng parser/inspection phù hợp và marker giả.
- [ ] Không phát hành nếu field set, record scope, metadata hoặc business totals sai.
- [ ] Download có audience, authentication, expiry, rate limits và revoke nếu phù hợp.
- [ ] Signed URLs, download tokens và raw payload không vào log/APM mặc định.
- [ ] Có registry nguồn, artifact, người nhận, rule version và retention.
- [ ] Raw staging, retry, orphan objects, cached copies và published files có cleanup.
- [ ] Backups, versions, vendor và recipients được xử lý theo lifecycle khi áp dụng.
- [ ] Evidence gốc có căn cứ được giữ riêng, bản công bố redacted là derivative có lineage.
- [ ] Có test lỗi quyền, field drift, hidden content, scanner false negative và export format mới.
- [ ] Có quy trình phát hiện, revoke, điều tra và khắc phục export leakage.
- [ ] Review lại khi source schema, purpose, recipient, classification, engine hoặc storage policy thay đổi.

**Điểm cần ghi nhớ:** *Export redaction* không phải tô đen văn bản hoặc ẩn vài cột trước khi tải. Đó là **quy trình kiểm soát toàn bộ bản xuất**, bắt đầu từ **quyền theo người gọi, đúng bản ghi và trường tối thiểu**, áp biến đổi phù hợp, **thật sự loại bỏ nội dung không được phép khỏi cấu trúc/bytes của tệp**, xác minh artifact cuối, rồi phân phối và xử lý bản sao theo retention. Một file **chỉ trông đã che** không nhất thiết đã an toàn; và một file redacted đúng vẫn cần quản trị **recipient, nhãn, khả năng suy luận, download, audit và xóa** trong toàn bộ vòng đời.




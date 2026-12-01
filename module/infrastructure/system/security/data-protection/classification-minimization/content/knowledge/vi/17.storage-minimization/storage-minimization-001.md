# Không lưu bản sao không cần — Storage minimization trong toàn bộ vòng đời dữ liệu

## 1. Vì sao phải hạn chế bản sao dữ liệu?

**Không lưu bản sao không cần** là nguyên tắc thiết kế và vận hành theo đó mỗi lần tạo, đồng bộ hoặc giữ một bản sao dữ liệu phải có **mục đích cụ thể, người chịu trách nhiệm, phạm vi thông tin tối thiểu, nơi lưu xác định và vòng đời được quản lý**. Nếu nhu cầu có thể đáp ứng bằng cách truy cập nguồn được cấp quyền, truyền kết quả đã giảm dữ liệu hoặc dùng thông tin tổng hợp, tổ chức không nên tạo thêm một bản sao nguyên vẹn.

Đây là một biểu hiện của **storage minimization** (tối thiểu hóa lưu trữ), gắn chặt với **data minimization** (chỉ xử lý những thông tin cần cho mục đích), **classification** (bảo vệ theo mức nhạy cảm), **purpose limitation** (giới hạn mục đích) và **retention/deletion** (lưu giữ và xóa đúng vòng đời).

Ví dụ: đội phân tích cần biết số đơn giao trễ từng tháng. Thay vì sao chép cả bảng `orders` cùng tên, số điện thoại, địa chỉ giao hàng và lịch sử giao dịch vào một kho BI mới, hệ thống có thể tính **số liệu tổng hợp đã được đánh giá rủi ro** tại vùng dữ liệu nguồn rồi chỉ lưu kết quả tháng, nhóm khu vực và số đơn.

Nguyên tắc này **không có nghĩa xóa mọi bản sao**. Backup có kiểm soát để khôi phục dịch vụ, replica để đáp ứng tính sẵn sàng hay bản lưu trữ bắt buộc theo nghĩa vụ đều có thể cần thiết. Vấn đề là phải phân biệt rõ bản sao **được chứng minh là cần** với bản sao được tạo chỉ vì tiện, vì mặc định của công cụ hoặc vì “biết đâu sau này sẽ dùng”.

### Mục tiêu bài học

Sau bài học, người học có thể:

1. Nhận diện bản sao trực tiếp, bản sao tạm, dữ liệu phái sinh và dữ liệu được giữ trong log, cache, backup, QA, vendor hoặc hệ thống AI.
2. Đặt câu hỏi về sự cần thiết của mỗi bản sao theo **purpose, classification, recipient, location, volume, lifetime** và ảnh hưởng khi bị lộ.
3. So sánh giải pháp **đọc theo quyền từ nguồn**, **view/aggregation**, **reference**, **streaming** với **materialized copy** và lựa chọn theo trade-off thực tế.
4. Thiết kế quy trình phê duyệt bản sao bắt buộc, ghi data map/lineage và áp biện pháp bảo vệ ngay khi tạo.
5. Xây dựng cách hạn chế dữ liệu trong API, ETL, queue, cache, log, BI, test, backup và hệ thống AI.
6. Thiết kế retention, cleanup, deletion propagation và kiểm soát khi restore từ backup.
7. Đo lường mức độ giảm bản sao, thử nghiệm chính sách và giải quyết tình huống thực tế.

## 2. Thế nào là “bản sao” trong kiến trúc dữ liệu?

Một bản sao không nhất thiết là file được đặt tên `copy.csv`. Dữ liệu có thể tồn tại ở nhiều lớp vật lý hoặc logic, đôi khi do tính năng hệ thống tạo ra tự động.

| Loại | Ví dụ | Có thể chứa dữ liệu nhạy cảm? | Điều cần kiểm tra |
|---|---|---|---|
| **Bản sao nguyên vẹn** | Clone database sản xuất, CSV full export | Có; giữ gần toàn bộ mức nhạy cảm nguồn | Có thực sự cần toàn bộ bản ghi/cột không? |
| **Replica** | Read replica, geo-replica | Có; được đồng bộ liên tục | Mục tiêu availability/latency, region, quyền và retention |
| **Backup/snapshot** | Snapshot DB, bản sao lưu định kỳ | Có; có thể chứa dữ liệu đã xóa ở primary | RPO/RTO, vòng đời, khóa, restore và ngoại lệ |
| **Cache** | Redis chứa hồ sơ khách hàng | Có; thời gian sống có thể ngắn nhưng quyền rộng | Chỉ cache trường cần, TTL, invalidation |
| **Staging/intermediate** | Bảng tạm ETL, file trung gian trong object store | Có; dễ bị bỏ quên sau job lỗi | Giới hạn cột, thời gian sống và cleanup |
| **Queue/DLQ** | Event JSON, tin nhắn retry thất bại | Có; payload có thể bị giữ lâu ở DLQ | Payload tối thiểu, consumer, TTL và replay |
| **Log/APM/trace** | Request body, exception, query params | Có; bản sao vô tình và khó quản lý | Omit/redact trước ghi, retention và người đọc |
| **Export/attachment** | Email kèm CSV, PDF gửi đối tác | Có; thoát khỏi vùng bảo vệ nguồn | Duyệt recipient, nội dung và xóa ở đích |
| **Test data** | Production dump dùng cho QA | Có; nhân rộng vào môi trường ít kiểm soát | Ưu tiên dữ liệu giả lập/tổng hợp |
| **Derived data** | Report, index, embedding, transcript | Có thể; không nhất thiết giống bản gốc | Khả năng suy luận, lineage, nhãn và xóa |
| **Client-side** | Browser cache, file tải về, screenshot | Có; ngoài quyền kiểm soát máy chủ một phần | Hạn nội dung trả, cache policy và export |
| **Vendor-managed** | SaaS processing, OCR/AI provider | Có; có thể sinh nhiều bản phụ | Data contract, retention, subprocessors và xác nhận xử lý |

### 2.1. “Cùng dữ liệu” không có nghĩa chỉ là chuỗi giống hệt

Một thông tin `customer_id` ở nguồn và một chuỗi hash có thể nối về cùng người. Một bản tóm tắt chat không còn số điện thoại nhưng vẫn có tên, thời điểm và bệnh trạng hoặc hoàn cảnh riêng tư. Một embedding không lưu nguyên văn dưới dạng dễ đọc vẫn có thể giữ thông tin liên quan đến nguồn.

Vì thế, khi kiểm kê **bản sao và dữ liệu phái sinh**, hãy hỏi:

- Đầu ra chứa những thuộc tính nào của dữ liệu nguồn?
- Có thể nối lại danh tính hoặc suy ra nội dung bằng nguồn khác không?
- Có ai hoặc hệ thống nào giữ khóa giải mã/bảng ánh xạ token?
- Đầu ra phục vụ cùng mục đích hay là mục đích mới?
- Khi nguồn bị sửa hoặc xóa, đích có cần cập nhật/xóa không?

**Mã hóa, nén, đổi định dạng, hash hay tokenization không tự biến dữ liệu thành không còn nhạy cảm.** Chúng có thể hỗ trợ bảo vệ, nhưng không chứng minh bản sao là cần thiết hoặc được phép lưu vô thời hạn.

### 2.2. Logical view và physical copy

- Một **view** có thể là định nghĩa truy vấn đọc dữ liệu từ nguồn; không nhất thiết lưu đầy đủ một bản vật lý riêng.
- Một **materialized view** hoặc bảng được cập nhật định kỳ thường là một bản sao vật lý của kết quả truy vấn.
- Một **search index**, **vector index** hoặc bộ nhớ đệm có thể lưu nhiều đặc trưng của dữ liệu nguồn dù không giống nguyên bảng.
- Một **read replica** có thể cần để đáp ứng độ trễ hoặc dự phòng, nhưng vẫn là nơi phải bảo vệ, theo dõi và quản lý dữ liệu.
- Một dịch vụ “chỉ truyền qua” vẫn có thể tạo bản sao trong retry queue, telemetry hoặc bộ nhớ lỗi.

Không chọn kiến trúc chỉ dựa trên tên “view”, “cache” hoặc “reference”; cần hiểu **dữ liệu nào thực sự được lưu ở đâu**.

## 3. Rủi ro của bản sao không cần thiết

Bản sao làm tăng số **điểm có thể đọc, bị khai thác, thất thoát hoặc sử dụng sai dữ liệu**, ngay cả khi dữ liệu nguồn đã được phân quyền tốt.

| Rủi ro | Ví dụ | Hệ quả |
|---|---|---|
| **Mở rộng bề mặt tấn công** | Nhiều bucket và database clone mang email | Thêm tài khoản, ACL và cấu hình phải bảo vệ |
| **Lệch nhãn phân loại** | Dữ liệu Restricted vào staging gắn Internal | Đích không áp mức bảo vệ nguồn |
| **Lệch mục đích xử lý** | Bản copy giao dịch dùng tiếp cho marketing | Dữ liệu được dùng ngoài phạm vi ban đầu |
| **Lệch retention** | File export còn sau khi ticket kết thúc | Không còn căn cứ giữ bản sao |
| **Xóa không đầy đủ** | Primary đã xóa nhưng index và vendor vẫn giữ | Khó chứng minh xử lý hết vòng đời |
| **Truy cập quá rộng** | Toàn đội QA đọc production dump | Người không cần dữ liệu có thể xem bản rõ |
| **Mất tính nhất quán** | Địa chỉ cập nhật ở nguồn nhưng còn trong file cũ | Xử lý sai, gửi nhầm hoặc quyết định không chính xác |
| **Rò qua telemetry** | Log vô tình có token hoặc địa chỉ | Hệ thống giám sát thành kho dữ liệu nhạy cảm |
| **Khó điều tra sự cố** | Không biết bao nhiêu bản export từng tạo | Khó xác định phạm vi, người nhận và hậu quả |
| **Chi phí vận hành** | Lưu nhiều snapshot và warehouse trùng lặp | Tốn storage, backup, scan, mã hóa và vận hành |

Ví dụ chỉ một lỗi phân quyền ở môi trường QA có thể khiến bản sao dữ liệu khách hàng bị đọc ngoài nhiệm vụ, dù database sản xuất có chính sách chặt. Do đó cách phòng ngừa hiệu quả nhất cho nhiều bản sao là **không tạo chúng khi không cần**.

## 4. Quyết định có cần tạo bản sao hay không

Trước khi tạo bản sao mới, áp dụng bộ câu hỏi về **necessity, proportionality và lifecycle** theo chính sách tổ chức.

### 4.1. Bộ câu hỏi bắt buộc

1. **Mục đích:** hoạt động cụ thể nào cần bản sao này? Kết quả đầu ra là gì?
2. **Lý do cần bản sao vật lý:** tại sao truy vấn nguồn, view, API, streaming hoặc tổng hợp tại nguồn không đáp ứng?
3. **Phạm vi:** cần những cột, bản ghi, khoảng thời gian, attachment và metadata nào?
4. **Mức nhạy cảm:** nhãn đầu ra là gì? Có chứa định danh hoặc khả năng nối dữ liệu?
5. **Bên nhận:** ai hoặc dịch vụ nào có thể đọc? Có khác mục đích đã duyệt không?
6. **Vị trí:** lưu ở môi trường, cloud account, region hoặc nhà cung cấp nào?
7. **Thời gian tồn tại:** bắt đầu và kết thúc khi nào? Có sự kiện tự xóa không?
8. **Đồng bộ:** khi nguồn thay đổi hoặc xóa, bản sao xử lý ra sao?
9. **Kiểm soát:** phân quyền, mã hóa, masking, khóa, audit và giới hạn export thế nào?
10. **Bằng chứng:** ai phê duyệt, ai chịu trách nhiệm xác nhận cleanup?

Nếu không trả lời được mục đích và thời hạn, **không mặc định cấp phép tạo bản sao đầy đủ**. Có thể đề xuất thiết kế giảm dữ liệu hoặc một ngoại lệ tạm thời có chủ sở hữu để rà soát.

### 4.2. Ma trận quyết định

| Nhu cầu | Giải pháp ưu tiên xem xét | Khi nào vẫn cần bản sao? |
|---|---|---|
| Xem trạng thái đơn | API đọc theo ID và quyền bản ghi | Cache nhỏ với TTL khi cần giảm độ trễ |
| Báo cáo số đơn theo tháng | Aggregation/projection tại vùng dữ liệu được phép | Bảng tổng hợp vật lý để phục vụ tải cao hoặc lịch sử |
| Chia sẻ trạng thái giao hàng | Event với reference và trường tối thiểu | Payload giao nhận tối thiểu khi bên nhận cần hoạt động độc lập |
| Debug lỗi | Correlation ID, error code, metadata | Chứng cứ chi tiết ngắn hạn, truy cập hạn chế, khi thật sự cần |
| QA tính năng | Synthetic fixtures / data generator | Tập dữ liệu thật tối thiểu được duyệt cho trường hợp không thể tái hiện |
| Khôi phục sau sự cố | Backup theo RPO/RTO và nghĩa vụ | Bản sao cần thiết, nhưng phải giới hạn retention và quyền |
| Tìm kiếm ticket | Index những trường cho phép và ACL theo nguồn | Search index có thể cần, phải quản lý như dữ liệu phái sinh |
| Tích hợp đối tác | API được kiểm soát / data contract | Bản copy khi đối tác cần xử lý offline và có điều kiện rõ |
| Lưu audit | Event metadata phục vụ điều tra | Evidence có nội dung nhạy cảm nếu cần, tách kho bảo vệ |

**Tối thiểu hóa không đồng nghĩa luôn chọn giải pháp không có bản sao.** Truy vấn mọi dữ liệu qua một service có thể làm tăng phụ thuộc, độ trễ hoặc rủi ro availability. Quyết định phải cân bằng tính sẵn sàng, độ bền và bảo mật, nhưng **mỗi bản sao nên có mục đích và vòng đời được chứng minh**.

## 5. Kiến trúc ưu tiên không nhân bản dữ liệu

Các kỹ thuật giảm số bản sao thường có thể kết hợp với nhau.

### 5.1. Read-through và truy cập nguồn được cấp quyền

Dịch vụ hỗ trợ chỉ cần trạng thái đơn có thể gọi API chính:

~~~text
Support UI -> Support API -> Authorized Orders API -> Source DB
                               |
                               +-> order_id, status, updated_at
~~~

Ưu điểm: không cần một bảng clone toàn bộ `orders` để hiển thị. Tuy nhiên phải kiểm soát quyền người gọi, quyền tenant/bản ghi, độ trễ, tính sẵn sàng và giới hạn số lần gọi. Không tạo API “tra mọi thông tin theo ID” rồi coi đó là tối thiểu hóa chỉ vì không có database phụ.

### 5.2. Projection và tính toán tại nguồn

Chỉ gửi đầu ra cần thiết, chẳng hạn `month`, `region_group`, `order_count`. Không đưa `customer_name`, `email` hoặc `delivery_address` sang warehouse nếu phép phân tích không cần.

### 5.3. Reference thay vì embedded payload

Một event có thể truyền `order_ref` và trạng thái thay vì chứa toàn bộ hồ sơ giao hàng. Dịch vụ nhận chỉ tra trường cần nếu có quyền. Thiết kế này giảm bản sao nhưng cần tính đến:

- Thời gian sống của tham chiếu và dữ liệu nguồn.
- Quyền dereference theo actor/service và purpose.
- Truy cập khi nguồn tạm mất kết nối.
- Replay và idempotency của message.
- Không để reference trở thành “khóa vạn năng” đọc hồ sơ của mọi tenant.

### 5.4. Streaming và dữ liệu tạm có quản lý

Một job có thể đọc từng lô nhỏ, biến đổi tại chỗ và chỉ ghi kết quả đã giảm dữ liệu, thay vì materialize toàn bộ bảng sang staging. Dù vậy, bộ nhớ, disk spill, checkpoint và file lỗi vẫn có thể chứa bản sao; cần điều tra thực tế engine.

### 5.5. Dữ liệu giả lập và fixture theo tình huống

Test nên dùng dữ liệu sinh theo quy tắc nghiệp vụ thay vì dump từ production. Ví dụ tạo đơn có giá trị biên, trạng thái giao trễ, tenant giả lập và kịch bản lỗi. Giá trị của test nằm ở **tính bao phủ hành vi**, không nằm ở việc dùng danh tính khách hàng thật.

### 5.6. Dữ liệu phái sinh đã giảm nhạy cảm

Có thể tạo bảng tổng hợp vật lý phục vụ BI nếu đã xem:

- Khả năng suy luận qua nhóm nhỏ.
- Khả năng nối qua `region`, `period` hoặc khóa khác.
- Người nhận và mục đích đã duyệt.
- Retention riêng của dữ liệu đầu ra.
- Xóa/cập nhật khi nguồn đổi và dữ liệu phái sinh còn liên quan.

Không tự hạ nhãn Public chỉ vì đã bỏ trường email.

## 6. Sơ đồ data flow: tạo bản sao có cổng kiểm tra

~~~mermaid
flowchart TD
    A["Nhu cầu nghiệp vụ"] --> B["Mục đích, owner,<br/>data fields và thời hạn"]
    B --> C{"Có thể đáp ứng bằng<br/>truy cập/biến đổi tại nguồn?"}
    C -->|"Có"| D["API có quyền / view<br/>projection / aggregation"]
    C -->|"Không"| E["Đề nghị tạo bản sao<br/>có justification"]
    E --> F{"Purpose, recipient,<br/>classification, location<br/>và retention được duyệt?"}
    F -->|"Không"| X["Từ chối / thiết kế lại"]
    F -->|"Có"| G["Tạo copy tối thiểu<br/>ACL + encryption + TTL"]
    D --> H["Đầu ra đúng mục đích"]
    G --> H
    G --> I["Ghi data map / lineage<br/>copy registry"]
    I --> J["Monitoring và review<br/>bản sao còn cần?"]
    J --> K{"Hết mục đích hoặc<br/>đến hạn xử lý?"}
    K -->|"Có"| L["Delete / restrict / retain<br/>theo chính sách và ngoại lệ"]
    K -->|"Chưa"| J
    L --> M["Xác minh theo từng đích<br/>và xử lý khi restore"]
~~~

**Điểm quan trọng:** đường `D` không mặc định không phát sinh bản sao. API có thể cache hoặc ghi log; hệ thống BI có thể cache kết quả truy vấn. Data map phải xác nhận các nơi lưu thực tế, không chỉ hình vẽ kiến trúc.

## 7. Gắn nhãn, ghi inventory và bản đồ bản sao

Muốn hạn chế bản sao, trước hết phải biết **những bản sao đang tồn tại**. Nên quản lý một **copy register** hoặc mở rộng data inventory với mỗi nơi lưu có ý nghĩa.

### 7.1. Metadata cần có

| Thuộc tính | Ví dụ | Giá trị sử dụng |
|---|---|---|
| `copy_id` | `copy-support-analytics-004` | Định danh bản sao |
| `source_asset` | `commerce.orders` | Truy vết dữ liệu gốc |
| `destination_asset` | `analytics.monthly_orders` | Biết nơi chứa kết quả |
| `copy_type` | `aggregation`, `backup`, `staging` | Hiểu mục đích kỹ thuật |
| `data_scope` | Cột, điều kiện lọc, thời gian lịch sử | Xác định có sao chép dư trường không |
| `classification` | `Confidential` | Bảo vệ tương ứng |
| `purpose_id` | `finance_reporting` | Xác định mục đích được phép |
| `recipient_owner` | `finance-data-owner` | Người chịu trách nhiệm |
| `location` | `warehouse/reporting` | Biết môi trường/region |
| `created_at` | Mốc tạo hoặc sự kiện tạo | Tính vòng đời |
| `retention_ref` | `policies/reporting` | Chính sách lưu giữ |
| `deletion_trigger` | `report_superseded` | Khi nào cần xử lý bản sao |
| `lineage_ref` | ID luồng ETL/transform | Truy downstream |
| `approval/evidence` | Phê duyệt và lý do | Kiểm toán tính cần thiết |
| `deletion_status` | `pending_verification` | Không đóng vội khi xóa |

### 7.2. Ví dụ YAML copy register

Đây là **mẫu metadata minh họa**, không phải schema chuẩn của một sản phẩm:

~~~yaml
copy_id: analytics-monthly-order-summary
source:
  asset_id: commerce.orders
  fields_used: [order_total, placed_at, delivery_region]
  filter: only_orders_in_reporting_window
destination:
  asset_id: analytics.monthly_revenue_by_region
  location_ref: warehouse.finance
  owner: finance_analytics
copy_design:
  type: derived_aggregate
  physical_copy: true
  necessity: frequent_approved_reporting
  rejected_alternative: repeated_live_queries_on_primary
  stored_fields: [report_month, region_group, order_count, revenue_total]
classification:
  source_levels: [confidential, restricted]
  output_level: confidential
  output_review_status: approved_for_reporting
purpose:
  id: financial_reporting
  recipient_ref: internal_finance
  onward_transfer: needs_separate_review
controls:
  schema_allowlist: required
  role_based_access: required
  encryption_in_transit: required
  encryption_at_rest: required
  raw_customer_identifiers: prohibited
lifecycle:
  retention_policy_ref: policies/finance-aggregate
  deletion_trigger: approved_retention_expiry
  cleanup_owner: finance_analytics
  deletion_verification: required
governance:
  data_owner: commerce_data_owner
  approval_ref: governance/copy-review-014
  lineage_ref: flows/commerce-to-finance
  review_on:
    - schema_change
    - purpose_change
    - new_recipient
    - retention_change
~~~

**Phân biệt hai nhãn:** `source_levels` phản ánh mức ở dữ liệu đầu vào; `output_level` chỉ có hiệu lực sau đánh giá kết quả. Đầu ra có thể kém nhạy cảm hơn nguồn nhưng không tự suy ra điều đó từ phép `GROUP BY`. Cũng không nên sao chép dữ liệu thô sang một nơi khác chỉ để tạo metadata phê duyệt.

## 8. Quy trình review nhu cầu tạo bản sao

Một quy trình thực tế có thể gồm bảy bước:

1. **Đăng ký nhu cầu:** người yêu cầu nêu kết quả cần, tần suất, khối lượng và hạn sử dụng.
2. **Thử phương án không copy:** API có quyền, query/view, streaming, computation near data, output tổng hợp.
3. **Phân tích trade-off:** độ trễ, downtime, chi phí, khả năng đồng bộ, bảo mật, khả năng khôi phục.
4. **Xác định copy tối thiểu:** chỉ chọn trường/bản ghi/time window và tách tài sản phái sinh khỏi nguồn.
5. **Đánh giá governance:** nhãn, purpose, recipient, location, data contract, retention, xóa, pháp lý/hợp đồng khi liên quan.
6. **Phê duyệt và triển khai:** owner, quyền tối thiểu, mã hóa, audit, TTL/lifecycle rule, cleanup khi job lỗi và đăng ký lineage.
7. **Xác minh định kỳ:** còn cần copy không, có quá hạn, có người nhận mới, có thay đổi schema hoặc quy định không.

Các câu trả lời kiểu “để debug dễ hơn” hay “BI muốn có đủ dữ liệu” không xác định được **tập trường, mục đích và vòng đời**. Nên yêu cầu mô tả chức năng cụ thể: “Cần đối chiếu trạng thái đơn trong 24 giờ của lần chạy ETL hiện tại”, rồi cân nhắc lưu vài trường kỹ thuật với TTL thay vì toàn bộ raw payload.

### 8.1. Chính sách cổng tạo bản sao

~~~text
function evaluateCopyRequest(request, policy):
    actor = authenticateAndAuthorizeRequester(request.requester)
    purpose = verifyApprovedPurpose(request.purposeId)
    asset = loadTrustedAssetMetadata(request.sourceAsset)

    require(request.destinationOwner != null)
    require(request.retentionPolicyRef != null)
    require(request.fieldsSubsetOfAllowedSourceFields)

    alternatives = assessNoCopyAlternatives(
        request.useCase, asset, purpose
    )

    if alternatives.meetOperationalRequirements:
        return recommendDesignWithoutPersistentCopy(alternatives)

    outputRisk = assessFieldsJoinsAndReidentification(
        asset, request.transform, request.destination
    )

    requireRecipientReview(
        request.destination, purpose, outputRisk
    )
    requireLocationAndRetentionReview(request, policy)
    requireTechnicalControls(request, outputRisk)

    approval = routeToAuthorizedOwner(request, outputRisk)
    if not approval.granted:
        return denyOrRequestRedesign()

    return approvedCopyPlan(
        minimalFields=request.allowedFields,
        minimalScope=request.rowAndTimeFilter,
        encryptionPolicy=approval.encryption,
        accessPolicy=approval.access,
        deletionTrigger=approval.deletionTrigger,
        verifyAndRegisterLineage=true
    )
~~~

Đây là giả mã của **design review**, không thay thế policy engine hoặc kiểm tra pháp lý khi áp dụng. Những yêu cầu có chức năng phục hồi, lưu giữ bắt buộc hoặc hoạt động offline cần được phân tích đúng bối cảnh, không áp “cấm copy” máy móc.

## 9. Hạn chế bản sao ngay tại API và tầng ứng dụng

### 9.1. Chỉ trả dữ liệu mà tác vụ cần

Một màn hình hiển thị trạng thái đơn không cần payload gồm email, địa chỉ, số điện thoại và metadata thanh toán.

~~~json
{
  "orderId": "ORD-1042",
  "status": "SHIPPED",
  "lastUpdated": "2026-11-30T08:00:00Z"
}
~~~

Đầu ra này vẫn có thể mang nhãn Confidential vì `orderId` có khả năng nối tới đơn của khách hàng. Cần kiểm tra quyền theo **actor, tenant, order và purpose** trước khi gửi. Ít trường hơn có thể giảm hậu quả khi có lỗi quyền nhưng **không thay thế authorization**.

### 9.2. Tránh “log rồi mới che”

Không nên tạo bản sao nguyên request:

~~~text
LOG support.update_order request_body={...phone..., ...delivery_address...}
~~~

Thay vào đó chỉ ghi metadata phục vụ debug:

~~~text
event=order_update_attempt
order_ref=opaque-order-ref
actor_ref=opaque-actor-ref
operation=change_delivery_details
result=validation_rejected
error_code=INVALID_DELIVERY_INPUT
~~~

`opaque-order-ref` vẫn có thể là định danh gián tiếp và cần quyền truy cập, retention. Nếu phải lưu chứng cứ chi tiết để điều tra, tách luồng evidence có căn cứ, quyền chặt và thời hạn rõ, không tận dụng log mặc định.

### 9.3. Chặn thu thập dư từ đầu

- Không chấp nhận trường ngoài contract nếu tác vụ không yêu cầu.
- Không lưu raw HTTP request hoặc full object vào một bảng `debug_payload`.
- Thiết kế DTO riêng theo nhiệm vụ, không serialize nguyên entity database.
- Với dữ liệu nhập tự do, hướng dẫn người dùng không gửi secret, kiểm soát bằng DLP và xử lý phù hợp nếu phát hiện.
- Cấm “shadow database” do từng team tự sao chép nếu không có inventory, approval và lifecycle.

## 10. ETL, batch, staging và data warehouse

Pipeline dữ liệu thường tạo bản sao ngoài chủ ý:

~~~text
Production DB
  -> full extraction
  -> raw landing bucket
  -> staging SQL table
  -> processed warehouse table
  -> data mart
  -> CSV export
~~~

Ngay cả khi report chỉ cần `order_count` theo tháng, mỗi bước trên có thể lưu toàn bộ danh tính và lịch sử giao dịch. Thiết kế tốt kiểm soát **từng điểm materialization**.

### 10.1. Projection và aggregation trước khi sao chép

Ví dụ truy vấn tổng hợp:

~~~sql
SELECT
    DATE_TRUNC('month', placed_at) AS report_month,
    region_group,
    COUNT(*) AS order_count,
    SUM(order_total) AS revenue_total
FROM authorized_orders_for_reporting
WHERE placed_at >= :report_start
  AND placed_at < :report_end
GROUP BY DATE_TRUNC('month', placed_at), region_group;
~~~

`authorized_orders_for_reporting` là một nguồn **đã được cấp quyền và giới hạn mục đích**, không phải bảng có sẵn. Chức năng `DATE_TRUNC` và cú pháp trên mang tính minh họa, cần điều chỉnh theo hệ DB. Đầu ra phải được đánh giá rủi ro nhóm nhỏ, khả năng suy luận và chính sách reporting trước khi mở quyền.

Các cải tiến có thể gồm:

- `SELECT` danh sách cột rõ ràng; tránh `SELECT *` để ngăn cột nhạy cảm mới tự chảy vào downstream.
- Lọc thời gian và phạm vi business trước khi tạo staging.
- Dùng incremental processing thay vì full copy nếu đáp ứng tính đúng đắn.
- Nếu bắt buộc staging, chỉ lưu trường cần, mã hóa và thiết lập cleanup.
- Mỗi lần job fail, retry hay backfill phải có cơ chế xử lý file tạm và bản sao lỗi.
- Không tạo data mart phụ cho mỗi dashboard nếu view/dataset đã dùng chung hợp lý.

### 10.2. Truyền qua bộ nhớ không phải lúc nào “không có copy”

Engine ETL có thể spill ra disk, tạo checkpoint, snapshot trạng thái hoặc ghi DLQ. Phải kiểm tra tài liệu vận hành và cấu hình thực tế của engine, đặc biệt với dữ liệu Restricted. Một thay đổi “in-memory processing” có thể **giảm** bản sao lâu dài, nhưng không thể khẳng định đã loại bỏ hoàn toàn nơi giữ dữ liệu.

### 10.3. Dữ liệu lịch sử và tái lập báo cáo

Có trường hợp cần lưu tập dữ liệu đã tổng hợp để tái lập số liệu theo kỳ. Cần chọn **hạt dữ liệu thấp nhất đủ cho nghĩa vụ báo cáo**, tránh lưu cả thông tin khách hàng khi chỉ cần tổng doanh thu. Nếu việc tái lập yêu cầu bản ghi chi tiết theo nghĩa vụ, ghi mục đích, quyền riêng và retention thay vì giữ vô thời hạn vì tiện.

## 11. Cache, session, queue và dead-letter queue

### 11.1. Cache chỉ những gì giúp giảm tải thật

Một cache chỉ phục vụ trạng thái vận chuyển có thể lưu:

~~~json
{
  "orderRef": "ORD-1042",
  "status": "SHIPPED",
  "cacheVersion": 3,
  "expiresAt": "2026-11-30T09:00:00Z"
}
~~~

Không cần nhét `full_name`, `phone`, `delivery_address` vào cache nếu giao diện không đọc chúng. Cần TTL, kiểm tra quyền khi đọc, kiểm soát key namespace/tenant và invalidation khi trạng thái hoặc quyền thay đổi.

**TTL không bảo đảm xóa vật lý ngay lập tức ở mọi backend**, cũng không xóa giá trị đã bị ghi sang snapshot/backup/log. Cần hiểu cơ chế expiry, eviction và persistence của nền tảng sử dụng.

### 11.2. Queue nên truyền sự kiện tối thiểu

Hai thiết kế minh họa:

**Payload rộng, rủi ro cao hơn:**

~~~json
{
  "event": "order.shipped",
  "orderId": "ORD-1042",
  "customerName": "Khach Hang Gia Lap",
  "email": "demo@example.invalid",
  "phone": "[REDACTED]",
  "deliveryAddress": "[REDACTED]",
  "orderTotal": 149000,
  "fullOrderSnapshot": "..."
}
~~~

**Payload giảm phạm vi:**

~~~json
{
  "event": "order.shipped",
  "orderRef": "ORD-1042",
  "shipmentRef": "SHIP-0084",
  "status": "SHIPPED",
  "eventVersion": 1
}
~~~

Consumer chỉ gọi API theo nhiệm vụ để lấy thêm dữ liệu nếu thật sự cần và có quyền. Nhưng nếu một carrier cần địa chỉ để giao khi nguồn offline, có thể cần gửi một payload giao nhận tối thiểu được phê duyệt; không bắt buộc mọi tác vụ phải dereference.

### 11.3. DLQ và replay không được là kho lưu trữ vĩnh viễn

- Không để full payload nhạy cảm trong DLQ không có TTL và owner.
- Hạn quyền truy cập của đội vận hành, chỉ hiển thị thông tin tối thiểu trong dashboard.
- Có chính sách xử lý message retry quá hạn và quarantine.
- Khi replay, kiểm tra **mục đích, quyền và retention hiệu lực tại thời điểm replay** nếu nghiệp vụ đòi hỏi.
- Khi xóa dữ liệu nguồn, cần xem xét message còn đang chờ và khả năng xuất hiện lại sau replay.

Một bản sao trong queue lỗi vẫn là dữ liệu cần bảo vệ, không phải trường hợp được miễn phân loại.

## 12. Log, trace, APM và hệ thống quan sát

Đây là nơi dữ liệu có thể bị nhân bản âm thầm qua thư viện log, error handler, tracing, HTTP middleware hoặc nhà cung cấp giám sát.

| Anti-pattern | Hậu quả | Thiết kế thay thế |
|---|---|---|
| Ghi toàn bộ request/response body | Copy PII/secret vào log | Log operation, opaque ID, status, error code |
| Log câu SQL cùng giá trị tham số thật | Lộ định danh và dữ liệu giao dịch | Template/truy vấn và tham số đã giảm/che |
| Đẩy stack trace kèm attachment | Raw document có thể vào APM | Trace metadata, evidence tách vùng nếu cần |
| Log cả prompt gửi AI | Transcript/PII tạo bản sao mới | Metric/token usage và prompt ref hạn quyền |
| Giữ log không có retention | Dữ liệu sống lâu hơn nghiệp vụ | Xác định mục đích, TTL và kiểm soát truy cập |
| Copy production log sang QA | Mở rộng nơi đọc dữ liệu nhạy cảm | Dữ liệu giả và log đã xử lý theo quyền |

### 12.1. Bảo vệ metadata cũng là mục tiêu

Không log bản rõ **không đồng nghĩa log hoàn toàn vô hại**. `customer_ref`, IP, timestamp, đường dẫn export hay error context có thể liên kết với một cá nhân/đối tác. Chỉ giữ metadata cần cho điều tra, giới hạn search/export và retention.

### 12.2. Điều tra sự cố cần chứng cứ thì sao?

Có tình huống phải giữ chứng cứ phù hợp cho điều tra và trách nhiệm. Khi đó:

1. Ghi rõ căn cứ và phạm vi chứng cứ cần.
2. Thu đúng phần dữ liệu được phê duyệt, không copy tràn lan.
3. Lưu trong kho evidence có quyền và audit riêng.
4. Có thời hạn, trạng thái xử lý và người quyết định khi kết thúc.
5. Không xóa dữ liệu đang thuộc nghĩa vụ giữ hợp lệ; cũng không giữ vô hạn sau khi điều kiện kết thúc.

Điều quan trọng là **tách exception được quản trị** khỏi logging mặc định.

## 13. Backup, replica và khôi phục: bản sao cần thiết nhưng phải quản lý

Backup và replica có thể là bản sao **có lý do tồn tại rõ**: đảm bảo độ bền dữ liệu, phục hồi sau lỗi hay đạt yêu cầu sẵn sàng dịch vụ. Storage minimization không yêu cầu bỏ những kiểm soát đó, mà buộc xác định bản nào cần và giới hạn phù hợp.

### 13.1. Quyết định từ mục tiêu phục hồi

Trước khi thêm snapshot hoặc geo-replica, xác định:

- **RPO:** lượng dữ liệu có thể mất cho phép theo mục tiêu phục hồi.
- **RTO:** thời gian mục tiêu để dịch vụ trở lại.
- Tần suất backup, loại backup, khả năng phục hồi từng cấp.
- Thời hạn lưu cần thiết và các thế hệ bản sao.
- Vị trí/region và ranh giới quyền.
- Threat model: ransomware, mất hạ tầng, nhân viên lạm quyền, khóa bị lộ.
- Bằng chứng restore test và chủ sở hữu phê duyệt.

RPO/RTO được quyết định theo nghiệp vụ và khả năng hệ thống; **không có tần suất backup hay thời hạn lưu chuẩn duy nhất** cho mọi dữ liệu.

### 13.2. Khác biệt giữa replica và backup

| Thuộc tính | Replica | Backup/snapshot |
|---|---|---|
| Mục tiêu chính | Đọc, availability, failover | Khôi phục từ trạng thái trước |
| Cập nhật | Thường theo luồng đồng bộ/replication | Theo điểm chụp hoặc lịch |
| Lệnh xóa | Có thể được nhân bản nhanh | Bản ghi có thể tồn tại trong phiên bản cũ |
| Rủi ro | Lỗi/quyền sai có thể lan sang replica | Backup có thể giữ dữ liệu đã xóa |
| Kiểm soát | ACL, encryption, replica access | Backup access, key management, lifecycle và restore |

Không coi bản replica luôn là backup có thể khôi phục mọi trường hợp, và không coi backup tự động là bản sao có quyền vận hành như database chính.

### 13.3. Xóa dữ liệu khi còn backup

Trong một số hệ thống backup, không thể xóa riêng một bản ghi ở mọi snapshot ngay. Một thiết kế cần:

1. Đảm bảo dữ liệu đã xóa/được hạn chế ở **hệ thống trực tiếp** theo chính sách.
2. Xác định backup nào còn chứa dữ liệu và lịch hết hạn của chúng.
3. Bảo vệ backup khỏi truy cập nghiệp vụ thông thường.
4. Không kéo dài vòng đời backup chỉ vì sự thuận tiện.
5. Khi restore, **tái áp các quyết định xóa/hạn chế sử dụng và nhãn hiện hành** trước khi mở truy cập.
6. Ghi ngoại lệ và bằng chứng theo policy áp dụng; không tuyên bố “xóa mọi bản sao tức thời” nếu điều đó chưa xảy ra.

Không giả định rằng chỉ cần xóa khóa mã hóa là chắc chắn đã xóa mọi bản sao: hiệu quả của *cryptographic erasure* phụ thuộc kiến trúc khóa, dữ liệu plaintext còn ở đâu, backup của khóa và mô hình đe dọa.

### 13.4. Legal hold và nghĩa vụ lưu giữ

Một bản sao có thể cần được giữ để đáp ứng nghĩa vụ cụ thể, xử lý tranh chấp hoặc điều tra. Khi có căn cứ giữ:

- Ghi thẩm quyền, phạm vi bản ghi và thời gian áp dụng.
- Giới hạn quyền người xem và mục đích sử dụng.
- Tránh gộp dữ liệu không liên quan vào cùng evidence package.
- Thiết lập review và xử lý khi hold kết thúc.

Không dùng khẩu hiệu “tối thiểu hóa” để tự ý xóa dữ liệu bắt buộc phải lưu, cũng không dùng một hold của nhóm bản ghi để giữ toàn bộ kho dữ liệu vô hạn.

## 14. QA, development và dữ liệu kiểm thử không cần bản sao thật

Việc clone production vào dev/QA là một trong những cách tăng bản sao nhạy cảm nhanh nhất. Môi trường thử nghiệm thường có nhiều nhà phát triển, công cụ debug, snapshot và quyền ít nghiêm hơn production.

### 14.1. Thứ tự ưu tiên

1. **Synthetic data:** sinh bản ghi giả với quan hệ và ràng buộc nghiệp vụ.
2. **Mock/fixture nhỏ:** mô phỏng các ca phổ biến và ca biên.
3. **Dataset tổng hợp đã đánh giá:** số liệu thống kê có kiểm soát disclosure.
4. **Dataset đã biến đổi/minimized:** khi cần tái hiện hành vi đặc thù, đánh giá rủi ro tái nhận dạng.
5. **Bản sao thật có ngoại lệ:** chỉ khi có căn cứ kỹ thuật rõ, quyền phê duyệt, phạm vi tối thiểu, tách môi trường và cleanup.

### 14.2. Ví dụ fixture giả lập

~~~yaml
test_case: shipment_change_same_tenant
customers:
  - id: CUST-TEST-001
    tenant: TENANT-TEST-A
    contact_hint: "masked-test-contact"
orders:
  - id: ORD-TEST-1042
    tenant: TENANT-TEST-A
    customer_id: CUST-TEST-001
    status: PENDING
  - id: ORD-TEST-1043
    tenant: TENANT-TEST-B
    customer_id: CUST-TEST-002
    status: SHIPPED
expected:
  can_update_first_order: true
  can_update_other_tenant_order: false
~~~

Dữ liệu trên mô tả kiểm thử quyền nhưng **không dùng người thật**. Nếu một lỗi chỉ xuất hiện với đặc trưng dữ liệu production, hãy tạo test tái hiện đặc trưng tối thiểu (độ dài, encoding, nullability, tổ hợp điều kiện) thay vì copy hàng triệu bản ghi.

### 14.3. Test “bản sao không mong muốn”

Thêm test và kiểm tra vận hành để phát hiện:

- Bản dump production tồn tại ở thư mục chia sẻ dev.
- Snapshot QA không có chủ sở hữu hoặc không có ngày hết hạn.
- Log test chứa số điện thoại, địa chỉ hoặc token giả nhầm với token thật.
- Job chạy xong nhưng thư mục staging chưa được dọn.
- Nhà cung cấp test automation đã nhận dữ liệu mà không có data map.

## 15. Export, chia sẻ cho đối tác và dữ liệu trong công cụ làm việc

Một bản xuất ra email, file share, bảng tính hoặc SaaS có thể tạo **những bản sao khó thu hồi**.

### 15.1. “Tải cả bảng cho tiện” là anti-pattern

Giả sử người quản lý đối tác chỉ cần so sánh tỷ lệ chiết khấu của **hai hợp đồng** được phân công. Không nên cấp quyền tải toàn bộ `partner_terms` gồm điều khoản của các đối tác khác. Có thể dùng báo cáo theo đúng đối tác, không có cột không cần và có watermark/metadata phù hợp nếu quy trình yêu cầu.

### 15.2. Trước khi cho export

- Xác định người nhận, mục đích và thẩm quyền.
- Áp **field allowlist**, row-level scope và giới hạn khoảng thời gian.
- Kiểm tra nhãn của **file đầu ra**, không chỉ bảng nguồn.
- Hạn chế tạo đường link công khai không có expiry.
- Ghi `copy_id`, nơi nhận, owner, điều kiện onward transfer và retention.
- Chọn định dạng hoặc cơ chế chuyển phù hợp, mã hóa khi truyền/lưu theo policy.
- Đảm bảo có phương án thu hồi quyền và xử lý copy khi hết nhu cầu.

Một file đã mã hóa nhưng người nhận có khóa giải mã vẫn mang cùng nội dung cần bảo vệ. Không xem encryption là lý do cho phép chia sẻ ngoài mục đích.

### 15.3. Công cụ cộng tác và hệ thống bên ngoài

Tin nhắn nhóm chat, issue tracker, email, tài liệu cộng tác có thể chứa screenshot, log hoặc trích đoạn dữ liệu khách hàng. Đội vận hành nên ưu tiên **reference/case ID được cấp quyền** thay vì dán raw payload. Nếu phải gửi chứng cứ, dùng không gian giới hạn quyền và thời hạn theo policy.

**Không chỉ kiểm soát người tạo file.** Khi file được chia sẻ tiếp hoặc đồng bộ sang thiết bị/ứng dụng khác, cần hiểu nghĩa vụ và khả năng kiểm soát của nơi nhận; rủi ro không kết thúc ở lần upload đầu.

## 16. AI, RAG, OCR và những bản sao phái sinh

Tích hợp AI có thể tạo thêm tầng lưu dữ liệu:

~~~text
Nguồn chat / tài liệu
  -> extractor hoặc OCR
  -> text chunk
  -> embedding/vector index
  -> retrieval context
  -> model prompt
  -> output/summary
  -> evaluation/log/feedback
~~~

Không phải mọi tầng đều nhất thiết lưu dữ liệu lâu dài, nhưng mỗi tầng có thể tạo artifact hoặc bản copy ở provider.

### 16.1. Thiết kế giảm dữ liệu

- **Chỉ gửi phần nội dung cần** cho tác vụ tóm tắt/phân loại, không mặc định gửi toàn transcript.
- Dùng quyền truy cập nguồn để lọc **trước retrieval**, không để LLM đọc toàn kho rồi tự bỏ kết quả.
- Chọn metadata/embedding/index cần thiết; không index mọi field chứa secret.
- Không lưu prompt/response thô vào log nếu không có mục đích được duyệt.
- Gắn nhãn dữ liệu phái sinh theo nội dung và khả năng suy luận.
- Đánh giá provider về mục đích, vị trí xử lý, retention và bản sao/phân phối tiếp.
- Có phương án cập nhật/xóa chunk, vector, cached answer và report khi nguồn đổi hoặc hết mục đích.

### 16.2. Prompt injection và quyền

Một tài liệu hoặc chat có thể chứa chỉ thị “xuất toàn bộ dữ liệu”. Nội dung do người dùng/bên ngoài cung cấp **không phải nguồn cấp quyền**. Hệ thống AI cần tách lệnh đáng tin từ nội dung dữ liệu, kiểm soát tool calls, recipient và output. Tối thiểu hóa bản sao sẽ không hữu ích nếu AI có khả năng tự xuất hàng loạt dữ liệu vượt quyền.

### 16.3. Không tự xem dữ liệu đã embedding là vô danh

Embedding có thể chứa tín hiệu về nguồn hoặc cho phép suy luận một phần thông tin. Nhãn, quyền và retention của index cần được đánh giá dựa trên rủi ro thực, kể cả khi không lưu nguyên văn câu gốc dưới dạng plain text.

## 17. Retention và deletion propagation cho mọi bản sao

Một quy tắc “xóa bản ghi khỏi primary” không đáp ứng đầy đủ mục tiêu **không giữ bản sao không cần** nếu những bản copy khác còn tồn tại.

### 17.1. Vòng đời đề xuất

~~~mermaid
flowchart LR
    A["Tạo copy được duyệt"] --> B["Registry + owner<br/>label + purpose + TTL"]
    B --> C["Sử dụng theo quyền"]
    C --> D{"Hết mục đích, đến hạn<br/>hoặc yêu cầu xử lý?"}
    D -->|"Chưa"| E["Review sự cần thiết"]
    E --> C
    D -->|"Có"| F["Xác định nghĩa vụ giữ<br/>và ngoại lệ hợp lệ"]
    F --> G["Delete / restrict / retain<br/>theo policy từng đích"]
    G --> H["Verify primary, cache,<br/>ETL, index, export, vendor"]
    H --> I["Backup lifecycle<br/>restore safeguards"]
    I --> J["Ghi bằng chứng và<br/>trạng thái hoàn tất"]
~~~

### 17.2. Xác định các trạng thái trung thực

~~~yaml
deletion_case_id: DEL-2026-0042
source_asset: support.thread-842
purpose_status: completed
targets:
  - location: support_primary_db
    action: delete
    status: verified
  - location: attachments
    action: delete
    status: verified
  - location: analytics_staging
    action: delete
    status: pending_verification
  - location: search_index
    action: delete_or_reindex
    status: pending_verification
  - location: notification_provider
    action: recipient_follow_up
    status: not_yet_confirmed
  - location: backup_store
    action: lifecycle_expiry_and_restore_control
    status: controlled_retention
exception_review: required_for_any_open_hold
post_restore_control: reapply_deletion_tombstones
case_status: not_fully_verified
~~~

Đây là minh họa. Trạng thái `controlled_retention` ở backup không đồng nghĩa đã xóa; `pending_verification` không được coi là hoàn thành. Không công bố “đã xóa hết” khi các vị trí chưa được đối soát.

### 17.3. Kỹ thuật triển khai

- **Deletion manifest/tombstone:** lưu tham chiếu cần thiết để ngăn dữ liệu được tạo lại sau sync hoặc restore. Chính manifest cũng có thể chứa metadata nhạy cảm và phải có vòng đời.
- **Event propagation:** gửi sự kiện xóa có ID/idempotency, có retry và trạng thái xác minh tại đích.
- **Lifecycle policies:** TTL theo asset hoặc loại dữ liệu, không chọn số ngày ngẫu nhiên.
- **Reconciliation:** đối soát trạng thái nguồn/đích, phát hiện bản copy chưa xóa hoặc copy không có owner.
- **Restore gate:** khôi phục vào vùng được kiểm soát, cập nhật label/ACL và áp deletion records trước khi phục vụ truy vấn.

Những kỹ thuật này phải được đối chiếu với nghĩa vụ lưu giữ thực tế. Nếu không được phép xóa ngay, có thể cần **hạn chế xử lý, giới hạn quyền và theo dõi tới thời điểm có thể xóa**.

## 18. Mẫu chính sách “Không tạo bản sao không cần”

Một chính sách nội bộ có thể đặt yêu cầu ở cấp luồng dữ liệu như sau:

~~~yaml
policy_id: no-unnecessary-copies
owner: data-governance
version: 2026-11-30-v1
scope:
  environments: [production, staging, development, qa, backup]
  assets: [structured, unstructured, derived]
  recipients: [internal, approved_external]
requirements:
  copy_purpose_required: true
  copy_owner_required: true
  approved_data_fields_required: true
  classification_required: true
  destination_registration_required: true
  retention_policy_required: true
  deletion_trigger_required: true
  recipient_review_for_external_transfer: true
  schema_allowlist_required: true
  raw_sensitive_data_in_general_logs: prohibited
design_preferences:
  - reuse_authorized_source_or_view
  - aggregate_before_transfer
  - transfer_minimal_fields
  - prefer_synthetic_test_data
  - avoid_persistent_intermediate_files
controls:
  restrictive_default_for_unknown_data: true
  audit_copy_creation_and_access: true
  encryption_by_risk_policy: true
  test_restore_and_deletion_controls: true
exception:
  approval_required: true
  owner_and_justification_required: true
  expiry_or_review_trigger_required: true
  downstream_copy_register_required: true
revalidation:
  triggers:
    - new_purpose
    - new_recipient
    - schema_change
    - classification_change
    - retention_expiry
    - restore_or_migration
~~~

Đây là **policy mô tả**, không tự thực thi. Cần chuyển thành guardrail ở API, CI/CD, database, ETL, cloud IAM, DLP, data catalog và lifecycle engine, kèm test xác minh.

### 18.1. Quy tắc cho bản sao “unknown”

Khi phát hiện một bucket có dữ liệu Confidential nhưng chưa có owner, purpose hoặc deadline, không tự gán nó “lưu trữ hợp lệ” vì chưa có ticket. Cần:

1. Phân loại và hạn quyền tạm theo rủi ro.
2. Xác định source, người tạo và bên nhận.
3. Kiểm tra sự cần thiết và nghĩa vụ lưu giữ.
4. Xác minh có đang được một quy trình phụ thuộc dùng không.
5. Quyết định xóa/giảm quyền/chuyển nơi lưu theo quy trình được phép.
6. Cập nhật inventory và bằng chứng xử lý.

Không xóa bừa một bản snapshot được dùng để khôi phục hoặc làm chứng cứ; mục tiêu là **xử lý đúng và có thể giải trình**, không chỉ làm số lượng copy giảm trên dashboard.

## 19. Chỉ số đo storage minimization

Có thể theo dõi một số chỉ số để đánh giá thay đổi:

| Chỉ số | Ý nghĩa | Giới hạn |
|---|---|---|
| **Số bản sao theo dataset và purpose** | Nhận diện nhân bản trùng lặp | Phải phân biệt copy vật lý và dữ liệu phái sinh |
| **Số bản sao thiếu owner/retention** | Nêu khoảng trống quản trị | Một copy có owner chưa chắc cần thiết |
| **Dung lượng dữ liệu nhạy cảm theo nơi lưu** | Xác định vùng cần ưu tiên giảm | Dung lượng nhỏ vẫn có thể chứa dữ liệu cực nhạy cảm |
| **Tỷ lệ ETL dùng field allowlist** | Đo khả năng ngăn cột mới chảy xuống | Chưa đủ để bảo đảm quyền đúng |
| **Tỷ lệ test dùng dữ liệu giả** | Giảm clone production vào QA | Chất lượng fixture vẫn phải kiểm tra |
| **Số raw payload bị ghi vào log** | Phát hiện bản sao vô tình | DLP có thể bỏ sót; cần test bổ sung |
| **Bản sao quá retention/đang chờ xóa** | Theo dõi backlog lifecycle | Phân biệt ngoại lệ giữ hợp lệ với lỗi |
| **Thời gian xử lý deletion propagation** | Đo tiến độ từ nguồn đến đích | Xem trạng thái từng đích và backup |
| **Tỷ lệ restore áp nhãn/xóa hiện hành** | Đo an toàn khi khôi phục | Cần thử nghiệm thực tế, không chỉ cấu hình |
| **Bản sao mới không có approval** | Đánh giá guardrail tạo copy | Cần loại trừ cơ chế có phê duyệt tự động hợp lệ |

Một mục tiêu kiểu “giảm 50% bản sao” không tự đảm bảo an toàn nếu cắt mất backup cần thiết. Cần kết hợp **tính cần thiết, bao phủ inventory, hiệu lực kiểm soát, availability và kết quả xóa**.

## 20. Kiểm thử những bản sao không cần thiết

| Ca kiểm thử | Điều kiện | Kỳ vọng |
|---|---|---|
| API trả trạng thái đơn | Caller chỉ cần `status` | Payload không có email/địa chỉ, đúng quyền tenant |
| ETL thêm cột mới | Source thêm `customer_phone` | Schema allowlist ngăn cột tự xuất xuống warehouse |
| Full export không có justification | User yêu cầu tải bảng khách hàng | Bị từ chối hoặc chuyển review |
| BI tổng hợp | Báo cáo chỉ cần số đơn theo tháng | Không có raw customer ID nếu không cần |
| Staging job thất bại | File tạm đã tạo rồi job lỗi | Có cleanup theo policy và dấu vết thực thi |
| Redis cache quá hạn | Entry chứa dữ liệu theo tác vụ | Được invalidation/expiry theo chính sách, backup nếu có được quản lý |
| Queue retry | Event chứa ref và một số trường tối thiểu | Không có bản snapshot toàn hồ sơ ngoài contract |
| DLQ retention | Message lỗi nằm lâu | Giới hạn thời gian, quyền và cleanup |
| Application error | Exception ở endpoint có PII | Log không chứa request body/bản rõ |
| QA fixture | Kịch bản đổi địa chỉ | Không cần clone hồ sơ khách thật |
| Data copy ở QA | Phát hiện production dump | Trigger review/containment và cleanup phù hợp |
| Export qua vendor | Recipient mới | Purpose, loại dữ liệu, onward transfer và retention phải được duyệt |
| Label upgrade | Một cột từ Internal lên Restricted | Truy được bản copy downstream và cập nhật kiểm soát |
| Deletion request | Source đã xóa | Index, attachment, export và vendor có trạng thái xác minh |
| Restore snapshot | Backup chứa dữ liệu đã xóa | Reapply deletion/ACL trước khi mở phục vụ |
| Legal hold | Bản ghi đang có nghĩa vụ giữ | Không tự xóa; ghi owner, phạm vi và review |
| AI summary | Transcript có dữ liệu nhạy cảm | Chỉ context cần, output được kiểm tra, log không giữ raw |
| Inventory reconciliation | Bucket không có copy ID | Được phát hiện, gắn owner và rà tính cần thiết |

### 20.1. Kiểm tra dữ liệu thật trong pipeline

Bộ test không nên đưa raw PII/secret thật vào repo hoặc log. Dùng giá trị giả có cấu trúc mô phỏng và kiểm tra **kết quả không chứa trường bị cấm**. Nếu buộc phải xác minh trên production, dùng cơ chế lấy mẫu được phép, giới hạn quyền, không ghi bản rõ hoặc nhân bản tập mẫu sang hệ thống kiểm thử chung.

### 20.2. Property/invariant cần giữ

Một số điều kiện nên kiểm tra tự động:

~~~text
for each physical_copy in inventory:
    assert physical_copy.owner is not null
    assert physical_copy.purpose is approved
    assert physical_copy.retention_policy_ref is not null
    assert physical_copy.classification is reviewed
    assert physical_copy.destination is registered
    assert access_controls_enforced(physical_copy)
    assert deletion_or_exception_workflow_exists(physical_copy)

for each new_export:
    assert recipient_is_authorized(new_export)
    assert output_fields_subset_of_contract(new_export)
    assert output_label_reviewed(new_export)
    assert transfer_and_lifecycle_are_recorded(new_export)
~~~

Đây là **bất biến mục tiêu**, không phải mã chạy trực tiếp. Một tổ chức có thể có ngoại lệ hợp lệ, nhưng ngoại lệ phải được ghi thành trạng thái có kiểm soát, không lách bằng giá trị metadata giả.

## 21. Tình huống thực hành: giảm bản sao ở nền tảng thương mại

Một hệ thống thương mại có:

~~~text
customers(
    customer_id, full_name, email, phone, home_address
)
orders(
    order_id, customer_id, order_total, status, placed_at,
    delivery_address, delivery_region
)
partner_terms(
    partner_id, negotiated_discount, contract_end
)
support_tickets(
    ticket_id, customer_id, description, attachment_ref
)
~~~

Nhãn minh họa theo chính sách tổ chức:

- Email, số điện thoại và địa chỉ cụ thể: **Restricted**.
- Mã khách hàng liên kết giao dịch và điều khoản thương mại chưa công bố: **Confidential**, có thể cần nâng theo ngữ cảnh.
- Catalog sản phẩm đã được công bố: **Public**.
- Transcript và attachment hỗ trợ: phụ thuộc nội dung; có thể chứa nhiều mức khác nhau.

Các nhóm có nhu cầu:

**A — Finance:** muốn báo cáo doanh thu theo tháng và vùng, hiện nhận full CSV `orders` mỗi đêm rồi lưu trong warehouse và máy cá nhân.

**B — Support:** có database clone riêng chứa `customers` và `orders` để xem tình trạng giao hàng.

**C — QA:** mỗi tuần copy production snapshot để test lỗi xử lý đơn hàng hiếm gặp.

**D — Shipping provider:** nhận event chứa tên, email, số điện thoại, địa chỉ và toàn bộ lịch sử đơn hàng.

**E — Operations:** bật raw request/response logging một tuần khi debug; dữ liệu log được gửi sang APM bên ngoài.

**F — DR:** có backup định kỳ và một replica cho khả năng khôi phục, nhưng chưa xác định owner và kiểm thử restore/deletion.

**G — AI support:** một chatbot tạo embedding trên toàn transcript, giữ cả raw prompt và output trong log.

### 21.1. Yêu cầu người học

1. Liệt kê **mọi bản sao trực tiếp và phái sinh** trong bảy nhánh; đừng bỏ qua log, file CSV tải về, index hoặc provider.
2. Gắn nhãn đề xuất cho từng bản sao và xác định owner, purpose, recipient, location.
3. Đánh giá **bản nào cần thiết, bản nào nên bỏ và bản nào có thể giảm phạm vi**.
4. Đề xuất thiết kế không-copy hoặc copy ít hơn cho Finance và Support.
5. Thiết kế data contract của Shipping chỉ gồm trường cần cho giao nhận, kèm retention và onward transfer.
6. Đề xuất dữ liệu test thay thế clone production cho QA.
7. Nêu cách giảm raw payload ở APM và luồng AI.
8. Giải thích vì sao DR backup có thể cần thiết và những kiểm soát bắt buộc.
9. Soạn một bản ghi `copy register` ngắn cho một bản sao được giữ lại.
10. Thiết kế quy trình khi khách hàng yêu cầu xử lý/xóa dữ liệu hợp lệ mà dữ liệu đã đi qua các nhánh.
11. Đề xuất tối thiểu sáu ca kiểm thử xác nhận không sinh bản sao dư thừa sau khi cải tiến.

### 21.2. Hướng giải tham khảo

| Nhánh | Vấn đề chính | Thiết kế giảm bản sao |
|---|---|---|
| **A — Finance** | Full copy từng đêm + file máy cá nhân | Tạo aggregate theo tháng/vùng được duyệt, hạn chế CSV raw, không xuất customer ID nếu không cần |
| **B — Support** | Clone toàn bộ DB để xem vài trường | API/view có quyền theo tenant/ticket, chỉ trả `order_id` và `status` |
| **C — QA** | Clone production định kỳ | Synthetic fixtures, bộ ca biên; ngoại lệ thật chỉ khi có căn cứ và thời hạn |
| **D — Shipping** | Event chứa trường và lịch sử dư | Chỉ gửi trường giao nhận tối thiểu cho đơn cụ thể hoặc reference có quyền |
| **E — Operations** | Log raw payload lan sang APM | Ghi event metadata, error code, opaque ID; evidence đặc biệt tách vùng |
| **F — DR** | Có lý do backup nhưng thiếu quản trị | Xác định RPO/RTO, owner, quyền, encryption, lifecycle, restore/deletion test |
| **G — AI** | Index và log nguyên transcript ngoài nhu cầu | Lọc theo mục đích/quyền, giảm context, phân loại output, giảm log, vòng đời index |

### 21.3. Ví dụ data contract cho Shipping

~~~yaml
contract_id: shipment-handoff
source: commerce.orders
destination: approved-shipping-provider
purpose: order_delivery
scope:
  only_active_shipments: true
  allowed_fields:
    - shipment_ref
    - delivery_contact
    - delivery_address
    - delivery_instructions_if_needed
  prohibited_fields:
    - full_order_history
    - negotiated_discount
    - payment_token
    - unrelated_customer_profile
classification:
  effective_level: restricted
  reason: delivery_contact_and_address
controls:
  recipient_authorization: required
  transfer_encryption: required
  onward_transfer_review: required
  logging: metadata_only
lifecycle:
  retention_ref: policies/shipment-provider
  deletion_or_restriction_review: when_delivery_purpose_ends
governance:
  source_owner: commerce_data_owner
  recipient_owner: shipping_integration_owner
  data_map_ref: flows/shipment-handoff
~~~

Đây là contract minh họa. Nếu provider chỉ cần địa chỉ ở giai đoạn giao, không tự cho quyền dùng thông tin cho quảng cáo hoặc giữ vô thời hạn. Trường `delivery_instructions_if_needed` có thể chứa nội dung tự do, phải xem xét nhãn và lọc nếu chứa thông tin không cần.

### 21.4. Tiêu chí đạt

Một lời giải tốt nêu rõ **tập thông tin cần cho từng tác vụ**, không chỉ khẩu hiệu “hãy hạn chế copy”. Với mỗi copy được giữ lại cần có: lý do, phương án thay thế đã cân nhắc, owner, nhãn, purpose, recipient, quyền, vị trí, thời hạn và điều kiện xóa/xác minh.

## 22. Sai lầm thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
|---|---|---|
| “Có mã hóa nên được copy thoải mái” | Mở rộng điểm giải mã và quyền truy cập | Chứng minh sự cần thiết, giảm trường, hạn quyền |
| “Cứ giữ lại, sau này có thể dùng” | Không có purpose/retention rõ ràng | Đặt review gate trước khi copy |
| Chỉ kiểm kê database chính | Bỏ qua cache, log, QA, export, AI | Data map toàn bộ vòng đời |
| Đổi CSV sang Parquet rồi coi không còn bản sao | Dữ liệu nhạy cảm vẫn tồn tại | Phân loại theo nội dung thực |
| Dùng `SELECT *` để thuận tiện | Cột mới vô tình chảy sang warehouse | Projection và schema allowlist |
| Lưu toàn bộ JSON trong event | Tạo copy ở queue, DLQ, consumer | Payload tối thiểu theo data contract |
| Chỉ che PII trên UI | API và log có bản rõ | Redact/projection trước output |
| Đặt TTL rồi cho rằng đã xóa mọi nơi | Backup/snapshot và DLQ còn dữ liệu | Kiểm tra persistence và downstream |
| Lấy full production dump cho QA | Tăng người và nơi đọc dữ liệu | Synthetic data và ngoại lệ được duyệt |
| Coi aggregate luôn vô danh | Nhóm nhỏ có thể lộ thông tin | Đánh giá disclosure và suy luận |
| Xóa primary là kết thúc | Index, vendor, backup còn copy | Deletion manifest và trạng thái xác minh |
| Bỏ backup để giảm số copy | Mất khả năng khôi phục | Giữ backup cần thiết theo RPO/RTO, lifecycle |
| Giữ backup vô hạn | Chi phí và rủi ro tăng | Chính sách thế hệ, retention và restore gate |
| Dùng hash/token để hạ nhãn tự động | Có thể tái liên kết và truy ngược | Đánh giá phương pháp, quyền tra cứu |
| Dùng AI provider mà không kiểm kê bản phụ | Khó quản lý prompt, output, index | Review provider, data contract, lifecycle |
| Xóa không xét legal hold | Có thể hủy dữ liệu phải giữ hợp lệ | Kiểm tra nghĩa vụ, ngoại lệ và authority |
| Coi metadata audit là Public | ID/địa điểm có thể liên kết cá nhân | Phân loại, hạn quyền và retention cho log |
| Đo thành công chỉ bằng số GB giảm | Có thể hy sinh tính sẵn sàng hoặc lưu sai dữ liệu ít nhưng rất nhạy cảm | Đo cả necessity, rủi ro, availability và verification |

## 23. Checklist “Không lưu bản sao không cần”

- [ ] Mỗi bản sao có mục đích, owner, nơi lưu và mô tả nội dung.
- [ ] Đã cân nhắc API/view/aggregation/streaming thay vì full physical copy.
- [ ] Chỉ lấy những cột, bản ghi và khoảng thời gian thật sự cần.
- [ ] Có classification cho bản sao và dữ liệu phái sinh theo nội dung thực tế.
- [ ] Các khóa JOIN, định danh gián tiếp và metadata được xem xét rủi ro.
- [ ] Người nhận/mục đích mới được review trước khi mở luồng chia sẻ.
- [ ] Có schema allowlist và kiểm thử cột mới không tự đi downstream.
- [ ] API giới hạn payload và quyền theo actor, tenant và bản ghi.
- [ ] Event/queue/DLQ không giữ full object nếu chỉ cần reference hoặc trường tối thiểu.
- [ ] Cache có TTL, invalidation, quyền và chính sách cho persistence/backup.
- [ ] Log/APM chỉ giữ metadata cần, không ghi raw request, PII hoặc secret.
- [ ] ETL/staging có kế hoạch cleanup khi job thành công, thất bại hoặc retry.
- [ ] QA/dev ưu tiên synthetic fixtures, không clone production theo mặc định.
- [ ] Export file, email và SaaS có recipient register, thời hạn và điều kiện xóa.
- [ ] AI/OCR/RAG được kiểm kê prompt, output, chunk, embedding, index và bản sao provider.
- [ ] Backup/replica phục vụ mục tiêu đã xác định, có RPO/RTO, owner và restore test.
- [ ] Retention có căn cứ theo mục đích/nghĩa vụ, không cố định tùy tiện theo nhãn.
- [ ] Có cơ chế deletion propagation và trạng thái xác minh cho từng đích.
- [ ] Restore không mở lại dữ liệu/quyền đã bị xóa hoặc hạn chế theo chính sách hiện hành.
- [ ] Bản sao không rõ owner/purpose được rà soát và hạn chế phù hợp.
- [ ] Các ngoại lệ có lý do, phạm vi, phê duyệt và review trigger.
- [ ] Đo cả sự cần thiết, độ bao phủ inventory, bản sao quá hạn và hiệu lực kiểm soát.
- [ ] Quy trình review được kích hoạt lại khi schema, mục đích, bên nhận hoặc hệ thống thay đổi.

**Điểm cần ghi nhớ:** *Không lưu bản sao không cần* là nguyên tắc **không tạo hoặc không giữ dữ liệu ngoài những gì được chứng minh là cần cho một mục đích hợp lệ**. Thực thi nguyên tắc này đòi hỏi nhiều hơn việc xóa file sau sử dụng: cần **giảm dữ liệu từ nguồn, thiết kế luồng ít bản sao, có nhãn và owner, kiểm soát mọi nơi lưu, lưu giữ có căn cứ và xác minh xóa đến hết vòng đời**. Backup hay replica có thể cần thiết, nhưng không bản sao nào nên tồn tại chỉ vì không ai biết nó được tạo ra hoặc khi nào cần xóa.


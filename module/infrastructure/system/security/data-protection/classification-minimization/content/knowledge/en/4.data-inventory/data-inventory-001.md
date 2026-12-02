# Data inventory

## Mục tiêu học tập

Sau bài học này, người học có thể:

- Giải thích **data inventory (kiểm kê dữ liệu)** là gì, mục đích sử dụng và vai trò của nó trong chính sách phân loại, tối thiểu hóa và bảo vệ dữ liệu.
- Xác định phạm vi kiểm kê từ dữ liệu gốc đến dữ liệu truyền qua API, queue, cache, log, backup, bản xuất, hệ thống phân tích, môi trường kiểm thử và bên thứ ba.
- Thiết kế bản ghi inventory có **tài sản, nội dung, vị trí, chủ sở hữu, mục đích, nơi nhận, nhãn nhạy cảm, thời hạn lưu giữ và cách xóa**.
- Lập sơ đồ luồng dữ liệu và giải thích vì sao nguồn dữ liệu, bản sao, biến đổi và hệ thống nhận cần được liên kết trong inventory.
- Thực hiện một vòng kiểm kê có kiểm chứng, duy trì cập nhật khi thay đổi hệ thống, dùng kết quả để giảm thu thập, hạn chế chia sẻ, áp dụng masking và quản lý vòng đời.

## 1. Data inventory là gì?

**Data inventory** là hoạt động **phát hiện, mô tả, ghi nhận và duy trì danh mục những tài sản dữ liệu mà một tổ chức thu thập, tạo ra, lưu trữ, xử lý, truyền đi hoặc chia sẻ**. Một inventory hữu ích phải cho người vận hành tìm được dữ liệu, biết ai chịu trách nhiệm, vì sao dữ liệu có mặt ở đó, đang chảy qua những đâu và được xử lý thế nào từ lúc phát sinh đến khi hết hạn.

Ví dụ, một ứng dụng bán hàng có trường số điện thoại tại bảng khách hàng. Nếu chỉ biết tên cột `customers.phone` thì chưa đủ. Số điện thoại còn có thể xuất hiện trong JSON gửi nhà vận chuyển, tệp CSV xuất hàng ngày, cache phục vụ tra cứu, bản ghi sự kiện, log lỗi, backup và dữ liệu kiểm thử. **Data inventory phải nhìn được các vị trí và luồng sao chép liên quan**, ngay cả khi dữ liệu không còn nằm trong bảng nguồn.

Có thể hình dung inventory như một bản đồ vận hành:

- **What:** dữ liệu nào tồn tại, gồm loại dữ liệu, trường/thuộc tính và tập bản ghi?
- **Where:** dữ liệu nằm ở hệ thống, môi trường, kho lưu và vị trí logic nào?
- **Why:** mục đích thu thập, sử dụng, chia sẻ và lưu giữ?
- **Who:** ai là owner, ai vận hành, ai có quyền đọc, ai nhận dữ liệu?
- **How:** dữ liệu được tạo, truyền, biến đổi, sao chép, bảo vệ và xóa bằng cách nào?
- **When:** dữ liệu được tạo lúc nào, giữ đến khi nào và cập nhật inventory khi nào?

**Đầu ra quan trọng nhất** là một danh mục có thể truy vấn, kiểm chứng và cập nhật, không đơn thuần là một file bảng tính được lập một lần.

### 1.1. Inventory là nền tảng cho bảo vệ dữ liệu

Trong module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, mục tiêu là thiết kế chính sách phân loại và tối thiểu hóa dữ liệu trong toàn bộ vòng đời. Inventory là một trong các đầu vào thiết yếu cho hoạt động này:

- **Classification:** biết những tập dữ liệu nào cần đánh giá và gắn nhãn nhạy cảm; không bỏ sót các bản sao hoặc tập dữ liệu kết hợp.
- **Minimization:** tìm trường dữ liệu bị thu thập quá mức, bản sao không còn mục đích và đường chia sẻ rộng hơn nhu cầu.
- **Masking và phân quyền:** biết vị trí phải che dữ liệu, ai được thấy giá trị gốc và các hệ thống downstream cần chính sách tương đương.
- **Retention và xóa:** tìm tất cả nơi đang giữ dữ liệu để áp dụng thời hạn, yêu cầu xóa hợp lệ, ngoại lệ lưu giữ và quy trình khôi phục.
- **Bảo vệ log, backup và test:** tránh tình trạng database chính được bảo vệ kỹ nhưng dữ liệu nhạy cảm bị rò rỉ qua log, snapshot hoặc môi trường thử nghiệm.

Inventory **không tự động bảo vệ dữ liệu**: nó cung cấp danh mục và ngữ cảnh để người, quy trình và công cụ thực thi kiểm soát.

## 2. Những khái niệm liên quan nhưng không đồng nhất

| Khái niệm | Câu hỏi chính | Đầu ra hoặc phạm vi |
|---|---|---|
| **Data inventory** | Có dữ liệu nào, ở đâu, tại sao và ai chịu trách nhiệm? | Danh mục tài sản, owner, mục đích, nơi lưu, luồng nhận/gửi, vòng đời |
| **Data classification** | Dữ liệu nhạy cảm đến đâu và cần bảo vệ thế nào? | Nhãn, tiêu chí nhạy cảm, yêu cầu bảo vệ và căn cứ áp dụng |
| **Data catalog** | Người dùng có thể khám phá và hiểu bộ dữ liệu nào? | Công cụ hoặc hệ thống lưu metadata, glossary, tìm kiếm, mô tả |
| **Data lineage** | Dữ liệu đến từ đâu, đã biến đổi và đi đến đâu? | Quan hệ nguồn–đích, luồng xử lý, phụ thuộc và biến đổi |
| **Data mapping** | Những luồng dữ liệu đi qua hệ thống, tổ chức hoặc bên thứ ba nào? | Sơ đồ xử lý, điểm nhập/xuất, bên nhận, mục đích |
| **Data minimization** | Có thể thu thập, giữ hoặc chia sẻ ít hơn không? | Quyết định hạn chế trường, bản ghi, bản sao, thời hạn và đối tượng nhận |
| **Retention schedule** | Dữ liệu phải/được giữ bao lâu theo mục đích và nghĩa vụ? | Thời hạn, sự kiện kích hoạt, ngoại lệ, quy trình hết hạn/xóa |

Một data catalog có thể là **nơi lưu inventory**, nhưng việc mua hay cài catalog không chứng minh inventory đã đầy đủ. Lineage là một phần thông tin rất hữu ích của inventory; nhãn phân loại nên được gắn vào danh mục nhưng vẫn phải xuất phát từ **chính sách classification** của tổ chức.

Ví dụ, inventory xác nhận `shipping_exports` nằm ở object storage, do nhóm Logistics phụ trách và gửi tới một đối tác. Classification đánh giá bản xuất chứa tên, địa chỉ, điện thoại có thể cần mức bảo vệ cao. Minimization đề xuất chỉ xuất những đơn đang xử lý và xóa file sau thời hạn được phê duyệt. Ba việc đó là những quyết định khác nhau nhưng cần dùng chung thông tin về tài sản.

## 3. Nên kiểm kê những gì?

Không nên chỉ thống kê database sản xuất. Phạm vi cần được xác định theo **dữ liệu và luồng xử lý thực tế**. Những nhóm thường gặp:

| Nhóm tài sản | Ví dụ | Điểm dễ bỏ sót |
|---|---|---|
| Database và storage chính | PostgreSQL, MySQL, MongoDB, object storage, file server | Bảng tạm, bản lưu cũ, trường JSON linh hoạt, dữ liệu lưu ở nhiều vùng |
| Luồng truyền và xử lý | REST API, webhook, ETL, message queue, event stream, batch job | Payload trong retry, dead-letter queue, bộ nhớ đệm, nội dung debug |
| Cache và chỉ mục | Redis, search index, CDN cache | TTL khác nguồn, khóa cache chứa dữ liệu, snapshot và replica |
| Log và telemetry | Application log, access log, audit log, trace, APM | Request/response body, header, token, payload lỗi, collector trung gian |
| Bản sao và khôi phục | Database replica, backup, snapshot, archive | Retention không đồng nhất, điểm khôi phục cũ, bản sao bất biến |
| Phân tích và báo cáo | Warehouse, BI, bảng tổng hợp, data lake | Tập dữ liệu kết hợp, lịch sử đầy đủ, extract gửi đội khác |
| Kiểm thử và phát triển | Staging database, test fixture, môi trường demo | Sao chép production, log test, tài khoản dùng chung, dữ liệu thủ công |
| File xuất và cộng tác | CSV, spreadsheet, PDF, email đính kèm | Tệp tải về máy, thư mục chia sẻ, link công khai, bản tải lại |
| Tích hợp bên thứ ba | Nhà vận chuyển, dịch vụ email, thanh toán, hỗ trợ khách hàng | Dữ liệu sau khi gửi, bên xử lý tiếp, phạm vi quyền và thời gian giữ |

Có thể **kiểm kê theo mức độ chi tiết tăng dần**: bắt đầu từ hệ thống và dataset để bao phủ, sau đó mô tả cột/trường nhạy cảm và các luồng cần quản trị kỹ. Không nhất thiết lập một bản ghi riêng cho từng bản ghi nghiệp vụ. Chọn đơn vị inventory đủ nhỏ để quản lý owner, nhãn, quyền, retention và việc xóa một cách nhất quán.

### 3.1. Các loại dữ liệu cần nhận diện

Để chuẩn bị cho phân loại, inventory nên mô tả **data category**, chẳng hạn:

- Thông tin định danh/liên hệ: tên, email, số điện thoại, địa chỉ và mã có thể liên kết với người.
- Dữ liệu tài khoản, giao dịch, hợp đồng, thanh toán.
- Bí mật xác thực: token, API key, mật khẩu hoặc dữ liệu đặc quyền; bản thân inventory **không được lưu giá trị bí mật**.
- Dữ liệu hành vi và sự kiện: thời điểm truy cập, hành động người dùng, vị trí nếu có xử lý.
- Dữ liệu nội bộ hoặc bí mật kinh doanh: kế hoạch sản phẩm, thông tin khách hàng doanh nghiệp, thuật toán, tài liệu vận hành.
- Dữ liệu công khai đã được phép công bố.

Đừng xem `customer_id` hoặc chuỗi đã hash là mặc định vô hại. Nếu có thể liên kết với bảng khác để truy về cá nhân, nó vẫn cần đánh giá theo ngữ cảnh. “Loại dữ liệu” là mô tả bản chất; “nhãn nhạy cảm” là quyết định theo chính sách.

## 4. Một bản ghi inventory cần những trường nào?

Tổ chức có thể quản lý metadata bằng bảng tính, YAML, database hoặc catalog chuyên dụng. Dù dùng công cụ nào, nên phân biệt **trường tối thiểu để nhận biết và chịu trách nhiệm** với trường quản trị mở rộng.

| Trường | Ý nghĩa và câu hỏi cần trả lời |
|---|---|
| `asset_id`, `asset_name` | Định danh ổn định và tên tài sản; tránh phụ thuộc vào tên hiển thị thay đổi |
| `asset_type`, `environment` | Database/table/file/event/log/backup; production, staging hay test? |
| `system`, `location` | Hệ thống lưu/đường dẫn logic/bucket/schema; không ghi password, key hoặc URL mang credential |
| `data_owner`, `technical_custodian` | Ai quyết định mục đích, quyền, retention; ai chịu trách nhiệm kỹ thuật? |
| `data_categories`, `fields` | Những nhóm dữ liệu và trường đáng chú ý; có thông tin trực tiếp/gián tiếp định danh? |
| `source`, `downstream` | Nguồn, nơi nhận, biến đổi, bản sao, đối tác; có thể truy đến nguồn gốc không? |
| `purpose` | Tại sao thu thập/xử lý/lưu/chia sẻ; mục đích được xác nhận hay chỉ dự đoán? |
| `classification` | Nhãn theo chính sách và lý do áp dụng; có được đánh giá lại khi kết hợp dữ liệu không? |
| `access_scope` | Vai trò hoặc nhóm được truy cập, quyền quản trị, chia sẻ bên ngoài và điều kiện xuất |
| `retention_rule` | Thời điểm bắt đầu tính hạn, thời hạn, ngoại lệ được phép và văn bản chính sách |
| `deletion_mechanism` | Job hết hạn, API xóa, xử lý khi khôi phục backup và người xác minh |
| `last_verified_at`, `review_owner` | Lần xác minh gần nhất và ai chịu trách nhiệm cập nhật |
| `verification_state`, `evidence` | Đã kiểm chứng/chưa xác minh; nguồn bằng chứng: schema scan, owner review, config, audit |
| `policy_reference` | Tham chiếu tới chính sách phân loại, chia sẻ, minimization, retention đã phê duyệt |

**Trường tối thiểu khả dụng** thường gồm định danh, vị trí, loại/nội dung, owner, mục đích, nguồn/nơi nhận và trạng thái xác minh. Những trường về classification, retention, cách xóa, quyền truy cập nên được bổ sung sớm cho các tài sản có dữ liệu nhạy cảm hoặc dùng trong yêu cầu quản trị vòng đời.

Khi thiếu thông tin, nên ghi `unknown`/`needs_review`, thời hạn làm rõ và owner xử lý; không điền giá trị giả định thành dữ liệu đã xác minh.

### 4.1. Ví dụ YAML mô tả một tài sản

Ví dụ dưới đây là **metadata minh họa**, không phải cấu hình có khả năng tự động phân quyền, masking hoặc xóa:

```yaml
asset_id: orders.shipping_details
asset_name: Thong tin giao hang
asset_type: database_table
system: order-service
environment: production
location:
  engine: postgresql
  database: orders
  schema: public
  table: shipping_details

data_owner: logistics-operations
technical_custodian: order-platform
purpose:
  - fulfill_customer_orders

data_categories:
  - customer_contact
  - delivery_address
fields:
  - name: order_id
    category: linkable_identifier
    classification: CONFIDENTIAL
  - name: recipient_phone
    category: direct_contact
    classification: RESTRICTED
  - name: delivery_address
    category: physical_address
    classification: RESTRICTED

sources:
  - checkout-api
downstream:
  - asset_id: shipping.dispatch_event
    transfer: event
  - asset_id: operations.backup
    transfer: scheduled_backup
  - asset_id: logistics.partner_delivery
    transfer: approved_integration

access_scope:
  - order-fulfillment-role
  - approved-support-role

retention_rule: shipping-data-lifecycle-policy
deletion_mechanism: lifecycle-job-with-backup-exceptions
classification_policy: data-protection-policy-v1
verification_state: verified
last_verified_at: "2026-11-30"
review_owner: data-governance
```

Trong ví dụ trên, `CONFIDENTIAL` và `RESTRICTED` là nhãn **giả định của một chính sách mẫu**, không phải tiêu chuẩn bắt buộc chung. Cần dựa vào chính sách thực tế, mục đích và mức độ tác động để phân loại. Việc ghi một `retention_rule` trong YAML không có nghĩa hệ thống đã thực thi job xóa. Cần bằng chứng vận hành riêng.

## 5. Thực hiện data inventory theo quy trình

Một quy trình khả thi cần kết hợp discovery kỹ thuật với xác nhận nghiệp vụ. Quét schema có thể chỉ ra cột `phone`, nhưng chưa tự giải thích chính xác **vì sao tổ chức giữ nó, ai được chia sẻ và giữ đến bao giờ**.

### Bước 1: Xác định phạm vi và người chịu trách nhiệm

Liệt kê hệ thống, môi trường, đơn vị nghiệp vụ, loại dữ liệu ưu tiên và mục đích đợt kiểm kê. Xác định data owner phê duyệt sử dụng và retention; kỹ thuật viên vận hành có thể giữ vai trò technical custodian. Hai vai trò có thể do cùng một người đảm nhận ở nhóm nhỏ, nhưng vẫn cần minh bạch trách nhiệm.

Có thể ưu tiên tài sản chứa dữ liệu khách hàng, bí mật xác thực, thông tin tài chính, hệ thống xuất cho bên thứ ba và nơi chưa có owner. Ưu tiên theo rủi ro giúp bắt đầu sớm, song vẫn phải có kế hoạch **bao phủ toàn bộ phạm vi**.

### Bước 2: Phát hiện hệ thống và tài sản dữ liệu

Kết hợp các nguồn:

- Danh sách ứng dụng và kho lưu do đội hạ tầng vận hành; cấu hình job, cache, message broker, log collector và backup.
- Schema database, metadata từ API contract, event schema, cấu trúc object storage và file share.
- Quy trình nghiệp vụ, phỏng vấn owner và người thực hiện tác vụ xuất/nhập thủ công.
- Thông tin tích hợp đối tác, báo cáo và data pipeline.

Các công cụ discovery hoặc DLP giúp phát hiện mẫu dữ liệu nhạy cảm, nhưng cần xác minh false positive/false negative và phạm vi quét. Trong môi trường nhạy cảm, **ưu tiên đọc metadata thay vì trích xuất nội dung thật**; nếu cần xem mẫu, phải có quyền, mục đích, giới hạn và cách bảo vệ phù hợp.

Ví dụ truy vấn metadata cột trên PostgreSQL, không lấy dữ liệu của khách hàng:

```sql
SELECT table_schema, table_name, column_name, data_type
FROM information_schema.columns
WHERE table_schema NOT IN ('pg_catalog', 'information_schema')
ORDER BY table_schema, table_name, ordinal_position;
```

Danh sách cột chỉ hỗ trợ bước khám phá; tên `payload` hay `notes` không cho biết chắc trường có chứa dữ liệu nhạy cảm hay không. Cần bổ sung ngữ cảnh ứng dụng và xác nhận từ owner.

### Bước 3: Mô tả mục đích, quyền và vòng đời

Với mỗi tài sản, hỏi:

1. Dữ liệu được thu thập hoặc tạo ra để thực hiện việc gì?
2. Người dùng, service, vai trò và đối tác nào nhận/truy cập?
3. Những trường và bản ghi nào thực sự cần cho mục đích đó?
4. Tài sản có phân vùng production/test, bản sao, lịch sử, dữ liệu tạm hoặc backup không?
5. Ai quyết định thời hạn lưu giữ và ngoại lệ; cơ chế xóa ở đâu?
6. Nội dung log, trace, hàng đợi, bản xuất có chứa cùng dữ liệu không?

Cần ghi lại **bằng chứng nguồn** và đánh dấu dữ liệu chưa xác minh. Những câu trả lời miệng không đồng nhất với quyền truy cập và cấu hình đang chạy; đối chiếu cả hai.

### Bước 4: Vẽ luồng và nối các bản sao

Inventory có giá trị hơn khi không chỉ là danh sách rời. Ghi quan hệ **source → transform → destination** với loại luồng (API, event, ETL, file export, backup), tần suất, phạm vi trường, nơi nhận, owner và mục đích.

```mermaid
flowchart LR
    U[Khách hàng] --> A[Checkout API]
    A --> D[(Order DB)]
    A --> Q[Order event]
    Q --> S[Shipping integration]
    S --> T[Đối tác vận chuyển]
    D --> R[(Read replica)]
    D --> B[(Backup)]
    D --> W[Kho phân tích]
    A --> L[Log và trace]
    D --> X[Staging/test]
```

Sơ đồ trên là một **giả định cần kiểm tra**. Thực tế có thể còn cache, object storage, lịch sử retry, dead-letter queue, báo cáo tải về hoặc hệ thống thứ ba do đối tác quản lý.

### Bước 5: Đối chiếu classification và chính sách bảo vệ

Dựa trên nội dung, khả năng liên kết và tác động khi dữ liệu bị lộ, thay đổi hoặc mất khả dụng, liên kết tài sản với nhãn theo chính sách. Một bảng có nhiều trường ở mức nhạy cảm khác nhau có thể cần metadata chi tiết tới cấp cột; tệp xuất kết hợp nhiều trường phải được đánh giá lại theo ngữ cảnh.

Khi đã biết nhãn, xác định kiểm soát cần có: quyền theo nhu cầu công việc, masking phù hợp, mã hóa, quy tắc log, kiểm soát chia sẻ, giữ/xóa và kiểm tra bản sao. Inventory ghi **những kiểm soát dự kiến/hiện có** kèm bằng chứng; nếu chưa triển khai, ghi trạng thái thiếu thay vì mặc định “đã bảo vệ”.

### Bước 6: Rà soát với owner và duy trì

Chủ sở hữu nghiệp vụ xác nhận mục đích và bên nhận; kỹ thuật xác nhận vị trí, cấu hình, lineage, retention và cơ chế xóa. Ghi thời điểm xác minh và lịch rà soát, đưa việc cập nhật inventory vào quy trình thay đổi.

Các sự kiện cần kích hoạt rà soát gồm: tạo bảng/cột mới, thêm trường API/event, tích hợp nhà cung cấp mới, triển khai ETL, đổi chính sách retention, đổi vị trí lưu, xuất dữ liệu ra hệ thống mới, tạo snapshot production hoặc thay đổi mục đích sử dụng.

**Inventory là một hoạt động liên tục**, có thể hỗ trợ bằng tự động hóa phát hiện sai lệch và xác minh bởi người chịu trách nhiệm.

## 6. Ví dụ xuyên suốt: kiểm kê một hệ thống đặt hàng

Giả sử khách hàng đăng ký tài khoản và đặt hàng trên website. Ứng dụng cần tên, điện thoại, địa chỉ để giao hàng, còn đội phân tích muốn biết số đơn theo vùng. Nhóm kỹ thuật có log, staging và backup.

### 6.1. Danh mục ban đầu

| ID / tài sản | Dữ liệu / mục đích | Owner | Nguồn và downstream | Vòng đời cần xác minh |
|---|---|---|---|---|
| `customer.profile` — PostgreSQL production | Tên, điện thoại, email; quản lý tài khoản | Customer Operations | Registration API → order-service, cache, backup | Theo vòng đời tài khoản và nghĩa vụ áp dụng |
| `order.shipping` — bảng vận chuyển | Tên người nhận, điện thoại, địa chỉ, mã đơn; giao hàng | Logistics | Checkout → shipping event, đối tác | Sau khi đơn đóng cần xét điều kiện giữ/xóa |
| `shipping.dispatch_event` — queue | Mã đơn, trạng thái, payload nếu có; điều phối | Order Platform | Order API → shipping worker, DLQ | Retention queue và DLQ phải khai báo riêng |
| `analytics.order_summary` — kho BI | Số lượng đơn theo tuần và vùng; báo cáo | Analytics | ETL từ đơn hàng → dashboard | Theo kỳ báo cáo được phê duyệt |
| `app.request_log` — log collector | Request ID, endpoint, mã lỗi; điều tra | SRE | Gateway, API → kho log và archive | TTL và nội dung log lỗi cần kiểm tra |
| `staging.customer_fixture` — dữ liệu test | Dữ liệu mô phỏng người mua; kiểm thử | QA | Generator hoặc bản copy được phê duyệt | Chỉ giữ trong thời gian kiểm thử |
| `recovery.orders_backup` — backup | Snapshot dữ liệu đặt hàng; khôi phục | Infrastructure | PostgreSQL → kho backup → môi trường khôi phục | Theo RPO/RTO và lịch giữ backup |
| `partner.shipping_payload` — bên vận chuyển | Trường cần giao hàng; xử lý theo hợp đồng | Logistics / Partner Manager | Shipping worker → đối tác | Thỏa thuận lưu, chia sẻ tiếp và xóa |

Bảng này đã chỉ ra **vị trí, nội dung, mục đích, owner và nơi nhận**, nhưng một số mục vẫn cần xác minh thực tế. Đó là hành vi đúng: inventory không nên tô màu “hoàn tất” nếu chưa biết retention của DLQ, nơi lưu bản export hay cơ chế xóa ở nhà vận chuyển.

### 6.2. Từ kiểm kê đến quyết định tối thiểu hóa

| Phát hiện từ inventory | Câu hỏi đánh giá | Ví dụ quyết định |
|---|---|---|
| Event chứa toàn bộ object khách hàng | Worker cần mọi trường không? | Gửi `order_id` và các metadata tối thiểu; lấy thông tin theo nhu cầu nếu đáp ứng yêu cầu sẵn sàng |
| Log lỗi chứa request body | Có cần số điện thoại/địa chỉ để điều tra? | Dùng request ID, mã lỗi; redaction trước khi ghi log |
| Kho BI giữ bảng khách hàng chi tiết | Báo cáo có cần định danh? | Tổng hợp số đơn theo vùng/kỳ, đánh giá rủi ro tái nhận diện |
| CSV xuất cho đối tác chứa mọi đơn | Có thể giới hạn theo đơn đang giao? | Chỉ truyền đúng đơn, trường và thời điểm cần thiết |
| Staging nhận snapshot production | Có thể kiểm thử bằng dữ liệu tổng hợp? | Sinh dữ liệu mô phỏng hoặc xử lý ngoại lệ có phê duyệt, giới hạn thời hạn |
| Backup không có lịch hết hạn rõ | Bao nhiêu bản cần cho khôi phục? | Đánh giá RPO/RTO, yêu cầu giữ, mã hóa, quyền và retention có chứng cứ |

**Mối liên hệ quan trọng:** Inventory cho biết *ở đâu có dữ liệu*, classification chỉ ra *mức nhạy cảm*, còn minimization đặt câu hỏi *có thể giảm sự hiện diện, nội dung và thời gian tồn tại của dữ liệu hay không*. Inventory cần được cập nhật theo những thay đổi đã triển khai, nếu không danh mục sẽ nhanh chóng sai lệch.

## 7. Kiểm kê dữ liệu để quản lý retention và xóa

Một yêu cầu xóa hợp lệ hoặc một chính sách hết hạn lưu giữ không thể được thực hiện đầy đủ nếu chỉ biết cơ sở dữ liệu chính. Cần truy vết **bản gốc, bản sao, bản biến đổi, bản xuất và hệ thống bên nhận**.

Một workflow điển hình:

1. **Xác định đối tượng và phạm vi xử lý:** Những tài sản nào chứa dữ liệu liên quan? Có nghĩa vụ giữ hoặc ngoại lệ nào được áp dụng?
2. **Tra cứu lineage và bản sao:** Database, cache, search index, queue, log, export, analytics, staging, backup và đối tác.
3. **Lập kế hoạch cho từng tài sản:** Xóa, ẩn/masking, tách khỏi truy cập, hết hạn theo vòng đời hoặc ghi nhận ngoại lệ được phê duyệt, tùy loại dữ liệu và nghĩa vụ.
4. **Thực hiện và xác minh:** Chạy workflow xóa/hết hạn, kiểm tra kết quả, theo dõi lỗi và retry có kiểm soát.
5. **Xử lý bản sao dự phòng:** Với backup bất biến, việc xóa riêng bản ghi có thể chưa khả thi; cần giới hạn truy cập, áp dụng retention được phép và có bước tái áp dụng xóa sau khôi phục khi cần.
6. **Cập nhật inventory:** Ghi trạng thái, bằng chứng và thay đổi luồng dữ liệu; tránh ghi lại giá trị nhạy cảm vào nhật ký xử lý xóa.

**Lưu ý:** Việc ghi nhận “đã xóa tại nguồn” không chứng minh đã xóa khỏi mọi bản sao. TTL ở cache cũng không tự động xóa dữ liệu trong backup cache, queue retry hay bản xuất đã tải. Phải ghi rõ phạm vi xác minh và các ngoại lệ còn tồn đọng.

### 7.1. Bản sao không thể kiểm soát trực tiếp

Khi gửi dữ liệu tới đối tác, inventory cần ghi: **bên nhận, bộ trường, mục đích, căn cứ/điều kiện chia sẻ theo chính sách, thời hạn lưu, nghĩa vụ bảo vệ, người liên hệ và cách yêu cầu xác nhận xóa**. Không tự giả định dữ liệu sẽ biến mất ngay khi phía mình gọi API thu hồi. File đã tải về hoặc email đính kèm cũng có thể còn bản lưu ngoài hệ thống.

Bản backup có thể cần giữ phục vụ khôi phục và nghĩa vụ lưu giữ. Chính sách cần nêu cách giới hạn truy cập và xử lý dữ liệu khi bản backup được khôi phục, thay vì hứa rằng tất cả bản backup đều bị sửa ngay lập tức.

## 8. Kiểm kê an toàn: không làm lộ dữ liệu khi tạo inventory

Quy trình kiểm kê có thể vô tình tạo một bản sao dữ liệu nhạy cảm mới. Vì vậy cần áp dụng nguyên tắc minimization **ngay với bản thân inventory**:

- **Lưu metadata, không thu thập toàn bộ giá trị thật.** Thường chỉ cần tên bảng/cột, loại dữ liệu, vị trí logic và nhãn. Tránh sao chép số điện thoại, email, token, mật khẩu hoặc bản ghi khách hàng vào spreadsheet kiểm kê.
- **Giới hạn người được xem inventory.** Tên tài sản, vị trí bảo mật, quan hệ hệ thống hoặc thông tin quyền có thể nhạy cảm. Không công khai connection string chứa credential hay đường dẫn quản trị.
- **Chia cấp thông tin cần biết.** Nhân viên nghiệp vụ có thể xem mô tả và owner; đội vận hành được phép xem chi tiết cấu hình; người không liên quan không cần xem toàn bộ topology.
- **Quét dữ liệu có kiểm soát.** Chỉ sử dụng tài khoản có quyền tối thiểu, hạn chế lấy mẫu, bảo vệ kết quả và tránh đưa dữ liệu thật vào log hoặc công cụ không được phê duyệt.
- **Lưu lịch sử thay đổi hợp lý.** Ghi ai thay đổi metadata, vì sao, thời điểm và nguồn bằng chứng; bản lịch sử cũng cần chính sách retention và phân quyền.
- **Phân biệt phát hiện với xác minh.** Công cụ tự động gợi ý loại dữ liệu qua tên cột hoặc mẫu giá trị có thể sai. Cần trạng thái `discovered`, `owner_reviewed`, `verified` hoặc tương đương.

Một inventory được thiết kế tốt giúp giảm rủi ro; một inventory tự chứa dữ liệu khách hàng thô và được chia sẻ rộng lại có thể trở thành nguồn rò rỉ mới.

## 9. Duy trì độ chính xác và đo chất lượng inventory

Tính đầy đủ không đồng nghĩa mọi ô đều có giá trị. Một danh mục có nhiều trường nhưng không cập nhật theo release sẽ nhanh chóng mất tác dụng.

### 9.1. Đưa inventory vào quy trình thay đổi

Có thể đặt các điểm kiểm tra trong thiết kế tính năng và release:

- Khi thêm bảng/cột, API field hoặc event: kiểm tra mục đích, data category, owner, nhãn và nơi nhận.
- Khi thêm pipeline/đối tác: ghi nơi gửi–nhận, tập trường, quyền truy cập, retention và trách nhiệm xóa.
- Khi thay đổi log, backup hoặc cấu hình observability: kiểm tra dữ liệu có bị sao chép sang nơi khác không.
- Khi thay đổi chính sách retention hoặc xóa: cập nhật mapping tài sản, workflow và bằng chứng thực thi.
- Khi phát hiện asset chưa có trong inventory: tạo mục **cần rà soát** và giao owner thay vì âm thầm bỏ qua.

Việc tự động phát hiện sai lệch giữa schema/định nghĩa hạ tầng và inventory là hữu ích, nhưng người có trách nhiệm vẫn phải xác nhận ngữ cảnh nghiệp vụ.

### 9.2. Một số chỉ số chất lượng

| Chỉ số | Cách hiểu | Hạn chế cần lưu ý |
|---|---|---|
| **Coverage** | Tỷ lệ tài sản trong phạm vi đã được đưa vào inventory | Phải có danh sách đối chiếu độc lập; không thể chỉ lấy số trong inventory làm mẫu số |
| **Ownership completeness** | Tỷ lệ tài sản có owner được xác nhận | Tên owner tồn tại không chứng minh người đó đã xác nhận trách nhiệm |
| **Purpose completeness** | Tỷ lệ tài sản có mục đích xử lý rõ ràng | “Dùng nội bộ” quá chung để ra quyết định minimization |
| **Lineage coverage** | Tỷ lệ luồng/điểm nhận quan trọng được mô tả | Cần rà soát bản sao ngoài luồng như CSV, email, backup |
| **Classification coverage** | Tỷ lệ tài sản nhạy cảm có nhãn được xác nhận | Nhãn cũ có thể sai khi dữ liệu thay đổi hoặc kết hợp |
| **Retention coverage** | Tỷ lệ tài sản có quy tắc lưu giữ và cơ chế xử lý cuối vòng đời | Chỉ có tên chính sách chưa đủ; cần xác minh thực thi |
| **Freshness** | Tỷ lệ tài sản được rà soát trong khoảng thời gian quy định | Chu kỳ rà soát nên theo rủi ro và tần suất thay đổi |
| **Unowned/unknown assets** | Số tài sản chưa có owner, mục đích hoặc nơi nhận xác nhận | Cần xem xu hướng và thời gian xử lý, tránh “ẩn” tài sản chưa rõ |

Không có một ngưỡng phần trăm bắt buộc cho mọi tổ chức. Chọn mục tiêu, chu kỳ rà soát và cách lấy bằng chứng theo quy mô, độ nhạy dữ liệu, yêu cầu vận hành và chính sách áp dụng.

## 10. Sai lầm thường gặp

| Sai lầm | Hệ quả | Cách cải thiện |
|---|---|---|
| Chỉ kiểm kê database production | Bỏ sót log, snapshot, môi trường test, báo cáo và tệp export | Rà soát cả dữ liệu truyền, tạm, sao chép và chia sẻ |
| Tin rằng liệt kê tên bảng/cột đã đủ | Không biết mục đích, owner, nơi nhận và retention | Bổ sung metadata nghiệp vụ, lineage, vòng đời và bằng chứng |
| Lưu dữ liệu thật trong file inventory | Danh mục trở thành một bản sao nhạy cảm mới | Dùng metadata, loại dữ liệu và tham chiếu thay vì giá trị thật |
| Đồng nhất nhãn dữ liệu với inventory | Không tìm được vị trí hoặc bản sao dù đã có policy | Tách rõ khám phá tài sản với đánh giá nhạy cảm rồi liên kết hai kết quả |
| Gắn nhãn ở cấp database duy nhất | Tập dữ liệu có trường rất nhạy cảm bị đánh giá thấp | Phân loại chi tiết đến cấp cột/tệp/luồng khi cần |
| Xem mọi tên cột là bằng chứng chắc chắn | Bỏ sót JSON, free text, token trong log; false positive | Kết hợp scan kỹ thuật, bối cảnh nghiệp vụ và owner review |
| Không nối source với downstream | Không biết phải cập nhật/xóa ở đâu khi dữ liệu thay đổi | Ghi lineage và nơi nhận theo từng luồng quan trọng |
| Chỉ nhập inventory một lần | Danh mục lỗi thời sau các release | Đặt trigger cập nhật khi đổi schema, API, integration và lưu trữ |
| Điền “retention 30 ngày” cho mọi tài sản | Có thể mâu thuẫn mục đích, khôi phục hoặc nghĩa vụ giữ | Xác định rule theo mục đích, loại tài sản và chính sách đã phê duyệt |
| Giả định masking giao diện đã xử lý mọi bản sao | Log, backup, export và test vẫn có dữ liệu gốc | Kiểm kê và kiểm soát từng nơi dữ liệu thực sự tồn tại |

## 11. Bài thực hành: lập inventory cho tính năng gửi biên nhận

**Tình huống:** Một ứng dụng đặt hàng xây dựng tính năng gửi biên nhận qua email. API tạo tệp PDF có tên khách hàng, mã đơn, tổng tiền và địa chỉ giao hàng. PDF được lưu trong object storage để tải lại trong bảy ngày. Service email chuyển tệp cho nhà cung cấp bên ngoài. Hệ thống ghi log thao tác gửi, sao lưu object storage theo chính sách khôi phục và đồng bộ dữ liệu đơn hàng sang kho BI.

**Yêu cầu:**

1. Liệt kê tối thiểu tám tài sản hoặc điểm xử lý cần kiểm kê, tính cả bản sao: API request, đơn hàng trong database, PDF, object storage, service email, nhà cung cấp email, log, backup và BI nếu liên quan.
2. Với từng tài sản, ghi `asset_id`, owner, môi trường/vị trí logic, nhóm dữ liệu, mục đích, nguồn, nơi nhận, thời hạn và cách xử lý khi hết hạn. Đánh dấu thông tin chưa biết là `needs_review`.
3. Phác thảo luồng `order data → PDF generator → object storage → email provider → người nhận` và các nhánh log, backup, BI.
4. Xác định trường nào cần đánh giá nhãn nhạy cảm; giải thích vì sao PDF có thể nhạy cảm hơn một mã đơn đứng riêng lẻ.
5. Đề xuất ba hành động giảm dữ liệu, ví dụ không log raw PDF, hạn chế thời gian tồn tại link tải, BI chỉ giữ số liệu tổng hợp phù hợp.
6. Mô tả cách xác minh yêu cầu xóa hoặc hết hạn bảy ngày mà không suy diễn rằng backup/đối tác cũng đã xóa tức thì.

### Gợi ý lời giải

| Tài sản | Inventory cần ghi | Câu hỏi hoặc hành động kế tiếp |
|---|---|---|
| `orders.order` | Nguồn dữ liệu đơn, owner, trường đơn, mục đích, retention | Trường nào thực sự cần tạo biên nhận? |
| `receipts.pdf_object` | Bucket, object key logic, dữ liệu trong PDF, owner, nguồn, TTL 7 ngày | PDF có chứa địa chỉ không cần thiết? Có giới hạn tải và auto-expiry? |
| `email.send_request` | Nơi truyền, bên nhận, field, retry, trạng thái | Tại sao cần giữ body/attachment sau khi gửi? |
| `email.external_provider` | Nhà cung cấp, mục đích, loại dữ liệu, thời gian lưu và điều kiện xử lý | Có cơ chế xác nhận deletion/retention theo thỏa thuận không? |
| `logs.receipt_delivery` | Log collector, dữ liệu log, owner, quyền và retention | Có email, địa chỉ, link tài liệu hoặc token trong log không? |
| `backup.receipts` | Bản lưu phục hồi, lịch giữ, mã hóa, quyền restore | Nếu khôi phục PDF quá hạn, có quy trình tái áp dụng xóa không? |
| `analytics.order_metrics` | Loại dữ liệu nhập vào kho BI và mục đích | Có thể giảm về số lượng biên nhận gửi thành công theo ngày không? |
| `support.download_activity` | Lịch sử tải/đường xuất, người truy cập, thời điểm | Có tạo thêm file tải về hoặc URL chia sẻ ngoài hệ thống không? |

Mốc bảy ngày trong tình huống chỉ áp dụng cho **PDF ở object storage theo giả định bài tập**. Không nên suy rộng thành thời hạn cho email bên nhận, bản sao lưu, metadata giao dịch hoặc các tài sản khác khi chưa xác định chính sách thực tế.

**Tiêu chí đạt:** Inventory có thể giúp một người chưa trực tiếp phát triển tính năng xác định **dữ liệu nằm ở đâu, ai chịu trách nhiệm, tại sao được giữ, ai nhận, được bảo vệ như thế nào và phải xử lý những bản sao nào khi vòng đời kết thúc**.

## 12. Checklist đưa data inventory vào vận hành

- [ ] Đã xác định hệ thống, môi trường và phạm vi dữ liệu cần kiểm kê.
- [ ] Có ID tài sản ổn định, loại/nội dung, vị trí và owner chịu trách nhiệm.
- [ ] Có mục đích xử lý được xác nhận và nguồn/nơi nhận của dữ liệu.
- [ ] Có bản đồ các bản sao quan trọng: cache, log, queue, export, BI, backup, test và bên thứ ba.
- [ ] Có loại dữ liệu, nhãn classification hoặc trạng thái cần đánh giá.
- [ ] Có quyền truy cập, phạm vi chia sẻ và yêu cầu masking tương ứng.
- [ ] Có retention rule, cơ chế hết hạn/xóa và cách xử lý ngoại lệ/backup.
- [ ] Có bằng chứng khám phá/xác minh, thời điểm rà soát và owner cập nhật.
- [ ] Có quy trình phát hiện asset mới và cập nhật inventory khi thiết kế thay đổi.
- [ ] Inventory không lưu dữ liệu nhạy cảm thô hoặc thông tin xác thực không cần thiết.

**Ghi nhớ:** Data inventory không chỉ ghi “có những bảng nào”. Một inventory hữu ích mô tả **dữ liệu, ngữ cảnh sử dụng, người chịu trách nhiệm, vị trí, luồng chia sẻ và vòng đời**. Khi được duy trì đúng, nó giúp thực hiện phân loại, tối thiểu hóa, masking, retention, xóa dữ liệu và bảo vệ cả những bản sao thường bị bỏ sót.

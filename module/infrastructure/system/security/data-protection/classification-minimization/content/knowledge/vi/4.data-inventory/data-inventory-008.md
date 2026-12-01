# Data location

## 1. Data location trong inventory dữ liệu là gì?

Trong **kiểm kê dữ liệu (data inventory)**, *data location* là thông tin mô tả **dữ liệu đang tồn tại hoặc được xử lý ở những địa điểm và thành phần nào**: hệ thống nghiệp vụ, database, bucket, kho phân tích, bản sao, thiết bị, vùng hạ tầng và hệ thống của bên thứ ba.

Cần phân biệt khái niệm này với **dữ liệu vị trí của một cá nhân** như GPS, địa chỉ giao hàng hay lịch sử di chuyển. Trong bài này, *data location* nói về **vị trí của tài sản dữ liệu trong kiến trúc hệ thống**. Một dataset có thể chứa thông tin vị trí cá nhân, nhưng đó là *nội dung dữ liệu*, còn data location là *nơi chứa hoặc xử lý dataset*.

Ví dụ, một email khách hàng có thể đồng thời xuất hiện tại:

- Trường `customers.email` trong database vận hành.
- Hàng đợi gửi thông báo và cache của dịch vụ.
- File dữ liệu trung gian trong một tác vụ ETL.
- Bảng trong data warehouse.
- Payload API, log ứng dụng hoặc hệ thống theo dõi lỗi nếu cấu hình chưa phù hợp.
- Snapshot, backup, bản sao khôi phục hoặc dữ liệu kiểm thử.
- Hệ thống gửi email của đối tác có nhận địa chỉ liên hệ.

**Chỉ biết tên database gốc không đồng nghĩa đã biết toàn bộ vị trí của dữ liệu.** Inventory có giá trị khi cho phép trả lời: *Một loại dữ liệu nhạy cảm đang ở đâu, vì sao có ở đó, ai có quyền truy cập, đến từ nguồn nào, có được sao chép tiếp không và khi nào được xóa?*

### Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt vị trí **logic**, **hạ tầng/vật lý**, **xử lý**, **truyền tải** và **bản sao** của cùng một dataset.
2. Xây dựng một bản ghi inventory có dữ liệu vị trí đủ chi tiết để phục vụ classification, minimization, access control và retention.
3. Phát hiện các vị trí thường bị bỏ sót: cache, log, queue, export, staging, backup, dữ liệu thử nghiệm và dịch vụ bên thứ ba.
4. Lập bản đồ đường đi dữ liệu có **source, destination, owner, region, purpose** và mức nhạy cảm.
5. Kiểm chứng thông tin inventory bằng bằng chứng kỹ thuật, xác nhận của người sở hữu và lịch rà soát.
6. Dùng thông tin vị trí để giới hạn việc sao chép, chia sẻ, chuyển vùng và xóa dữ liệu trên toàn bộ vòng đời.

## 2. Năm chiều thông tin cần ghi cho mỗi data location

Vị trí dữ liệu thường có nhiều chiều. Một dòng ghi “lưu trên cloud” quá mơ hồ để xác định người có quyền, phạm vi hạ tầng hoặc điểm cần xóa.

| Chiều | Câu hỏi cần trả lời | Ví dụ |
|---|---|---|
| **Logic** | Dữ liệu thuộc ứng dụng, database, schema, bảng, bucket, thư mục, index hay topic nào? | `commerce-db.public.customers` |
| **Hạ tầng/vật lý** | Dữ liệu tồn tại trong tài khoản/cloud project, vùng hạ tầng, datacenter hoặc thiết bị nào? | Account sản xuất, `region-a`, cụm database `pg-prod-01` |
| **Vai trò trong luồng** | Tại đây là nguồn chính, bản sao đọc, nơi xử lý tạm, cache, backup, xuất dữ liệu hay hệ thống nhận? | `primary`, `replica`, `staging`, `backup`, `export` |
| **Quyền và trách nhiệm** | Nhóm sở hữu, nhà cung cấp, đơn vị vận hành và chủ thể được phép truy cập là ai? | Nhóm Order, nền tảng dữ liệu, nhà cung cấp email |
| **Thời gian/vòng đời** | Dữ liệu được tạo, đồng bộ, hết hạn, lưu giữ và xóa theo sự kiện nào? | TTL cache, vòng đời backup, chính sách lưu giữ bản ghi |

Các địa chỉ và tên region trong ví dụ của bài là **định danh minh họa**, không ám chỉ cấu hình có thật.

### 2.1. Vị trí logic và vị trí hạ tầng

Vị trí logic giúp người vận hành tìm đúng thành phần, ví dụ `orders.delivery_address` trong bảng `orders`. Vị trí hạ tầng cho biết thành phần đó được đặt ở đâu, do tài khoản và hệ thống nào quản lý. Hai thông tin cần liên kết bằng một **asset ID ổn định**, bởi tên instance hoặc tên host có thể đổi khi nâng cấp hay di chuyển.

Chẳng hạn:

~~~text
Asset ID: ds-orders-primary
Logical path: commerce/orders_db/public/orders
Environment: production
Provider/account: example-cloud / commerce-prod
Infrastructure zone: region-a / managed-postgres-cluster
Runtime role: primary operational database
Owner: order-platform-team
~~~

Nếu hạ tầng tạo instance mới rồi chuyển dịch vụ qua đó, inventory phải cập nhật vị trí thực tế; **không tạo cảm giác dữ liệu đã được xóa ở nơi cũ** khi vẫn còn volume, snapshot hoặc bản sao được giữ lại.

### 2.2. Nơi lưu và nơi xử lý có thể khác nhau

Một object trong bucket có thể lưu ở `region-a` nhưng được xử lý bởi một job chạy ở `region-b`. Job tải dữ liệu vào RAM, ghi file tạm hoặc xuất thống kê sang một kho khác. Vì thế inventory nên tách:

- **Storage location:** nơi dữ liệu được lưu lâu dài hay tạm thời.
- **Processing location:** nơi tác vụ đọc/biến đổi/giải mã dữ liệu.
- **Transfer path:** đường đi giữa nguồn và đích, giao thức và biện pháp bảo vệ.
- **Access location:** khu vực/hệ thống mà người dùng hoặc dịch vụ có thể truy cập dữ liệu; không đồng nhất với nơi lưu trữ.

Nếu nhiệm vụ yêu cầu đánh giá phạm vi chuyển dữ liệu, chỉ ghi nơi lưu ban đầu là chưa đủ.

### 2.3. Data residency, sovereignty và access không đồng nhất

**Data residency** thường nói đến địa điểm/vùng lãnh thổ nơi dữ liệu được lưu hoặc xử lý. **Data sovereignty** liên quan khuôn khổ quyền tài phán và nghĩa vụ áp dụng cho dữ liệu, nhà cung cấp hoặc hoạt động xử lý. **Access location** là nơi chủ thể sử dụng dữ liệu, có thể khác địa điểm lưu và xử lý.

Vị trí vật lý một mình không quyết định toàn bộ nghĩa vụ pháp lý. Cần đánh giá loại dữ liệu, chủ thể, hệ thống, quy trình chuyển/nhận, hợp đồng và quy định áp dụng. Bài này không đặt ra một yêu cầu lưu dữ liệu tại quốc gia cụ thể cho mọi tổ chức.

## 3. Inventory phải tìm đủ các bản sao

Để xây dựng inventory, hãy lấy **dataset** làm đối tượng nội dung và lấy **location record** làm từng vị trí tồn tại của dataset. Một dataset có thể có nhiều location record.

| Loại location | Ví dụ | Vì sao dễ bị bỏ sót? | Cần ghi rõ |
|---|---|---|---|
| **Primary store** | Database giao dịch, object store gốc | Thường đã có danh mục nhưng thiếu owner/mục đích | Tên asset, schema, region, quyền |
| **Replica / failover** | Read replica, cụm dự phòng | Sao chép tự động tạo thêm bản đầy đủ | Vùng, độ trễ, cách xóa, quyền truy cập |
| **Backup / snapshot** | Bản backup định kỳ, ảnh chụp volume | Không nằm trong schema của ứng dụng | Kho backup, vòng đời, khóa, khôi phục |
| **Cache / session store** | Redis, CDN cache, bộ nhớ ứng dụng | TTL và bản sao phân tán thay đổi liên tục | Nội dung cache, TTL, vùng, flush/invalidation |
| **Queue / event stream** | Message broker, dead-letter queue | Sự kiện giữ lại payload lâu hơn dự kiến | Topic, consumer, retention, bản sao |
| **ETL / staging** | Bảng tạm, file trung gian, data lake staging | Pipeline tạo bản dữ liệu ngoài database gốc | Source, job, vùng xử lý, cleanup |
| **Warehouse / BI** | Bảng phân tích, materialized view | Join dữ liệu tạo mức nhạy cảm mới | Lineage, trường cần, chính sách export |
| **Search / index** | Chỉ mục tìm kiếm, vector/index metadata | Chứa bản sao hoặc biểu diễn có khả năng truy ngược | Trường được index, quyền, xóa theo nguồn |
| **Log / trace / monitoring** | Request log, error tracking, telemetry | Thông tin nhạy cảm lọt qua lỗi/debug | Trường được ghi, redaction, thời hạn |
| **Export / file share** | CSV, Parquet, file gửi đối tác | Bị chuyển khỏi quyền kiểm soát nguồn | Người nhận, vị trí đích, hạn xóa |
| **Test / development** | Database thử nghiệm, snapshot clone | Sao chép dữ liệu sản xuất cho tiện kiểm thử | Dữ liệu thật/giả, biện pháp giảm nhạy cảm |
| **Third-party/SaaS** | Nhà cung cấp gửi email, hỗ trợ khách hàng | Dữ liệu đi ngoài ranh giới quản trị nội bộ | Nhà nhận, mục đích, loại dữ liệu, vị trí/tiểu xử lý |
| **Endpoint / local file** | Máy người dùng, máy kỹ sư, bộ nhớ trình duyệt | Lưu tải về ngoại tuyến ngoài kho chuẩn | Chủ thể, thiết bị quản lý, thời gian tồn tại |

**Không phải mọi hệ thống đều cần ghi từng địa chỉ bộ nhớ hay từng bản ghi cache.** Chọn cấp độ kiểm kê đủ để quản lý rủi ro, chứng minh chính sách và xác định điểm cần xóa. Với dữ liệu `Restricted`, có thể cần chi tiết đến bảng/cột, topic/event field và nơi nhận ngoài tổ chức; với dữ liệu đã công khai, inventory ở mức dataset và hệ thống có thể đủ.

## 4. Mô hình dữ liệu cho location inventory

Nên tách ba loại thực thể:

1. **Dataset:** nội dung dữ liệu có ý nghĩa nghiệp vụ, ví dụ `customer-contact` hoặc `order-fulfillment`.
2. **Location:** một vùng chứa/trạng thái lưu hoặc xử lý cụ thể, ví dụ `orders-db`, `warehouse.staging`, `email-provider`.
3. **Flow/lineage:** mối quan hệ dữ liệu được truyền, nhân bản hoặc biến đổi từ vị trí này sang vị trí kia.

Với mỗi location record, nên thu ít nhất các trường:

| Nhóm | Trường quan trọng | Mục đích |
|---|---|---|
| Định danh | `asset_id`, `dataset_id`, `location_id`, `resource_path` | Ghi đúng đối tượng, tránh trùng lặp |
| Mô tả | `data_types`, `schema`, `fields`, `classification` | Hiểu nội dung và độ nhạy cảm |
| Trách nhiệm | `owner`, `custodian`, `processor`, `contact` | Xác định người xác nhận và khắc phục |
| Hạ tầng | `environment`, `platform`, `account/project`, `region` | Xác định phạm vi quản trị và khu vực |
| Loại vị trí | `storage_role`, `processing_role`, `copy_of` | Phân biệt primary, replica, staging, export |
| Mục đích | `purpose`, `legal_or_policy_basis_ref`, `recipients` | Đánh giá việc tồn tại và chia sẻ có cần thiết |
| Quyền | `access_roles`, `network_boundary`, `encryption` | Liên kết với kiểm soát bảo vệ |
| Vòng đời | `created_by`, `retention_policy_ref`, `deletion_trigger`, `ttl` | Xác định nơi và lúc xóa |
| Bằng chứng | `evidence_source`, `observed_at`, `verified_by`, `confidence` | Phân biệt dữ liệu khai báo với vị trí đã kiểm chứng |
| Thay đổi | `last_modified`, `last_reviewed`, `status` | Phát hiện inventory lỗi thời |

**Không lưu khóa bí mật, access token, mật khẩu hoặc dữ liệu cá nhân thật ngay trong inventory.** Inventory chủ yếu ghi *metadata* và tham chiếu đến cơ chế kiểm soát; bản thân inventory cũng cần phân quyền, vì sơ đồ vị trí có thể tiết lộ kiến trúc hệ thống và các kho dữ liệu quan trọng.

### 4.1. Ví dụ một location record

Ví dụ YAML dưới đây là **mẫu minh họa trong bài**, không phải định dạng bắt buộc của công cụ nào:

~~~yaml
location_id: loc-customer-contact-primary
dataset_id: customer-contact
resource:
  logical_path: commerce-db/public/customers
  fields: [customer_id, email, phone]
  platform: managed_postgresql
  environment: production
  account: commerce-prod
  region: region-a              # Mã vùng minh họa
  storage_role: primary
  processing_role: operational
governance:
  owner: customer-platform-team
  custodian: database-platform-team
  classification: restricted
  purposes: [account_management, transaction_notice]
  recipients: [identity_service, notification_service]
  policy_ref: policies/customer-data
protection:
  at_rest_encryption: required
  in_transit_encryption: required
  access_policy_ref: policies/customer-access
lifecycle:
  retention_ref: policies/customer-retention
  deletion_triggers: [purpose_end, qualified_deletion_request]
discovery:
  method: cloud_inventory_and_schema_review
  observed_at: 2026-11-30
  verified_by: customer-platform-team
  confidence: confirmed
status: active
~~~

Trường `deletion_triggers` không tự định nghĩa nghĩa vụ xóa. Quy tắc tương ứng còn phải ghi thời hạn, căn cứ, ngoại lệ được phê duyệt và cách xử lý bản sao/backup. Tương tự, `region` được gắn với thành phần tài nguyên theo bằng chứng kỹ thuật; không suy ra rằng mọi đường xử lý phát sinh từ đây cũng ở cùng region.

### 4.2. Ví dụ danh mục một dataset có nhiều location

| Location ID | Vai trò | Vùng | Dữ liệu | Owner | Mục đích/retention |
|---|---|---|---|---|---|
| `loc-01` | Primary DB | region-a | Email, phone, customer ID | Customer Platform | Quản lý tài khoản theo policy |
| `loc-02` | Read replica | region-b | Bản sao gần đủ của primary | DB Platform | Dự phòng; đồng bộ xóa |
| `loc-03` | Backup object store | region-b | Backup mã hóa | Backup Platform | Khôi phục; vòng đời backup |
| `loc-04` | Notification queue | region-a | Email và metadata sự kiện | Messaging Platform | Gửi thông báo; retention queue |
| `loc-05` | Email provider | Location cần được xác minh với nhà cung cấp | Email người nhận và nội dung gửi | Vendor Owner | Gửi thông báo; điều khoản nhận và xóa |
| `loc-06` | Analytics warehouse | region-a | Customer ID được kiểm soát và chỉ số | Data Platform | Phân tích được phê duyệt |
| `loc-07` | Log/trace | region-a | Chỉ metadata không nhạy cảm theo thiết kế | SRE | Vận hành; retention log |

Danh mục trên minh họa cách một loại thông tin có thể đi qua nhiều bản sao. Không thể coi `loc-05` là đã được xác minh chỉ vì ứng dụng gọi API của nhà cung cấp; phải thu thập thông tin hợp đồng, cấu hình dịch vụ và đường xử lý thực tế trong phạm vi khả thi.

## 5. Vẽ data location và luồng truyền dữ liệu

Danh sách location đơn thuần cho biết những nơi đã phát hiện. **Data flow** làm rõ dữ liệu di chuyển bằng cách nào, biến đổi ở đâu và tạo ra bản sao nào.

~~~mermaid
flowchart LR
  U["Người dùng<br/>nhập thông tin"] --> API["Ứng dụng/API<br/>kiểm tra mục đích"]
  API --> DB[("Primary database<br/>region-a")]
  DB --> REPL[("Read replica<br/>region-b")]
  DB --> BK[("Backup mã hóa<br/>region-b")]
  API --> Q["Queue thông báo<br/>region-a"]
  Q --> MAIL["Nhà cung cấp email<br/>vị trí cần xác minh"]
  DB --> ETL["ETL / staging<br/>region-a"]
  ETL --> WH[("Warehouse<br/>region-a")]
  API --> LOG["Log / trace<br/>đã giảm thiểu"]
  ETL --> EXPORT["Xuất báo cáo<br/>theo quyền"]
~~~

Mỗi cạnh trong sơ đồ nên có metadata: **loại dữ liệu**, tác vụ/mục đích, nguồn và đích, tần suất, giao thức, mã hóa khi truyền, người vận hành và quy tắc lưu giữ tại đích. Các cạnh có thể mang **tập con** của dataset gốc; không tự gán cho warehouse cùng loại trường với primary nếu pipeline đã lọc.

Ví dụ metadata một luồng:

~~~yaml
flow_id: flow-transaction-notice
from_location: loc-customer-contact-primary
to_location: loc-04
trigger: order_confirmed
purpose: transaction_notice
fields: [email, order_id, notice_template_id]
transport: authenticated_tls
transformation: select_required_fields
downstream: [loc-05]
retention_ref: policies/notification-queue
review_owner: notification-platform-team
~~~

Lưu ý `order_id` tuy không phải email cũng là định danh có thể nối lại dữ liệu giao dịch. Thông tin nào được coi là nhạy cảm cần xem xét theo bối cảnh và quyền tra cứu, không chỉ theo tên cột.

## 6. Quy trình khám phá và xác minh data location

### Bước 1: Chốt phạm vi và mức chi tiết

Chọn hệ thống/nghiệp vụ, môi trường và loại dữ liệu cần kiểm kê: ví dụ **mọi nơi chứa email khách hàng** hoặc **mọi nơi lưu dữ liệu đơn hàng**. Xác định mức nhạy cảm, mục đích và độ chi tiết cần thiết: dataset, bảng, cột, đường dẫn JSON, topic hoặc bản sao.

Không nên bắt đầu bằng một đợt quét toàn bộ payload sản xuất không giới hạn; cách này dễ tạo thêm bản sao dữ liệu nhạy cảm trong chính công cụ discovery.

### Bước 2: Thu metadata hạ tầng và ứng dụng

Nguồn gợi ý gồm:

- Danh mục database instance, schema, bảng, view và cột.
- Danh mục bucket, prefix, object lifecycle, index tìm kiếm và kho file.
- Cấu hình queue/topic, retention, dead-letter queue, consumer.
- Danh sách dịch vụ, job ETL, dashboard BI, destinations và data contracts.
- Cấu hình replica/failover, backup/snapshot, cross-region copy, cơ chế DR.
- Cấu hình cache, CDN, log pipeline, error tracking, trace, máy phát triển và export.
- Hợp đồng, bảng mô tả dịch vụ và cấu hình tài khoản của nhà cung cấp/đối tác.

Với PostgreSQL, một truy vấn metadata đọc **tên schema, bảng, cột**, không lấy nội dung bản ghi:

~~~sql
SELECT
    table_schema,
    table_name,
    column_name,
    data_type,
    is_nullable
FROM information_schema.columns
WHERE table_schema NOT IN ('pg_catalog', 'information_schema')
ORDER BY table_schema, table_name, ordinal_position;
~~~

Truy vấn này **không** phát hiện dữ liệu trong cache, backup, storage bên ngoài, hệ thống nhận hay các cột có nội dung tự do. Quyền truy vấn metadata cũng có thể hạn chế những bảng mà tài khoản được phép nhìn thấy. Nên kết hợp kết quả với cấu hình và xác nhận của chủ sở hữu.

### Bước 3: Truy vết đường tạo bản sao và điểm thoát

Lần theo từng đầu ra của dữ liệu gốc: replication, message producer, consumer, batch job, BI extract, API của đối tác, webhook, báo cáo tải về. Với mỗi nhánh, đặt câu hỏi:

- Có **ghi bản mới** hay chỉ xử lý trong bộ nhớ? Bản tạm tồn tại bao lâu?
- Hệ thống đích có phân quyền và vòng đời xóa riêng không?
- Có chuyển vùng, tài khoản cloud, nhà cung cấp hoặc loại môi trường không?
- Bản sao giữ nguyên cột nhạy cảm hay đã giảm thiểu, mã hóa, masking, tổng hợp?
- Có xuất tiếp sang nhà cung cấp phụ, máy người dùng hoặc công cụ phân tích khác không?

Đừng chỉ kiểm tra kết nối đang chạy. Một export CSV đã được tải về từ tháng trước có thể vẫn tồn tại trong một thư mục hoặc môi trường chia sẻ mặc dù pipeline xuất đã bị tắt.

### Bước 4: Đánh dấu độ tin cậy của phát hiện

Phân biệt:

| Trạng thái | Ý nghĩa | Ví dụ bằng chứng |
|---|---|---|
| `declared` | Vị trí do đội dự án tự khai báo | Sơ đồ kiến trúc, tài liệu triển khai |
| `observed` | Có bằng chứng tự động ghi nhận | API tài nguyên, cấu hình IaC, job manifest, metadata |
| `confirmed` | Chủ sở hữu xác nhận phù hợp với thực tế | Duyệt inventory, đối chiếu hiện trạng và luồng |
| `needs_review` | Thiếu owner, vùng hoặc loại dữ liệu | Backup không rõ location, webhook ngoài danh mục |
| `retired_pending_deletion` | Đã ngừng sử dụng nhưng vẫn còn bản sao | Snapshot hoặc bucket cũ cần xử lý |

Mỗi phát hiện nên có `observed_at` và `evidence_ref` để tránh dùng thông tin từ lần quét cũ như trạng thái hiện tại. **Không tự gán “confirmed” chỉ vì có kết quả từ một công cụ đơn lẻ.**

### Bước 5: Đối chiếu và yêu cầu bổ sung

Đối chiếu bản đồ dữ liệu với owner kỹ thuật, chủ sở hữu nghiệp vụ, đội bảo mật và bên chịu trách nhiệm nhà cung cấp. Kết quả cần làm rõ các vị trí “unknown”, dữ liệu được lưu không cần thiết, đường chia sẻ không có phê duyệt hoặc nơi chưa thể kiểm soát retention.

### Bước 6: Đưa discovery thành quy trình liên tục

Thêm điểm kiểm soát khi:

- Tạo database, bucket, queue/topic, index, backup job hoặc replica mới.
- Sửa schema, thêm cột nhạy cảm hoặc bật telemetry/debug.
- Deploy pipeline ETL, tích hợp nhà cung cấp, mở export API.
- Đổi region, account, chủ sở hữu hoặc môi trường hạ tầng.
- Xóa/di chuyển tài nguyên hoặc thay chính sách lưu giữ.

Kiểm kê theo đợt vẫn hữu ích, nhưng không đủ nếu hệ thống tạo bản sao liên tục. Có thể liên kết registry với IaC, CMDB, data catalog, pipeline metadata và quy trình phê duyệt thay đổi.

## 7. Gắn data location với phân loại và chính sách tối thiểu hóa

Data location cho phép biến câu “dữ liệu `Restricted` phải được bảo vệ” thành các câu hỏi có thể kiểm chứng tại từng nơi:

| Tình huống | Câu hỏi kiểm soát | Hành động phù hợp |
|---|---|---|
| Email tồn tại trong bảng khách hàng | Ai được đọc bản rõ? Cần những cột nào? | Quyền theo tác vụ, masking, mã hóa phù hợp |
| Bảng được sao chép sang warehouse | Có cần email để tính doanh thu không? | Loại cột dư thừa trước ETL, kiểm soát join |
| Queue giữ payload giao hàng | TTL và dead-letter queue có phù hợp không? | Giảm trường, retention và giám sát consumer |
| Log chứa request body | Tại sao log cần email hoặc địa chỉ? | Bỏ trường nhạy cảm, redact tại nguồn |
| Dữ liệu bị export sang nhà cung cấp | Người nhận, mục đích và đích lưu có được kiểm chứng không? | Phê duyệt đích và chia sẻ tối thiểu; theo dõi xóa |
| Snapshot chuyển sang region khác | Vùng mới có nằm trong chính sách cho phép không? | Rà soát trước chuyển, điều chỉnh retention/khóa |
| Database clone trong test | Có cần dữ liệu thật để kiểm thử? | Ưu tiên dữ liệu giả lập/tổng hợp, giới hạn bản sao |

**Mặc định lan truyền nhãn bảo vệ cho bản sao**, sau đó chỉ đánh giá giảm nhãn nếu nội dung, khả năng liên kết và ngữ cảnh đầu ra đã được xác minh. Dữ liệu đã mã hóa vẫn có thể thuộc mức nhạy cảm cao; mã hóa không tự thay đổi mục đích xử lý hay tính cần thiết của vị trí lưu.

### 7.1. Vị trí dữ liệu và phân quyền

Inventory cần liên kết vị trí với **quyền đọc/sửa/xóa**, quyền xuất hàng loạt và quyền khôi phục snapshot. Hai hệ thống có cùng dữ liệu có thể có rủi ro khác nhau: một nơi chỉ dịch vụ xử lý đơn được truy cập, nơi khác tài khoản báo cáo có thể đọc toàn bộ bảng.

Khi thực thi kiểm soát, cần xác minh quyền tại CSDL, ứng dụng/API, data warehouse, bộ lưu trữ file và tài khoản nhà cung cấp. Một chính sách UI không ngăn tài khoản backend hoặc tác vụ batch truy cập dữ liệu.

### 7.2. Vị trí và đường chuyển dữ liệu

Một nguồn nằm trong region được phê duyệt chưa chứng minh mọi job xử lý, log, backup hay hệ thống nhận cũng nằm trong phạm vi đó. Để đánh giá ranh giới xử lý/chia sẻ, cần nhìn đủ các **đỉnh và cạnh** trong data flow.

Việc “đã bật TLS” chỉ bảo vệ đường truyền theo cấu hình, không cho biết dữ liệu có được phép chuyển đến người nhận hay vùng hạ tầng đó không. Yêu cầu về nơi xử lý hoặc chuyển ra ngoài phải được đánh giá theo chính sách nội bộ và nghĩa vụ áp dụng.

## 8. Data location trong retention và xóa dữ liệu

Thời hạn lưu không nên được xác định từ tên server. Cùng một loại dữ liệu có thể lưu ở nhiều nơi cho mục đích và thời hạn khác nhau: xử lý đơn, giám sát vận hành, giải quyết tranh chấp hoặc phục hồi sự cố.

Quy trình xóa cần dựa vào **bản đồ location**:

1. Xác định dataset/bản ghi và sự kiện kích hoạt xóa theo chính sách hợp lệ.
2. Tra cứu các vị trí nguồn, bản sao và đích nhận từ lineage.
3. Xác định biện pháp cho từng vị trí: xóa bản ghi, xóa object, vô hiệu cache, cập nhật index, đặt TTL, yêu cầu bên nhận xóa.
4. Xử lý backup theo cơ chế vòng đời và khôi phục của hệ thống; không tự nhận đã xóa tức thời từng bản ghi nếu backup không hỗ trợ.
5. Theo dõi các vị trí chưa thể xử lý, thời hạn dự kiến theo chính sách và ngoại lệ được phê duyệt.
6. Kiểm chứng: log job xóa **không chứa dữ liệu nhạy cảm**, trạng thái bản sao, hành vi tìm kiếm/đọc lại, quy trình xóa lại khi restore.
7. Đánh dấu kết quả trong inventory và lưu bằng chứng phù hợp cho kiểm toán.

Ví dụ ma trận xóa:

| Location | Cách xử lý minh họa | Điều kiện xác minh |
|---|---|---|
| Database vận hành | Xóa/cập nhật dữ liệu hoặc tách trường theo chính sách | Truy vấn/ứng dụng không còn trả dữ liệu bị xóa |
| Read replica | Đồng bộ thao tác xóa và kiểm tra độ trễ | Replica đã bắt kịp trạng thái nguồn |
| Search index | Xóa document hoặc trường được index | Không tìm lại được theo ID/các truy vấn liên quan |
| Cache | Invalidate key hoặc hết TTL có kiểm soát | Không còn dữ liệu ở các node cần thiết |
| Warehouse | Propagate deletion/correction theo lineage | Bảng phái sinh không còn bản ghi ngoài phạm vi lưu |
| Log | Redaction, xóa theo chính sách hoặc vòng đời log | Kiểm chứng log pipeline và thời hạn giữ |
| Backup | Theo vòng đời backup và cơ chế xử lý dữ liệu hồi phục | Không đưa dữ liệu đã xóa trở lại production sau restore |
| Nhà cung cấp | Gửi yêu cầu xử lý theo thỏa thuận/quy trình | Có xác nhận hoặc bằng chứng hoàn thành phù hợp |
| Export cục bộ | Thu hồi/xóa theo phạm vi kiểm soát thực tế | Trạng thái người nhận/thiết bị được cập nhật |

**Không suy luận “đã xóa dữ liệu” chỉ từ việc xóa primary database.** Cũng không nên mặc định phá hủy khóa dùng chung như một cách xóa riêng một khách hàng; phạm vi khóa và các bản sao bản rõ phải được đánh giá trước.

## 9. Tình huống thực hành: phát hiện vị trí ngoài sơ đồ ban đầu

Một nhóm phát triển ứng dụng đặt hàng mô tả kiến trúc ngắn gọn:

~~~text
Web app -> Orders API -> PostgreSQL (production)
~~~

Trong đợt kiểm kê, nhóm phát hiện thêm:

- CSDL có read replica ở vùng dự phòng và snapshot hằng ngày.
- `Orders API` đưa `customer_email`, `delivery_address` vào thông điệp tạo đơn.
- Dead-letter queue giữ các thông điệp thất bại lâu hơn queue chính.
- Một job hằng đêm đẩy toàn bộ bảng `orders` sang warehouse để tính doanh thu.
- Nhân viên hỗ trợ từng xuất CSV chứa tên, email và trạng thái đơn ra hệ thống chia sẻ file.
- Nhóm QA có bản sao dữ liệu khách hàng thật được chụp vài tháng trước.
- Hệ thống APM ghi body request khi có lỗi một số endpoint.
- Một đối tác giao hàng nhận địa chỉ và điện thoại người nhận.

### Yêu cầu

1. Liệt kê tối thiểu **tám location record** và xác định mỗi nơi thuộc loại primary, replica, queue, log, warehouse, export, test hay third-party.
2. Đánh dấu vị trí nào có thể chứa dữ liệu cá nhân và vị trí nào chưa rõ **region, owner, mục đích hoặc retention**.
3. Vẽ luồng từ API đến warehouse, queue, APM và đối tác; chỉ ra nguồn tạo mỗi bản sao.
4. Đề xuất ba thay đổi để giảm vị trí lưu dữ liệu không cần thiết.
5. Phác thảo kế hoạch đáp ứng một yêu cầu xóa hợp lệ mà không khẳng định đã xóa toàn bộ backup ngay lập tức.

### Hướng giải tham khảo

Bảng dưới là ví dụ các bản ghi cần tạo; giá trị chưa xác minh được ghi là `needs_review`:

| Vị trí | Vai trò | Vấn đề trọng tâm | Hành động |
|---|---|---|---|
| PostgreSQL production | Primary | Trường nhạy cảm và quyền DB | Phân loại theo cột, giới hạn quyền |
| Read replica | Replica | Địa điểm/vòng đời và đồng bộ xóa | Đối chiếu cấu hình replication |
| Snapshot store | Backup | Lưu giữ, khóa và khôi phục | Ghi chính sách backup và kiểm thử restore |
| Queue xử lý đơn | Queue | Payload chứa thông tin cá nhân | Giảm trường/TTL, kiểm tra consumer |
| Dead-letter queue | Queue phụ | Payload tồn tại lâu hơn dự kiến | Chính sách retention/retry/xóa riêng |
| Data warehouse | Derived copy | Toàn bảng được xuất dù chỉ cần doanh thu | ETL tối thiểu hóa cột, kiểm soát kết quả tổng hợp |
| Hệ thống chia sẻ file | Export | CSV có dữ liệu liên hệ, đích và người nhận | Rà soát quyền, vòng đời, thu hồi bản dư thừa |
| QA database | Test copy | Dữ liệu thật ngoài production | Thay bằng dữ liệu giả lập/tổng hợp |
| APM | Log/monitoring | Request body nhạy cảm | Tắt ghi payload hoặc redact tại nguồn |
| Delivery provider | Third party | Vị trí xử lý của bên nhận chưa được kiểm chứng | Xác minh điều khoản, phạm vi nhận và xóa |

Ba cải tiến có tác động lớn: **ngăn gửi dữ liệu nhạy cảm vào APM**, **thay bản sao production ở QA bằng dữ liệu giả**, và **giảm trường ETL để warehouse không nhận email/địa chỉ nếu báo cáo doanh thu không cần**. Tiếp đó cần kiểm soát export CSV và giảm payload queue theo mục đích.

Với yêu cầu xóa, nhóm tra cứu toàn bộ location record liên quan customer/order, xác định nghĩa vụ còn lưu, xử lý ở primary, replica, cache, search, warehouse, QA, file share và đối tác, theo dõi snapshot/backup theo quy trình được phê duyệt, rồi đối chiếu bằng chứng. Những nơi chưa có thông tin phải để trạng thái cần xác minh, không tự đánh dấu đã hoàn thành.

**Tiêu chí đạt:** bản đồ có cả *location + flow*, chỉ rõ **source, owner, nhãn, mục đích, vùng, nơi nhận và thời điểm kết thúc lưu giữ**; đề xuất giảm dữ liệu dựa vào nhu cầu thực tế của từng hệ thống.

## 10. Sai lầm thường gặp

| Sai lầm | Vì sao nguy hiểm | Cách cải thiện |
|---|---|---|
| “Dữ liệu chỉ nằm trong database sản xuất” | Bỏ sót backup, replica, cache, log và đối tác | Truy vết theo flow và phát hiện từng bản sao |
| “Hệ thống chạy ở region-a nên mọi dữ liệu ở region-a” | Pipeline, backup hoặc bên nhận có thể chạy nơi khác | Ghi riêng storage, processing và transfer |
| Gán nhãn theo tên bucket mà không xem nội dung | Bucket chứa nhiều dataset và mức nhạy cảm | Phân loại theo dataset/trường; liên kết location |
| Xem kết quả quét tự động là đã kiểm chứng | Thiếu tài khoản, nhà cung cấp hoặc luồng cũ | Lưu nguồn bằng chứng, owner, confidence, thời gian |
| Chỉ lưu IP/server name | Không diễn đạt mục đích, chủ sở hữu, vòng đời | Dùng asset ID + metadata quản trị |
| Không ghi queue lỗi và dữ liệu tạm | Có thể giữ payload lâu hơn luồng chính | Kiểm tra dead-letter queue, staging, cache |
| Dùng dữ liệu thật trong môi trường test mà không kiểm kê | Phạm vi truy cập mở rộng | Dữ liệu tổng hợp và chính sách riêng cho test |
| Coi dữ liệu đã mã hóa là không cần quản lý location | Bản rõ vẫn ở nơi giải mã; khóa và backup tồn tại | Giữ nhãn/lineage, kiểm soát quyền và vị trí |
| Coi xóa primary là đã xử lý mọi bản | Bản sao hoặc restore đưa dữ liệu trở lại | Dùng ma trận xóa theo location và xác minh |
| Inventory không cập nhật khi deploy | Bản đồ nhanh chóng lỗi thời | Gắn cập nhật với tạo tài nguyên/pipeline và review |

## 11. Checklist vận hành data location inventory

- [ ] Mỗi dataset quan trọng có `dataset_id`, owner, mục đích và mức phân loại.
- [ ] Có location record cho primary, replica, backup, cache, queue, warehouse, log, export, test và bên thứ ba khi tồn tại.
- [ ] Mỗi location có định danh logic **và** hạ tầng/vùng xử lý khi xác định được.
- [ ] Những vị trí chưa rõ được ghi `needs_review` kèm người chịu trách nhiệm xác minh.
- [ ] Có bản đồ luồng source → destination, loại trường được truyền và mục đích.
- [ ] Inventory được kiểm chứng bằng metadata kỹ thuật, cấu hình và xác nhận của owner.
- [ ] Mọi vị trí nhận dữ liệu nhạy cảm có kiểm soát quyền, mã hóa/masking và retention phù hợp.
- [ ] Dữ liệu không cần ở warehouse, queue, APM, QA hay export được loại bỏ hoặc giảm thiểu.
- [ ] Yêu cầu xóa được truyền đến bản sao/đích nhận theo khả năng và chính sách; backup có quy trình riêng.
- [ ] Khi thay region, provider, schema, pipeline hoặc chính sách, inventory được rà soát và cập nhật.
- [ ] Mỗi bản ghi inventory có bằng chứng, thời điểm xác minh và chủ sở hữu giải trình.
- [ ] Chính inventory được bảo vệ; không ghi plaintext nhạy cảm, credential hoặc secret vào metadata.

**Điểm cần ghi nhớ:** *Data location* không chỉ là địa chỉ của một database. Đó là bản đồ **mọi nơi dữ liệu được lưu, xử lý, sao chép và chuyển đi**, gắn với người chịu trách nhiệm, loại dữ liệu, mục đích, kiểm soát và thời hạn. Chỉ khi biết đủ các vị trí, một tổ chức mới có thể thực hiện classification, tối thiểu hóa, masking, retention và xóa dữ liệu một cách nhất quán trên toàn bộ vòng đời.


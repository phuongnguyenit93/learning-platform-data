# Data copy: kiểm kê và kiểm soát các bản sao dữ liệu

**Data copy (bản sao dữ liệu)** là một lần dữ liệu từ nguồn được **sao chép, lưu lại hoặc tạo thành một bản dẫn xuất** tại vị trí khác để phục vụ mục đích cụ thể, chẳng hạn truy vấn nhanh, dự phòng, phân tích, kiểm thử hay chia sẻ với nhà cung cấp. Một bản sao có thể chứa toàn bộ dữ liệu, vài trường, bản ghi được lọc hoặc giá trị đã biến đổi. Bản sao cũng có thể chỉ tồn tại tạm thời trong cache, queue hoặc log.

Trong chương **Inventory dữ liệu** của module `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION`, mục tiêu là **biết dữ liệu được sao chép ở đâu, vì sao có bản sao, ai chịu trách nhiệm, nó nhạy cảm đến mức nào và khi nào phải xử lý hết hạn**. Khả năng kiểm kê này nối trực tiếp đến phân loại, gắn nhãn nhạy cảm, tối thiểu hóa thu thập/chia sẻ, masking, retention, xóa dữ liệu, cũng như bảo vệ log, backup và dữ liệu thử nghiệm trong toàn bộ vòng đời.

> **Nguyên tắc:** Một bản ghi đã được bảo vệ hoặc xóa ở cơ sở dữ liệu nguồn chưa có nghĩa các bản sao của nó đã được bảo vệ hoặc xử lý xong. Mọi nơi có thể đọc, tái sử dụng hoặc khôi phục dữ liệu đều cần được xem xét trong phạm vi kiểm kê.

## 1. Hiểu đúng “copy” trong hệ thống dữ liệu

Bản sao không nhất thiết phải là một bảng dữ liệu trùng tên. Một sự kiện được gửi qua message broker, file CSV tải xuống, snapshot của volume, hàng log chứa request body hoặc bảng tổng hợp từ dữ liệu cá nhân đều có thể là một dạng bản sao hoặc dữ liệu dẫn xuất cần quản lý.

| Dạng dữ liệu | Có tạo thêm dữ liệu được giữ ở nơi khác không? | Ví dụ | Lưu ý kiểm kê |
| --- | --- | --- | --- |
| **Replica (bản sao đồng bộ/bất đồng bộ)** | Thường có | Read replica của cơ sở dữ liệu giao dịch. | Theo dõi nguồn, vùng, vai trò, quyền, cơ chế đồng bộ và phạm vi dữ liệu. |
| **Backup/snapshot** | Có | Snapshot hằng ngày, bản sao phục hồi tại vùng khác. | Ghi chu kỳ tạo, nơi lưu, thời hạn và quy trình khôi phục/xử lý dữ liệu đã xóa. |
| **Cache** | Có thể có, thường ngắn hạn | Cache hồ sơ khách hàng trong Redis. | TTL, khóa cache, giá trị chứa trường nhạy cảm nào và cơ chế vô hiệu hóa. |
| **Event/queue/DLQ** | Có trong thời gian thông điệp được giữ | Sự kiện tạo đơn và hàng đợi lỗi (dead-letter queue). | Payload, người tiêu thụ, retention, retry và khả năng thông điệp bị phát lại. |
| **Log/trace** | Có nếu ghi giá trị dữ liệu | HTTP access log, application log, distributed trace. | Có ghi body, header, token, email, địa chỉ hoặc lỗi chứa PII không? |
| **Kho phân tích/dữ liệu dẫn xuất** | Có thể có | ETL sang warehouse, bảng tổng hợp, feature store. | Lineage, trường giữ lại, khả năng liên kết về cá nhân và thời hạn riêng. |
| **File export / đối tác** | Có khi xuất hoặc gửi payload | CSV cho vận hành, dữ liệu giao hàng gửi hãng vận chuyển. | Người nhận, hợp đồng xử lý, phạm vi cột và cách hết hạn/xóa. |
| **Dev/test/staging** | Có nếu lấy dữ liệu thật từ môi trường khác | Bản khôi phục production vào staging. | Đây là luồng rủi ro cao; ưu tiên dữ liệu giả/tổng hợp. |
| **Database view thông thường** | Thường **không** tạo bản sao vật lý thường trực | `CREATE VIEW` chỉ lưu định nghĩa truy vấn. | Vẫn cần kiểm kê **khả năng truy cập/chia sẻ**, quyền và nguồn; materialized view thì có dữ liệu lưu riêng. |

**Phân biệt bản sao vật lý với luồng truy cập:** API tra cứu bản ghi tại nguồn có thể không tạo một kho lưu mới; nhưng phản hồi API vẫn là điểm dữ liệu được truyền sang bên nhận. Ngược lại, materialized view, bản export hoặc cache là bản sao cần quản lý vòng đời như một tài sản dữ liệu riêng.

**Phân biệt sao chép và biến đổi:** dữ liệu đã băm, giả danh hóa, cắt bớt cột hoặc tổng hợp **vẫn có thể chứa thông tin liên kết hoặc cho phép tái nhận diện**. Không tự xem dữ liệu là “ẩn danh” chỉ vì đã bỏ trường `name` hoặc mã hóa định danh.

## 2. Vì sao kiểm kê data copy là việc bắt buộc trong bảo vệ dữ liệu?

Giả sử dịch vụ đơn hàng có địa chỉ người mua được cấp quyền nghiêm ngặt. Một job phân tích sao chép mọi đơn sang warehouse, một middleware ghi toàn bộ JSON vào log, bộ phận hỗ trợ tải CSV và môi trường staging sử dụng snapshot production. Nếu chỉ lập inventory cho bảng `orders`, tổ chức sẽ **không biết đầy đủ những nơi đang chứa địa chỉ**.

Các hệ quả thường gặp:

- **Lộ lọt ở nơi kiểm soát yếu hơn:** bản sao đặt ở công cụ log, máy tính cá nhân hoặc staging có thể có quyền truy cập rộng hơn nguồn.
- **Trùng mục đích hoặc không có mục đích:** bản sao toàn bộ hồ sơ được tạo “cho tiện” dù consumer chỉ cần trạng thái đơn.
- **Retention không nhất quán:** bản ghi đã xóa ở nguồn nhưng còn trong backup, index, export, queue lỗi và dữ liệu thử nghiệm.
- **Khó thực hiện yêu cầu dữ liệu:** khi người dùng yêu cầu truy cập, chỉnh sửa hoặc xóa theo quy trình áp dụng, không biết bản sao nào liên quan.
- **Tăng chi phí và độ phức tạp:** sao chép kéo theo storage, mạng, indexing, backup, chính sách truy cập, kiểm toán và công việc migration.
- **Khó điều tra sự cố:** thiếu thông tin nguồn gốc, nơi nhận và các phiên bản làm chậm việc xác định phạm vi bị ảnh hưởng.

Mục tiêu của inventory không chỉ là đếm số bản sao. Cần chứng minh **tính cần thiết, phân loại đúng mức độ nhạy cảm và khả năng kiểm soát vòng đời** tại từng nơi.

## 3. Những thuộc tính cần ghi cho mỗi bản sao

Một **copy register (sổ kiểm kê bản sao)** có thể tổ chức theo mỗi bản sao/luồng tạo bản sao. Mỗi mục phải có định danh riêng, trỏ đến tài sản nguồn và mô tả cả vị trí lẫn cách vận hành.

| Trường kiểm kê | Câu hỏi cần trả lời | Giá trị minh họa |
| --- | --- | --- |
| `copy_id` | Định danh ổn định của bản sao/luồng? | `shipment_export_v1` |
| `source_asset` | Dữ liệu gốc đến từ đâu? | `orders_prod.delivery_details` |
| `destination` | Được chuyển/lưu ở đâu? | API của đơn vị giao hàng |
| `copy_type` | Replica, backup, cache, log, event, export, dataset dẫn xuất...? | `third_party_payload` |
| `creation_trigger` | Khi nào bản sao xuất hiện? | Khi xác nhận yêu cầu giao hàng |
| `purpose` | Mục đích hiện tại, cụ thể? | Tạo và hoàn tất vận đơn |
| `data_fields` | Những trường hoặc nhóm dữ liệu nào? | Mã vận đơn, tên, địa chỉ nhận |
| `classification` | Nhãn dữ liệu theo chính sách? | Thông tin cá nhân, nội bộ |
| `transformation` | Được cắt cột, mask, mã hóa hay tổng hợp? | Projection chỉ lấy trường giao hàng |
| `owner` | Ai chịu trách nhiệm nghiệp vụ/kỹ thuật? | Nhóm fulfillment + tích hợp |
| `processor_or_recipient` | Đội/nhà cung cấp/hệ thống nào nhận? | Nhà vận chuyển đã được duyệt |
| `access_controls` | Ai được đọc, sửa, export, restore? | Tài khoản dịch vụ được cấp quyền |
| `retention_rule` | Thời hạn hoặc sự kiện kết thúc nhu cầu? | Theo chính sách giao hàng và nghĩa vụ liên quan |
| `deletion_mechanism` | Làm sao xóa/hết hạn ở nơi nhận? | Theo cơ chế API/quy trình của đối tác |
| `restore_or_replay_behavior` | Backup, DLQ và phát lại có tái tạo dữ liệu cũ không? | Kiểm tra lại trạng thái dữ liệu sau restore/replay |
| `location` | Vùng/môi trường tài nguyên? | Production, vùng được phê duyệt |
| `last_reviewed` | Lần xác minh gần nhất? | Ngày review, trạng thái và người duyệt |

Tổ chức có thể bổ sung mức độ nhạy cảm, cơ sở xử lý, luồng chuyển ra ngoài tổ chức, độ trễ đồng bộ, số lượng bản ghi, kích thước, RTO/RPO và mã liên kết đến sơ đồ kiến trúc. **Không nhất thiết mọi cột phải có mặt trên cùng một biểu mẫu**; điều quan trọng là có thể truy vết khi cần.

Đối với dữ liệu nhiều tầng, phải ghi **lineage (dòng nguồn gốc)**: bản sao B lấy từ A; bản dẫn xuất C lấy từ B; báo cáo D sử dụng C. Không đủ nếu chỉ ghi “nằm ở warehouse”.

## 4. Vẽ bản đồ nơi dữ liệu được nhân bản

Ví dụ luồng dữ liệu của một đơn hàng:

```mermaid
flowchart TB
    U["Người mua"] --> A["Order API"]
    A --> DB[("Primary DB\nđơn + địa chỉ giao")]
    DB --> RR[("Read replica")]
    DB --> BK[("Backup / snapshot")]
    DB --> CDC["CDC / outbox"]
    CDC --> Q["Message broker / DLQ"]
    Q --> W[("Warehouse / báo cáo")]
    Q --> S["Shipping adapter"]
    S --> P["Đối tác giao hàng"]
    A --> L[("Log / trace")]
    DB --> C[("Cache / search index")]
    DB -. "Không tự sao chép dữ liệu thật" .-> T["Dev / test: dữ liệu giả"]
```

Các đường trong sơ đồ biểu thị **những vị trí có thể nhận dữ liệu**; không có nghĩa mọi điểm bắt buộc phải chứa toàn bộ địa chỉ hay hồ sơ khách hàng. Thiết kế tối giản là giảm trường được đưa qua từng cạnh, hoặc bỏ hẳn bản sao không có mục đích.

Để đọc sơ đồ, hỏi cho từng đường:

1. **Nguồn:** Bản ghi/trường ban đầu là gì? Có chứa dữ liệu cá nhân hoặc bí mật?
2. **Đường đi:** Dữ liệu được đẩy theo event, CDC, replication, batch export hay yêu cầu đồng bộ?
3. **Đích:** Nơi nhận có lưu dữ liệu hay chỉ xử lý tạm? Có thể có bản sao tiếp theo không?
4. **Mục đích:** Bên nhận cần toàn bộ bản ghi hay chỉ một số trường?
5. **Thời điểm kết thúc:** Sau sự kiện nào dữ liệu không còn cần? TTL, vòng đời bản sao và điều kiện xóa là gì?
6. **Sự cố:** Nếu nguồn bị sửa/xóa, bản sao nhận thay đổi ra sao? Nếu bị restore/replay, dữ liệu cũ có tái xuất hiện không?

**Lưu ý về log:** ngay cả khi code nghiệp vụ không gọi hàm lưu PII, bộ ghi log ở gateway, framework, APM hoặc proxy có thể tự thu header/body. **Lưu ý về queue:** thông điệp thành công có thể được giữ theo retention, còn thông điệp lỗi bị đưa sang DLQ với thời hạn khác.

## 5. Cách phát hiện bản sao trong dự án thực tế

### Bước 1: Bắt đầu từ tài sản nguồn và trường nhạy cảm

Chọn một tập dữ liệu cụ thể, chẳng hạn `orders.delivery_address`, rồi xác định nhãn phân loại, người sở hữu và những mục đích sử dụng. Ưu tiên dữ liệu nhận dạng cá nhân, thông tin tài chính, dữ liệu xác thực, bí mật kinh doanh và các tập dữ liệu có nhiều tích hợp.

Không cố gắng khám phá cả hệ thống một lần. Có thể bắt đầu với một luồng nghiệp vụ quan trọng, sau đó mở rộng theo quan hệ nguồn–đích.

### Bước 2: Duyệt qua các điểm có thể tạo copy

Kiểm tra theo các nhóm bằng chứng:

| Nguồn bằng chứng | Có thể phát hiện |
| --- | --- |
| Data catalog, schema registry, bảng hệ thống DB | Bảng, cột, view/materialized view, replica, schema event. |
| IaC và cấu hình hạ tầng | Backup policy, snapshot, bucket, cache, queue, data replication. |
| ETL/ELT, DAG, CDC connector | Tuyến đồng bộ, bảng đích, lịch batch, lưu lịch sử. |
| API gateway, service contract, webhook | Payload và nơi nhận trong/từ bên ngoài. |
| Log/APM/tracing configuration | Request/response body capture, attributes, mức retention. |
| Job xuất báo cáo, BI, tính năng tải file | CSV/Parquet, email đính kèm, khu vực file xuất. |
| Dev/test pipeline và quy trình hỗ trợ | Snapshot dùng để tái hiện lỗi, mẫu dữ liệu thật, máy cá nhân. |
| Hợp đồng và kiểm kê nhà cung cấp | Dữ liệu chuyển cho processor, mục đích và nghĩa vụ xử lý. |

**Tự động phát hiện không thay thế xác nhận của chủ sở hữu.** Công cụ có thể nhìn thấy bảng hoặc đường truyền nhưng không biết đầy đủ mục đích nghiệp vụ, thời điểm hết nhu cầu hay bản export thủ công ngoài hệ thống.

### Bước 3: Xác minh bản sao chứa gì

Phân biệt ba câu hỏi: nơi nhận **có thể** nhận trường gì theo schema, **thực tế** có nhận trong các tình huống hiện tại không, và **đang lưu** bao lâu. Có thể cần xem cấu hình masking, projection, serializer, event sample đã loại thông tin nhạy cảm và chính sách retention.

Khi kiểm kê, không nên sao chép dữ liệu thật sang một file tài liệu mới chỉ để chứng minh rằng nó tồn tại. Ghi **metadata và tên trường**, số lượng ước tính, mã đối tượng/mã tài sản và bằng chứng cấu hình. Nếu phải lấy mẫu nội dung, áp dụng quyền truy cập và hạn chế dữ liệu phù hợp.

### Bước 4: Ghi người sở hữu và vòng đời

Phân công **data owner** phụ trách lý do sử dụng, thời hạn và bên nhận; **technical owner** phụ trách vị trí, triển khai, kiểm soát và xóa. Nếu là bên thứ ba, xác định người chịu trách nhiệm liên hệ và cách xác nhận việc xóa/hết hạn.

### Bước 5: Đối soát và tạo công việc xử lý

So sánh sơ đồ kiến trúc, dòng dữ liệu runtime và copy register. Nếu thấy bản sao không có mục đích, chứa nhiều trường hơn cần thiết hoặc thiếu retention, tạo nhiệm vụ loại bỏ, thu hẹp schema, đặt TTL hay kiểm soát truy cập; đồng thời ghi cách xác nhận sau thay đổi.

## 6. Ví dụ đầy đủ: kiểm kê dữ liệu giao hàng

**Bối cảnh giả định:** cửa hàng trực tuyến lưu đơn hàng để xử lý thanh toán/giao hàng. Dữ liệu nguồn có `order_id`, `customer_id`, `recipient_name`, `delivery_address`, `recipient_phone`, `items`, `order_status`, `created_at`. Một số trường chỉ cần cho khâu giao hàng; báo cáo tổng hợp không cần bản gốc của chúng.

Bảng copy register rút gọn:

| Copy ID | Nguồn → Đích | Dữ liệu hiện có/cần thiết | Mục đích | Điều chỉnh |
| --- | --- | --- | --- | --- |
| `orders_primary` | Đơn hàng → DB nguồn | Trường phục vụ đặt/giao và nghĩa vụ liên quan | Giao dịch chính | Phân loại, kiểm soát quyền, retention theo loại trường/mục đích. |
| `orders_read_replica` | DB nguồn → DB replica | Bản sao bảng theo cấu hình replication | Tăng khả năng đọc | Quyền, vùng, bảo vệ và luồng xóa phải theo nguồn. |
| `shipment_payload` | Đơn hàng → Hãng vận chuyển | Mã vận đơn, địa chỉ và liên hệ thực sự cần | Giao hàng | Dùng DTO chỉ chứa trường cần; xác định hạn lưu phía đối tác. |
| `order_event` | Order service → Broker | Chỉ `order_id`, `order_status`, thời điểm nếu cần | Đồng bộ trạng thái | Không đưa toàn bộ `recipient_phone`/`delivery_address` vào mọi event. |
| `order_metrics` | Order events → Warehouse | Ngày, khu vực, số đơn | Báo cáo số lượng | Tổng hợp và giới hạn khả năng truy vết từng người. |
| `api_logs` | Gateway/backend → Log store | Mã yêu cầu, thời gian, mã lỗi | Chẩn đoán | Không ghi request body, token hoặc địa chỉ đầy đủ. |
| `orders_backup` | DB → Kho backup | Snapshot theo chính sách | Phục hồi | Hạn giữ, quyền restore, xử lý dữ liệu đã xóa sau restore. |
| `test_orders` | Dataset sinh tổng hợp → Test DB | Đơn giả, địa chỉ giả | Kiểm thử | Không sao chép production theo mặc định. |

Ví dụ một entry trong copy register, dùng để **mô tả metadata** chứ không phải tệp cấu hình triển khai:

```yaml
copy_id: shipment_payload
source_asset: orders_primary
destination: shipping_provider_api
copy_type: third_party_payload
trigger: "Khi đơn được xác nhận để giao"
purpose: "Tạo vận đơn và giao đến người nhận"
classification: "personal" # Thay bằng nhãn đúng chính sách tổ chức
fields:
  - shipment_ref
  - recipient_name
  - delivery_address
  - recipient_phone # Chỉ khi phương thức giao thực sự cần
transformation: "Projection theo hợp đồng dịch vụ giao hàng"
business_owner: "fulfillment-team"
technical_owner: "shipping-integration-team"
retention_rule: "Theo nhu cầu giao hàng, xử lý liên quan và nghĩa vụ áp dụng"
deletion_rule: "Quy trình xử lý dữ liệu ở bên nhận theo thỏa thuận"
review_trigger: "Thay đổi đối tác, trường dữ liệu hoặc mục đích"
```

**Vì sao `copy_id` hữu ích?** Khi đổi cách xuất dữ liệu giao hàng, nhóm có thể truy ra tất cả phần kiểm soát gắn với copy đó: quyền API, trường dữ liệu, hợp đồng, chính sách xóa và log truyền nhận.

**Điểm quan trọng:** không tự điền một retention cố định theo số ngày từ bài học này. Thời hạn phải được xác định từ nhu cầu vận hành, quy định liên quan và chính sách tổ chức. Nếu có mục đích giữ khác nhau, tách các tập/luồng dữ liệu để quản lý được sự khác biệt.

## 7. Classification đi theo bản sao như thế nào?

Nhãn phân loại giúp trả lời: **bản sao này cần bảo vệ ở mức nào?** Không thể giả định bản sao “bớt nhạy cảm” chỉ vì chuyển môi trường hoặc đổi định dạng.

Một số quy tắc thiết kế thường hữu ích:

- Nếu bản sao **giữ nguyên dữ liệu nguồn**, áp dụng ít nhất các kiểm soát phù hợp với độ nhạy cảm của dữ liệu được sao chép. Nhãn cụ thể phải theo chính sách được duyệt.
- Nếu bản sao **chỉ lấy vài trường**, đánh giá lại nội dung và khả năng kết hợp với dữ liệu khác ở đích. Cắt cột nhạy cảm có thể làm giảm phạm vi kiểm soát, nhưng không tự loại bỏ mọi rủi ro.
- Nếu bản sao **được masking**, xác định masking xảy ra **trước khi ghi bản sao** hay chỉ trên giao diện hiển thị; nếu bản gốc vẫn nằm ở đích, cần kiểm soát nó.
- Nếu bản sao **được pseudonymize/tokenize**, kiểm tra khả năng liên kết ngược, bảng ánh xạ/token vault và quyền truy cập; đây thường vẫn là dữ liệu phải bảo vệ.
- Nếu bản sao **là thống kê tổng hợp**, xem xét nhóm nhỏ, khóa kết hợp và rủi ro tái nhận diện; không gắn nhãn “anonymous” khi chưa đánh giá.
- Nếu bản sao **chứa nhiều nguồn** (join/enrichment), mức nhạy cảm có thể **tăng** do khả năng suy luận mới, ngay cả khi từng nguồn riêng lẻ ít nhạy cảm.

**Phân loại bản sao và tối thiểu hóa bản sao là hai quyết định khác nhau:** một bản sao có thể được mã hóa tốt nhưng vẫn không có lý do tồn tại. Khi đó giải pháp ưu tiên có thể là **không tạo** hoặc **xóa** bản sao, thay vì chỉ tăng mã hóa và quyền truy cập.

## 8. Data minimization khi quyết định có tạo copy hay không

Một bộ câu hỏi quyết định trước khi tạo bản sao:

```mermaid
flowchart TD
    A["Đề xuất tạo bản sao"] --> B{"Có mục đích và chủ sở hữu rõ ràng?"}
    B -- "Không" --> X["Không tạo; làm rõ nhu cầu"]
    B -- "Có" --> C{"Có thể truy cập nguồn có kiểm soát?"}
    C -- "Có" --> D["Cân nhắc view/API/tham chiếu thay copy"]
    C -- "Không hoặc không đáp ứng yêu cầu" --> E["Xác định tập trường nhỏ nhất"]
    D --> F{"Vẫn cần bản sao để đạt mục tiêu?"}
    F -- "Không" --> X
    F -- "Có" --> E
    E --> G["Chọn projection / tổng hợp / dữ liệu giả"]
    G --> H["Ghi classification, quyền và retention"]
    H --> I["Thiết kế đồng bộ và xóa/khôi phục"]
    I --> J["Đăng ký copy vào inventory"]
```

Các mẫu thiết kế thường dùng:

| Nhu cầu | Phương án ít dữ liệu hơn | Đánh đổi cần đánh giá |
| --- | --- | --- |
| Bên nhận chỉ cần trạng thái đơn | Event có `order_id` + `status`; tra cứu qua API nếu cần. | Có thể tăng số lần gọi API và độ phụ thuộc vào nguồn. |
| Báo cáo đơn theo vùng/ngày | Tổng hợp tại nguồn hoặc pipeline trước khi lưu warehouse. | Không còn phân tích từng đơn trong dataset báo cáo nếu không thiết kế riêng. |
| Tăng tốc đọc | Cache trường thực sự dùng, TTL ngắn và invalidation rõ ràng. | Độ trễ cache miss và chi phí đồng bộ. |
| Phục hồi sự cố | Backup đủ dữ liệu cần khôi phục, bảo vệ và vòng đời xác định. | Không cắt bừa dữ liệu làm mất khả năng phục hồi hợp lệ. |
| Kiểm thử | Dữ liệu tổng hợp/sinh giả có các trường hợp biên. | Cần công sức tạo fixture sát nghiệp vụ. |
| Chia sẻ với đối tác | DTO hoặc export chỉ chứa trường đối tác cần xử lý. | Thay đổi hợp đồng tích hợp và kiểm thử tương thích. |

Không phải lúc nào “không có bản sao” cũng tốt nhất: read replica, backup và cache có thể cần để đáp ứng tính sẵn sàng, độ trễ, RTO/RPO hoặc phục hồi. Tối thiểu hóa yêu cầu **chứng minh mục đích, giới hạn dữ liệu sao chép và kiểm soát vòng đời**, đồng thời giữ được yêu cầu hệ thống.

## 9. Cơ chế kiểm soát bản sao theo từng môi trường

### 9.1. Production database và read replica

Replica thường đồng bộ thay đổi từ nguồn, bao gồm nhiều thao tác xóa, nhưng hành vi phụ thuộc cơ chế replication, độ trễ và tình trạng lỗi. Cần xác nhận:

- Bảng/cột nào được replicate? Có replication sang vùng/môi trường khác?
- Replica phục vụ ai? Có mở đường đọc rộng hơn cơ sở dữ liệu nguồn?
- Khi nguồn được sửa/xóa, có cơ chế phát hiện replication lag hoặc xung đột?
- Snapshot/backup của replica có chính sách giữ riêng không?

Có thể giảm phạm vi replication bằng projection hoặc bảng dữ liệu riêng theo use case nếu kiến trúc hỗ trợ, nhưng cần cân nhắc tính nhất quán và khả năng khôi phục.

### 9.2. Cache, search index và dữ liệu dẫn xuất

Một tài khoản đã được ẩn thông tin cá nhân ở UI nhưng giá trị đầy đủ còn trong cache hoặc index tìm kiếm vẫn là bản sao cần quản lý. Cần ghi TTL, cách invalidate, trạng thái khi đồng bộ lỗi và cơ chế cập nhật khi bản gốc thay đổi.

Với cache, **TTL không thay thế sự kiện xóa chủ động** nếu yêu cầu xóa phải được thực thi sớm hơn. Với search index, cần biết pipeline indexing nào có thể ghi lại dữ liệu đã xóa khi reindex từ snapshot cũ.

### 9.3. Log, trace và message broker

Hệ thống có thể nhân bản dữ liệu ở các luồng quan sát mặc dù nghiệp vụ không tạo bảng mới. Ví dụ ghi `POST /orders` nguyên body vào log khiến mọi trường của request tồn tại ở một nơi có retention và quyền khác.

Thực hành:

- Không ghi password, token, khóa, dữ liệu xác thực hoặc toàn bộ payload theo mặc định.
- Dùng log cấu trúc có `request_id`, mã lỗi, thời điểm và độ trễ theo nhu cầu vận hành.
- Tránh phát nguyên entity vào queue; dùng event contract riêng theo consumer.
- Kiểm kê cả **DLQ**, công cụ replay và kho archive sự kiện; các nơi này có thể có retention dài hơn luồng chính.
- Khi event chứa định danh cá nhân, cần thiết kế cách xử lý xóa/ẩn danh và giới hạn thời gian event còn truy cập được.

### 9.4. Backup, snapshot và phục hồi

Backup là bản sao cần thiết cho phục hồi nhưng thường có đặc điểm **bất biến trong thời gian lưu** hoặc không hỗ trợ xóa từng dòng ngay lập tức. Bản thiết kế phải có:

1. Chính sách tạo và luân chuyển backup, phạm vi hệ thống/dữ liệu được sao chép.
2. Phân loại, mã hóa, quyền truy cập, khu vực lưu trữ và giám sát truy cập bản sao.
3. Thời hạn giữ được duyệt; xử lý ngoại lệ có căn cứ khi cần giữ lâu hơn.
4. Quy trình khôi phục có kiểm soát, bảo đảm dữ liệu đã được sửa/xóa sau thời điểm backup được **áp dụng lại hoặc xử lý phù hợp** trước khi hệ thống trở lại hoạt động.
5. Cách xác minh backup hết hạn không còn tồn tại tại các nơi không được quản lý.

Một bản ghi được xóa ở DB chính **không tự biến mất khỏi snapshot lịch sử**. Cần ghi nhận khác biệt giữa xóa khỏi hệ thống hoạt động và hết hạn trong bản sao lưu, cũng như thông báo/kiểm soát tương ứng theo chính sách áp dụng.

### 9.5. Dev, staging, test và máy cá nhân

**Không lấy bản sao đầy đủ của production làm mặc định cho môi trường test.** Ưu tiên dữ liệu giả có tính đại diện, giữ các ràng buộc tham chiếu cần thiết và thử trường hợp biên. Khi thật sự cần mẫu dữ liệu thực theo quy trình được duyệt:

- Giảm số bản ghi và trường lấy ra; xác định lý do cần từng nhóm trường.
- Mask/tokenize trước khi đưa sang môi trường có mức bảo vệ khác; đánh giá nguy cơ tái nhận diện.
- Hạn chế người truy cập, vị trí lưu, thời hạn sống và quyền export.
- Có cơ chế xóa mẫu khi thử nghiệm kết thúc.
- Ghi đúng copy ID và nguồn gốc trong inventory để có thể truy ngược.

Không băm email/điện thoại bằng hàm băm đơn giản rồi khẳng định dữ liệu đã ẩn danh: giá trị đầu vào có thể dễ bị đoán và đối chiếu. Tập dữ liệu đã mask một phần vẫn có thể giữ khả năng nhận diện qua tổ hợp thuộc tính.

### 9.6. Bên thứ ba, báo cáo và file export

Với đối tác, cần ghi loại dữ liệu chuyển đi, nơi nhận, mục đích, người liên hệ, trách nhiệm xử lý và cách kết thúc chia sẻ. API đối tác có thể **chấp nhận** nhiều trường hơn, nhưng dịch vụ của ta chỉ nên gửi trường thực sự cần.

Với export, kiểm kê cả file phát sinh tạm, nơi tải xuống, thư mục chia sẻ, email đính kèm và kho BI. Những nơi này có thể nằm ngoài cơ chế xóa tự động của nguồn; thiết kế nên giới hạn cột, quyền tải, thời hạn đường dẫn và cơ chế thu hồi/xóa khi phù hợp.

## 10. Truy vết thay đổi và xóa xuyên các bản sao

Sự kiện sửa hoặc xóa dữ liệu nguồn cần được xem là **sự kiện quản lý vòng đời**, không chỉ là một câu lệnh ở bảng chính.

Một luồng khái niệm:

```mermaid
sequenceDiagram
    participant User as Người yêu cầu
    participant Core as Dịch vụ nguồn
    participant Reg as Copy register
    participant Active as Cache/Index/Warehouse
    participant Vendor as Đối tác
    participant Backup as Backup/Restore
    User->>Core: Yêu cầu sửa/xóa được xác minh
    Core->>Core: Xác định dữ liệu, căn cứ và ngoại lệ
    Core->>Reg: Tra lineage và các nơi nhận
    Core->>Active: Phát thay đổi/xóa và theo dõi kết quả
    Core->>Vendor: Thực hiện yêu cầu theo cơ chế đã thỏa thuận
    Core->>Backup: Ghi trạng thái cần xử lý khi restore/đến hạn
    Active-->>Core: Kết quả xử lý hoặc lỗi
    Vendor-->>Core: Kết quả/biên nhận khi có
    Core->>Core: Xác minh và lưu bằng chứng tối thiểu
```

Đây là sơ đồ logic; không mặc nhiên mọi hệ thống có API xóa tức thì. Với dữ liệu phải giữ vì nghĩa vụ hợp lệ hoặc một yêu cầu giữ có căn cứ, chính sách cần nêu rõ phần giữ lại, hạn chế mục đích sử dụng, thời hạn và người phê duyệt.

### Những lỗi dễ làm xóa thiếu hoặc dữ liệu tái xuất hiện

| Vấn đề | Biểu hiện | Biện pháp thiết kế |
| --- | --- | --- |
| Không biết bản sao | Xóa ở nguồn nhưng CSV/warehouse vẫn còn. | Copy register, lineage, đối soát định kỳ và owner. |
| Đồng bộ bất đồng bộ bị lỗi | Event xóa chưa đến consumer. | Retry, DLQ, theo dõi độ trễ và cơ chế reconcile. |
| Cache/index không cập nhật | API trả lại bản ghi cũ. | Invalidation, TTL, version và kiểm tra nhất quán. |
| Replay thông điệp cũ | Consumer tạo lại bản ghi vừa xóa. | Kiểm tra phiên bản, tombstone/state, idempotency và chính sách replay. |
| Restore từ backup cũ | Dữ liệu đã xóa xuất hiện lại. | Reapply các thay đổi sau snapshot trước khi phục vụ dữ liệu. |
| Đối tác có bản sao riêng | Không biết việc xóa bên nhận đã hoàn thành chưa. | Theo dõi thỏa thuận, đầu mối và bằng chứng xử lý. |
| File do người dùng tải xuống | Không thể tự xóa mọi bản xuất ngoài phạm vi kiểm soát. | Giới hạn quyền xuất, dữ liệu trong file, hướng dẫn vòng đời và ghi nhận phạm vi thực tế. |

Không nên hứa “xóa ở mọi nơi ngay lập tức” nếu hệ thống còn backup bất biến, hệ thống đối tác hoặc đồng bộ bất đồng bộ. Thay vào đó, mô tả **khả năng, thời hạn và giới hạn thực tế** của từng loại copy.

## 11. Ví dụ kỹ thuật: giảm dữ liệu sao chép bằng projection

Giả sử dịch vụ đồng bộ trạng thái đơn chỉ cần mã và trạng thái, không cần trường địa chỉ hoặc số điện thoại. Một query tạo tập dữ liệu để đồng bộ nên chỉ chọn trường cần:

```sql
-- Minh họa: chỉ lấy trường đủ cho bài toán đồng bộ trạng thái.
SELECT
    order_id,
    order_status,
    updated_at
FROM orders
WHERE updated_at >= :sync_from;
```

Điều này giúp giới hạn **kết quả truy vấn và payload**; không tự làm giảm dữ liệu đang lưu trong bảng gốc. Đồng thời cần xử lý pagination, bản ghi bị xóa, cập nhật có cùng timestamp và tính nhất quán theo thiết kế đồng bộ thực tế. Với yêu cầu bảo đảm không bỏ sót, có thể cần cursor có thứ tự ổn định hoặc cơ chế CDC phù hợp, thay vì phụ thuộc duy nhất vào `updated_at`.

Sự kiện trạng thái tối thiểu:

```json
{
  "event_type": "order_status_changed",
  "event_id": "evt_86a1",
  "order_id": "ord_124",
  "new_status": "SHIPPED",
  "occurred_at": "2026-11-30T06:00:00Z"
}
```

`order_id` là định danh có thể liên kết với hồ sơ tại nguồn; vì vậy vẫn phải kiểm soát quyền và retention theo mục đích. Nếu consumer cần thông tin chi tiết khác, ưu tiên API có kiểm soát để lấy đúng trường khi cần hoặc một hợp đồng event riêng đã được review.

Đối với báo cáo số đơn theo khu vực và ngày, có thể tạo **bản dẫn xuất**:

```sql
-- Ví dụ báo cáo tổng hợp, không xuất danh sách khách hàng.
SELECT
    CAST(completed_at AS DATE) AS completed_date,
    delivery_region,
    COUNT(*) AS completed_count
FROM orders
WHERE order_status = 'COMPLETED'
GROUP BY CAST(completed_at AS DATE), delivery_region;
```

Tổng hợp có thể giảm khối lượng và độ chi tiết được chia sẻ; song các nhóm nhỏ hoặc phép kết hợp nhiều tập dữ liệu vẫn cần đánh giá rủi ro nhận diện. Việc thực thi retention trên dataset dẫn xuất cần chính sách riêng, không tự suy từ bảng nguồn.

## 12. Theo dõi số lượng, rủi ro và chất lượng inventory

Để copy register có giá trị vận hành, cần đo **mức bao phủ và chất lượng**, không chỉ tính số dòng:

| Chỉ số | Ý nghĩa | Cách dùng |
| --- | --- | --- |
| Tỷ lệ data asset có lineage | Bao nhiêu tập dữ liệu quan trọng biết nguồn và nơi nhận. | Tìm luồng chưa được kiểm kê. |
| Số copy không có owner/mục đích | Bản sao có khả năng tồn tại dư thừa hoặc thiếu trách nhiệm. | Ưu tiên review và quyết định giữ/bỏ. |
| Số copy chứa dữ liệu nhạy cảm | Phạm vi cần đánh giá kiểm soát. | Lập danh sách ưu tiên theo độ nhạy cảm và khả năng truy cập. |
| Tỷ lệ copy có retention/deletion rule | Mức sẵn sàng quản lý vòng đời. | Xử lý kho chưa có thời hạn hoặc cơ chế hết hạn. |
| Số copy quá hạn hoặc không còn mục đích | Dữ liệu tồn đọng. | Kiểm tra xóa, rút gọn và ngoại lệ hợp lệ. |
| Độ trễ cập nhật/xóa tại bản sao | Thời gian để thay đổi nguồn lan đến các đích. | Đặt cảnh báo và kiểm tra tính nhất quán. |
| Số luồng sao chép ngoài danh mục | Sai lệch giữa runtime/IaC và tài liệu. | Đối soát khi triển khai tích hợp mới. |
| Chi phí và dung lượng theo copy | Storage, ingest, backup, traffic và xử lý. | Chọn điểm tối thiểu hóa mang lại lợi ích rõ nhất. |

**Không so sánh một cách máy móc:** có nhiều bản sao không nhất thiết là thiết kế kém nếu chúng phục vụ tính sẵn sàng hoặc nghĩa vụ chính đáng. Copy register nên giúp giải thích **vì sao mỗi bản sao tồn tại** và liệu mục đích đó còn đúng hay không.

### Khi nào cần cập nhật lại inventory?

- Thêm trường nhạy cảm trong API, database, event hoặc log.
- Bật CDC, tạo replica, cache/index, tích hợp BI hoặc thay đổi backup policy.
- Xuất dữ liệu sang nhà cung cấp hoặc chuyển vùng lưu trữ.
- Tạo môi trường thử nghiệm mới hoặc thay đổi nguồn dữ liệu test.
- Thay đổi mục đích, retention, quyền truy cập, cơ chế masking hoặc quy trình xóa.
- Xảy ra sự cố, lỗi đồng bộ hoặc restore cho thấy tồn tại bản sao chưa được ghi nhận.

Một quy trình hữu ích là yêu cầu **data owner/technical owner cập nhật copy register trong review kiến trúc và pull request** khi phát sinh luồng tạo bản sao mới. Việc rà soát định kỳ nên kiểm tra cả bằng chứng vận hành và sự thay đổi chính sách, không chỉ xác nhận tài liệu “đã có”.

## 13. Sai lầm thường gặp

**“Inventory chỉ cần danh sách database và bucket.”** Danh sách tài nguyên chưa thể hiện trường dữ liệu, nguồn gốc, người nhận, mục đích, thời hạn và đường xóa. Cần bản đồ **nguồn → bản sao → bản dẫn xuất → nơi nhận**.

**“Replica đồng bộ với nguồn nên không cần chính sách riêng.”** Replica có thể đặt ở vùng khác, có quyền đọc rộng hơn, có độ trễ và có snapshot riêng. Những thuộc tính này phải được kiểm kê.

**“Log chỉ là dữ liệu vận hành.”** Nếu log chứa body, token, email, địa chỉ hoặc giá trị thuộc hồ sơ cá nhân, nó là một nơi lưu dữ liệu nhạy cảm cần giới hạn.

**“Đã mask thì bản sao không còn dữ liệu cá nhân.”** Nếu bên nhận còn bản gốc, mapping hoặc tổ hợp thuộc tính có thể tái nhận diện, vẫn cần đánh giá và kiểm soát.

**“Đã xóa bảng nguồn thì mọi bản sao đều sạch.”** Backup, DLQ, export, analytics, cache, search index và hệ thống đối tác có hành vi xóa riêng; cần cơ chế và bằng chứng thực thi tương ứng.

**“Tạo thêm bản sao để dễ phát triển không có tác động.”** Bản copy mới có thể mở rộng quyền truy cập, làm tăng khả năng lộ lọt và thêm việc quản trị retention, đồng bộ, khôi phục. Luôn kiểm tra có cách truy cập nguồn hoặc tạo dữ liệu giả/tổng hợp thay thế hay không.

## 14. Bài tập thực hành: tìm bản sao bị bỏ quên

**Tình huống:** ứng dụng lưu `customer_id`, `full_name`, `email`, `shipping_address` và `order_status` trong bảng đơn hàng production. Hệ thống có read replica, backup hằng ngày, cache thông tin đơn hàng, event `order_created` chứa toàn bộ row, log request body, warehouse dùng bản sao toàn bộ đơn và một môi trường staging sao chép database production mỗi tháng.

**Yêu cầu:**

1. Liệt kê tối thiểu bảy vị trí/tập dữ liệu cần đưa vào copy register và nguồn của chúng.
2. Chỉ ra bản sao nào thực sự cần toàn bộ thông tin liên hệ để hoàn thành mục đích; bản sao nào có thể giảm trường hoặc dùng dữ liệu giả.
3. Thiết kế hai entry inventory cho `order_created` và staging, gồm owner, nguồn, nơi nhận, mục đích, nhãn, retention và đường xóa.
4. Mô tả các bước xử lý khi người dùng có yêu cầu xóa hợp lệ và khi restore backup cũ.
5. Đề xuất hai phép kiểm tra kỹ thuật và hai chỉ số theo dõi sau cải tiến.

**Gợi ý lời giải:**

- Các nơi cần kiểm kê gồm: primary DB, read replica, backup, cache, event/broker, log store, warehouse và staging; ngoài ra kiểm tra DLQ, snapshot và export thực tế nếu có.
- `order_created` không nên mặc nhiên chứa tên, email, địa chỉ nếu consumer chỉ cần mã và trạng thái. Warehouse báo cáo số đơn có thể dùng tổng hợp. Staging dùng dữ liệu giả. Log vận hành nên tránh request body. Địa chỉ và liên hệ chỉ nên xuất sang tác vụ giao hàng thật sự cần.
- Entry `order_created`: nguồn order service; đích broker/consumer; mục đích đồng bộ trạng thái; dữ liệu `order_id`, `order_status`, thời điểm nếu cần; phân loại phù hợp vì mã đơn có thể liên kết đến cá nhân; retention theo chính sách queue; xóa/ẩn danh và replay theo hợp đồng.
- Entry staging: nguồn synthetic generator; đích staging database; mục đích test; dữ liệu giả; owner nhóm QA/DevOps; TTL và xóa sau kỳ test; không dùng bản production như mặc định.
- Khi có yêu cầu xóa hợp lệ, xác minh phạm vi, nghĩa vụ giữ, xử lý tại nguồn rồi theo lineage cập nhật/xóa cache, index, analytics, consumer, đối tác; kiểm soát dữ liệu trong backup theo chính sách và reapply trạng thái xóa sau restore.
- Kiểm tra: test contract event ngăn truyền trường không cần; kiểm tra log không chứa request body/secret. Chỉ số: tỷ lệ copy có owner + retention và số bản sao không có mục đích được phát hiện trong kỳ.

**Tự đánh giá:** Bài làm đạt khi không bỏ qua bản sao tạm, bên thứ ba, bản dẫn xuất hoặc môi trường thử nghiệm; giải thích được **lý do tồn tại và cách kết thúc** của từng bản sao; tránh khẳng định mọi dữ liệu được xóa ngay lập tức trong mọi hình thức backup.

Data copy là phần trọng tâm của data inventory vì **một dữ liệu có thể tồn tại ở nhiều nơi với mục đích, quyền và vòng đời khác nhau**. Kiểm kê tốt phải cho thấy chính xác dữ liệu được nhân bản ra sao, loại dữ liệu nào đang hiện diện, ai chịu trách nhiệm và bản sao được kiểm soát đến khi nào. Từ đó, nhóm phát triển mới có thể tối thiểu hóa và bảo vệ dữ liệu xuyên suốt hệ thống, thay vì chỉ bảo vệ bảng nguồn.


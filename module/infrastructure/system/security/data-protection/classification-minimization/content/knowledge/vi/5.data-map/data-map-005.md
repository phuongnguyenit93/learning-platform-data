# Điểm lưu trữ

## 1. Mục tiêu của bản đồ điểm lưu trữ

Một hệ thống có thể chỉ khai báo một cơ sở dữ liệu chính nhưng lại giữ cùng thông tin ở nhiều nơi: cache, file export, log ứng dụng, hàng đợi lỗi, kho phân tích, bản sao phục hồi và môi trường kiểm thử. Nếu chỉ bảo vệ cơ sở dữ liệu chính, dữ liệu nhạy cảm vẫn có thể bị lộ qua các bản sao hoặc điểm lưu không được kiểm kê.

**Điểm lưu trữ (storage location/storage point)** trong **data map** là một vị trí logic hoặc vật lý mà dữ liệu **được ghi và có thể còn tồn tại trong một khoảng thời gian**, kèm thông tin về hệ thống quản lý, quyền truy cập, bản sao, mục đích và quy tắc vòng đời. Một điểm có thể là bảng trong database, bucket object storage, topic có lưu message, chỉ mục tìm kiếm, thư mục tạm, log tập trung, thiết bị người dùng hay kho dữ liệu của đối tác.

Đây là bài **“Điểm lưu trữ”** thuộc chương **Data map** của module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**. Mục tiêu của module là xây dựng chính sách phân loại và tối thiểu hóa dữ liệu từ kiểm kê, gắn nhãn nhạy cảm, xác định mục đích và phạm vi chia sẻ, đến masking, giới hạn thu thập, retention, xóa và bảo vệ log, bản sao, dữ liệu kiểm thử trong toàn bộ vòng đời. Bản đồ điểm lưu trữ là công cụ thực thi các quyết định đó trên các hệ thống thật.

Sau khi học, bạn có thể:

1. Phân biệt **tài sản dữ liệu**, **điểm lưu trữ**, **luồng truyền**, **bản sao** và **nguồn dữ liệu chuẩn (system of record)**.
2. Nhận diện các điểm lưu ít được chú ý ngoài database, bao gồm log, queue, cache, backup, kho BI và thiết bị đầu cuối.
3. Ghi metadata cần thiết để tìm nơi chứa một loại dữ liệu nhạy cảm, xác định người chịu trách nhiệm và kiểm tra mục đích sử dụng.
4. Vẽ sơ đồ data map thể hiện nguồn, điểm nhận, bản sao và nhánh lưu trữ có thời hạn.
5. Liên kết mỗi điểm với nhãn phân loại, quyền truy cập, phạm vi chia sẻ, retention và quy trình xóa hoặc khử nhận dạng.
6. Đối chiếu bản đồ với cấu hình, tài nguyên và hoạt động thực tế để tìm **điểm lưu chưa được quản lý**.

## 2. Xác định đúng đối tượng cần lập bản đồ

Các thuật ngữ có liên quan nhưng không đồng nghĩa:

| Khái niệm | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Tài sản dữ liệu (data asset)** | Dữ liệu có giá trị/ngữ nghĩa nghiệp vụ nào? | Thông tin liên hệ người nhận, lịch sử đơn hàng |
| **Nguồn dữ liệu chuẩn (system of record)** | Nơi nào được phép tạo và cập nhật giá trị có thẩm quyền? | Order Service quản lý địa chỉ giao của đơn |
| **Điểm lưu trữ** | Dữ liệu thực sự còn nằm tại đâu? | Bảng orders, Redis cache, log store, object bucket |
| **Luồng dữ liệu** | Dữ liệu di chuyển từ đâu đến đâu, vì mục đích gì? | API giao nhận gửi địa chỉ tới đối tác vận chuyển |
| **Bản sao (replica/copy)** | Có phiên bản dữ liệu nào khác nguồn chuẩn? | Read replica, CDC sink, CSV, backup, staging snapshot |
| **Bên nhận dữ liệu** | Ai hoặc hệ thống nào được tiếp cận dữ liệu? | Dịch vụ, nhóm nghiệp vụ, SaaS, nhà cung cấp |

**Điểm lưu trữ không nhất thiết là thiết bị đĩa vật lý.** Với cloud database, có thể bắt đầu bằng instance, schema hoặc bảng để mô tả nghĩa vụ quản lý; khi đánh giá rủi ro cần đi sâu hơn tới replica, snapshot, vùng địa lý hoặc tài nguyên có chính sách quyền riêng biệt. Chọn độ hạt theo câu hỏi cần trả lời, nhưng **mọi bản sao có chính sách truy cập, lưu giữ hoặc người quản lý khác nhau cần được nhận diện**.

### 2.1. Điểm truyền qua có phải là điểm lưu không?

Một API gateway có thể chỉ chuyển tiếp request, nhưng cũng có thể ghi access log, cache response hoặc lưu bản ghi phục vụ xử lý lỗi. Vì vậy:

- **Luồng truyền thuần túy** được biểu diễn bằng cạnh/mũi tên trong data map.
- **Nơi lưu tạm trong bộ nhớ, queue, buffer, cache hoặc log** cần được ghi nhận khi dữ liệu có thể tồn tại đủ để ảnh hưởng bảo mật, quyền riêng tư hoặc việc xóa.
- **Phần mềm quan sát, proxy và agent** là điểm cần kiểm tra xem có tạo lưu trữ hay không; không mặc nhiên coi chúng không giữ dữ liệu.
- **Dữ liệu trên thiết bị người dùng** như browser storage, offline cache, file tải về và dữ liệu đồng bộ máy tính cần được đánh giá theo phạm vi ứng dụng và khả năng kiểm soát thực tế.

Không cần lập một mục inventory riêng cho từng byte trong RAM, nhưng phải nhận diện những **vùng lưu tạm hoặc bền vững có thể tạo phơi lộ hoặc giữ dữ liệu sau khi tác vụ kết thúc**.

## 3. Những nhóm điểm lưu trữ cần nhận diện

| Nhóm | Những nơi thường gặp | Câu hỏi trọng tâm |
| --- | --- | --- |
| **Database giao dịch** | Bảng, collection, materialized view, read replica | Trường nào nhạy cảm? Có replica hoặc lịch sử thay đổi không? |
| **Kho đối tượng/tệp** | Object bucket, blob, NAS, file server | Ai có quyền tải? Có file CSV, ảnh, tài liệu, bản xuất không? |
| **Cache** | Redis, cache của ứng dụng, CDN cache | Payload có dữ liệu cá nhân không? TTL và cơ chế vô hiệu hóa là gì? |
| **Queue, stream và dead-letter** | Message broker, event stream, DLQ | Payload có trường nhạy cảm? Message lưu bao lâu? Có retry làm tăng bản sao? |
| **Log, trace, monitoring** | Log ứng dụng, reverse proxy, APM, error tracking | Có ghi request/response, token, cookie, thông tin liên hệ hoặc stack trace chứa dữ liệu gốc không? |
| **Tìm kiếm và chỉ mục** | Search index, full-text index, vector index | Có sao chép toàn văn tài liệu, metadata nhạy cảm hoặc embedding liên quan cá nhân không? |
| **Kho phân tích/BI** | Data lake, warehouse, bảng ETL, extract dashboard | Có giữ bản ghi chi tiết không cần thiết? Có thể suy ra cá nhân từ dữ liệu tổng hợp không? |
| **Backup và phục hồi** | Snapshot, full/differential backup, archive, DR replica | Có bao nhiêu bản, ở đâu, ai có quyền khôi phục và hết hạn khi nào? |
| **Môi trường phát triển/test** | Staging DB, snapshot production, fixture, file kết quả test | Có dùng dữ liệu thật hoặc secret production không? |
| **Điểm cuối người dùng** | Local file, browser storage, mobile offline DB, tải xuống CSV | Dữ liệu có lưu ngoài server? Ai quản lý thiết bị và khi nào được dọn? |
| **Tích hợp và đối tác** | SaaS CRM, payment/shipping provider, SFTP đối tác | Bên nhận lưu trường nào, ở đâu, trong bao lâu và có quyền chia sẻ tiếp không? |
| **Lưu trữ tạm** | Temporary directory, batch output, file upload chưa xử lý | Có lịch dọn khi thành công, lỗi, timeout hoặc hủy tác vụ? |
| **Bí mật và cấu hình** | Secret manager, vault, cấu hình chứa khóa, CI artifact | Credential có bị sao chép vào config, log, artifact hoặc máy cá nhân không? |

Danh sách này là **phương pháp phát hiện**, không phải yêu cầu rằng mọi tổ chức đều dùng tất cả loại lưu trữ. Mục tiêu là xác định các điểm **thực sự tồn tại** trong hệ thống đang quản lý.

### 3.1. Bản sao ẩn trong cùng một dịch vụ

Một dịch vụ có thể sinh ra nhiều điểm lưu dù người thiết kế chỉ thấy một bảng:

- Database có **write-ahead log, change data capture, read replica và snapshot**.
- Công cụ BI có **extract cục bộ, lịch sử truy vấn, tập kết quả lưu và file tải xuống**.
- Hàng đợi lỗi **dead-letter** có thể giữ payload lâu hơn hàng đợi chính.
- Hệ thống log có **buffer, index, archive và hệ thống chuyển tiếp**.
- Pipeline tạo **file trung gian**, partition mới, bảng staging và dữ liệu đã xử lý.

Không phải mọi bản sao kỹ thuật đều cần một chủ sở hữu nghiệp vụ riêng; tuy nhiên phải thể hiện đủ để áp dụng quyền, chính sách giữ và quy trình xóa hoặc phục hồi. Không ghi cả cụm “đã mã hóa” để thay thế cho câu trả lời “dữ liệu đang tồn tại ở đâu?”.

## 4. Vẽ data map lấy điểm lưu trữ làm trung tâm

Hãy bắt đầu từ một tài sản dữ liệu **có nhãn nhạy cảm**, rồi lần theo nơi nó được ghi, đọc, gửi, sao chép, biến đổi và xóa.

~~~mermaid
flowchart TD
    A[Khách đặt hàng] -->|Thông tin giao nhận| API[Order API]
    API --> DB[(Orders DB: bản gốc)]
    DB --> REP[(Read replica)]
    DB --> BK[(Backup có lịch hết hạn)]
    DB -->|Đơn được giao| SHIP[Delivery API]
    SHIP --> PARTNER[(Đối tác giao hàng: bản nhận)]
    DB -->|Tổng hợp có kiểm tra| DWH[(Kho BI)]
    API --> LOG[(Log sự kiện đã lọc)]
    DB --> CACHE[(Cache có TTL)]
    TEST[(Dữ liệu giả lập)] --> STAGING[(Staging)]
    DB -->|Hết mục đích và nghĩa vụ lưu giữ| ERASE[Xóa/khử nhận dạng]
~~~

Trong sơ đồ, mũi tên biểu diễn quan hệ **phát sinh hoặc truyền dữ liệu**; nút hình trụ là các điểm lưu. Cạnh **Log sự kiện đã lọc** thể hiện điều kiện thiết kế: không có payload liên hệ thô chảy vào log. Việc kiểm thử phải xác minh điều kiện này thật sự được thực thi.

Khi dựng bản đồ, phân biệt ít nhất ba lớp:

1. **Lớp nghiệp vụ:** tài sản dữ liệu là gì, mục đích nào cần nó, data owner và bên được nhận.
2. **Lớp xử lý:** dịch vụ, API, batch, workflow, ETL và các mũi tên truyền dữ liệu.
3. **Lớp lưu trữ:** nơi ghi thật, dữ liệu ở dạng nào, mức nhạy cảm, quyền, địa điểm lưu, bản sao, lịch giữ/xóa.

Không nhất thiết phải dùng một sơ đồ đồ sộ cho toàn hệ thống. Với hệ thống lớn, có thể tạo bản đồ theo **miền dữ liệu** rồi liên kết các điểm chia sẻ; mỗi điểm có một mã ổn định để truy vết sang data inventory.

### 4.1. Độ hạt phù hợp

| Bài toán | Mức mô tả phù hợp | Vì sao |
| --- | --- | --- |
| Rà soát sơ bộ toàn doanh nghiệp | Hệ thống, kho, nhà cung cấp, vùng lưu | Xác định mức bao phủ và trách nhiệm |
| Kiểm tra dữ liệu cá nhân trong một ứng dụng | Bảng/collection, trường, API và bản sao | Biết trường nào đi tới đâu |
| Khắc phục log lộ token | Dịch vụ, loại log, luồng thu thập, index và archive | Có thể loại bỏ/thu hồi token và xử lý bản ghi cũ |
| Thực hiện yêu cầu xóa | Mã định danh, bảng, cache, chỉ mục, bản sao, bên nhận và lịch backup | Không bỏ sót nơi còn tồn tại dữ liệu |
| Đánh giá lưu trữ tại nước ngoài | Region, tài nguyên, replica, SaaS và luồng quốc tế | Xác định vị trí xử lý thực tế để đánh giá nghĩa vụ áp dụng |

Không nên hạ thấp phạm vi rà soát bằng cách vẽ một node “Cloud” rồi coi đó là tất cả nơi lưu. Ngược lại, không cần liệt kê từng ổ đĩa vật lý của nhà cung cấp nếu chính sách tổ chức dựa vào tài nguyên được quản trị và vùng lưu.

## 5. Metadata tối thiểu cho mỗi điểm

Bản ghi điểm lưu nên cho phép trả lời ngay: **ai chịu trách nhiệm, dữ liệu gì, vì sao nằm ở đó, ai đọc được và khi nào có thể xóa?**

| Nhóm | Thuộc tính nên ghi | Ý nghĩa |
| --- | --- | --- |
| **Định danh** | storage_id, loại điểm, tài sản dữ liệu liên quan | Liên kết điểm với tài sản và các bản sao |
| **Hệ thống** | tên dịch vụ, môi trường, công nghệ, tài nguyên cụ thể | Tìm nơi thực thi thay đổi |
| **Vị trí** | vùng triển khai, vị trí logic, nhà cung cấp, phạm vi pháp lý nếu cần | Xác định ranh giới hạ tầng và bên vận hành |
| **Trách nhiệm** | data owner, data steward, technical owner/custodian | Biết ai phê duyệt và ai thực thi |
| **Nội dung** | loại bản ghi, trường nhạy cảm, nguồn, cách biến đổi | Xác định dữ liệu gốc hay dữ liệu dẫn xuất |
| **Phân loại** | nhãn, căn cứ, thời điểm rà soát | Ánh xạ sang yêu cầu bảo vệ tương ứng |
| **Mục đích** | purpose, phạm vi xử lý, bên nhận | Kiểm tra dữ liệu có cần ở đây không |
| **Quyền và bảo vệ** | vai trò, quyền export, masking, mã hóa, quản lý khóa, audit | Đánh giá đường tiếp cận và kiểm soát |
| **Vòng đời** | retention, TTL, trigger xóa, phương thức xóa, trạng thái backup | Lập kế hoạch hết hạn cho từng bản sao |
| **Đối chiếu** | nguồn bằng chứng, last_verified_at, vấn đề đang mở | Phân biệt bản đồ dự kiến với trạng thái thực |

Nếu một điểm lưu chứa nhiều lớp dữ liệu, nên ghi **nhiều data assets/trường** cùng nhãn tương ứng. Với dữ liệu trộn, áp dụng mức bảo vệ cao nhất cho toàn bộ bản sao nếu hệ thống chưa có khả năng cách ly theo trường hoặc đối tượng một cách đáng tin cậy.

### 5.1. Bản ghi ví dụ

Đây là **YAML minh họa** cho một điểm lưu, không phải schema bắt buộc của bất kỳ phần mềm nào:

~~~yaml
storage_id: orders.delivery-cache
kind: cache
system: order-service
environment: production
provider_or_platform: managed-redis
region: approved-region
technical_owner: order-platform-team
data_owner: order-operations
data_steward: order-domain-steward
source_storage_id: orders.primary-db
assets:
  - asset_id: order.delivery_contact
    classification: CONFIDENTIAL
    fields:
      - order_id
      - recipient_name
      - delivery_address
purpose: "Tăng tốc xử lý giao nhận của đơn đang hoạt động"
record_scope: "active_orders_only"
access:
  readers:
    - order-service
  allow_bulk_export: false
  audit_policy: "Truy cập quản trị được kiểm soát"
controls:
  encryption_in_transit: true
  encryption_at_rest: true
  masking_for_support_views: true
retention:
  cache_ttl: "Theo thời gian cần thiết cho nghiệp vụ"
  invalidate_on_order_deletion: true
  backup_policy_ref: "approved-cache-backup-policy"
deletion:
  method: "Expire keys and invalidate affected records"
  exception_process: "Theo chính sách xóa dữ liệu đã phê duyệt"
review:
  last_verified_at: "2026-11-30"
  evidence:
    - "cache-schema-review"
    - "role-access-review"
    - "ttl-configuration-review"
~~~

Giá trị như **approved-region** hoặc **approved-cache-backup-policy** chỉ là chỗ thay bằng tham chiếu đã được xác nhận trong hệ thống thực. Dòng **encryption_at_rest: true** là một **yêu cầu minh họa**, chỉ được đánh dấu là đã triển khai sau khi đối chiếu cấu hình. Các giá trị mô tả metadata, không nên chứa dữ liệu cá nhân hoặc credential thật.

### 5.2. Tránh ghi thiếu nguồn và quan hệ nhân bản

Đặt hai trường riêng:

- **source_storage_id:** điểm nguồn hoặc hệ thống cung cấp bản sao.
- **downstream_storage_ids:** các điểm được tạo hoặc nhận dữ liệu từ điểm hiện tại.

Những quan hệ này không nhất thiết tạo thành cây đơn giản: một điểm có thể nhận dữ liệu từ nhiều nguồn, một báo cáo có thể ghép thông tin từ CRM và đơn hàng, và dữ liệu có thể đi theo cả batch lẫn API. Khi có nhiều nguồn, dùng danh sách lineage có loại biến đổi hoặc liên kết riêng với từng luồng.

## 6. Ví dụ thực tế: một trường dữ liệu đi qua nhiều điểm

Xét trường **địa chỉ giao hàng** trong hệ thống bán hàng. Mục đích ban đầu là xác định nơi nhận hàng, nhưng dữ liệu có thể xuất hiện ở nhiều nơi hơn dự kiến:

| Điểm | Dữ liệu được phép giữ | Nguy cơ nếu thiết kế sai | Hướng xử lý |
| --- | --- | --- | --- |
| **Bảng đơn hàng sản xuất** | Địa chỉ cần để giao và xử lý hậu mãi hợp lệ | Truy cập quá rộng, lưu vô hạn | Phân quyền, retention theo mục đích/nghĩa vụ, xóa hoặc khử nhận dạng khi phù hợp |
| **Read replica** | Bản sao cần cho tải đọc | Replica bị bỏ quên sau khi đổi kiến trúc | Kế thừa nhãn, hạn chế quyền và ghi vào sơ đồ lưu trữ |
| **Cache đơn đang xử lý** | Trường dùng trong tác vụ hiện tại | Cache giữ quá lâu hoặc được truy cập chung | TTL, giới hạn quyền, vô hiệu hóa theo thay đổi/xóa |
| **Delivery API** | Đúng đơn được giao và trường người giao cần | API trả toàn bộ hồ sơ người mua | Projection field và record scope phía server |
| **Kho BI** | Vùng/khu vực và tổng số đơn nếu đủ cho báo cáo | Sao chép địa chỉ chi tiết để thống kê | Tổng hợp tại nguồn, kiểm tra nhóm nhỏ và tái nhận dạng |
| **Log lỗi** | Request ID, mã lỗi, loại thao tác cần chẩn đoán | Log nguyên payload địa chỉ | Chặn payload tại nguồn, lọc và kiểm thử |
| **File CSV tải xuống** | Chỉ bản ghi phục vụ tác vụ có phê duyệt | Link chia sẻ kéo dài, lưu trên máy cá nhân | Giới hạn export, lịch hết hạn, truy vết nơi tải |
| **Backup** | Bản cần khôi phục theo mục tiêu đã duyệt | Bản cũ tồn tại lâu hơn nguồn và dễ bị khai thác | Quyền khôi phục, bảo vệ tương đương và thời hạn hết hạn |
| **Staging/test** | Dữ liệu giả lập kiểm thử giao nhận | Snapshot production lộ ở môi trường ít kiểm soát | Ưu tiên synthetic data, xác minh không có bản thật |
| **Đối tác giao hàng** | Trường của đơn được giao trong phạm vi hợp đồng | Lưu, dùng lại hoặc chia sẻ tiếp ngoài mục đích | Quản lý người nhận, phạm vi, thời hạn và quy trình kết thúc chia sẻ |

Điểm đáng chú ý: cùng là **địa chỉ giao hàng**, nhưng thời hạn và nhu cầu lưu của cache, bảng giao dịch, đối tác và backup có thể khác nhau. Data map phải giúp xác định được từng quy tắc, không dùng một ô “retention = 1 năm” cho mọi bản sao một cách máy móc.

### 6.1. Phân loại phải theo dữ liệu đang chứa

- Nếu một bảng có thông tin định danh cá nhân, việc đặt nó trong mạng nội bộ không tự biến nó thành dữ liệu công khai.
- Nếu một log vô tình ghi **token còn hoạt động**, bản ghi đó phải được xử lý theo mức bảo vệ phù hợp với secret; cần ngừng ghi, đánh giá phạm vi lộ và thực hiện thu hồi/đổi khóa khi cần.
- Nếu BI chỉ chứa thống kê tổng hợp, có thể đánh giá nhãn thấp hơn **sau khi chứng minh** khó suy ra cá nhân từ kết quả và dữ liệu kết hợp.
- Nếu snapshot sao chép nguyên database, phải giả định nó giữ mức nhạy cảm tương đương nguồn, trừ khi có bằng chứng đã loại hoặc biến đổi trường nhạy cảm đáng tin cậy.

Mã hóa, masking giao diện và phân quyền có thể **giảm rủi ro xử lý** nhưng không thay thế việc xác định dữ liệu thật sự hiện diện ở đâu.

## 7. Quy trình tìm điểm lưu thực tế

Một danh sách do từng nhóm tự điền có thể bỏ sót bản sao do hệ thống tự tạo. Vì vậy, cần kết hợp **khai báo nghiệp vụ, khám phá kỹ thuật và đối chiếu bằng chứng**.

### Bước 1 – Chọn tài sản hoặc luồng ưu tiên

Ưu tiên dữ liệu có hậu quả cao khi lộ: credential, dữ liệu nhận dạng cá nhân, dữ liệu tài chính, hồ sơ liên hệ, thông tin kinh doanh nhạy cảm hoặc tài sản có nghĩa vụ giữ/xóa đặc biệt. Ghi mã tài sản và chủ sở hữu trước khi tìm vị trí lưu.

### Bước 2 – Xác định hệ thống gốc và tất cả luồng đi ra

Phỏng vấn data owner và người triển khai để hiểu nơi tạo/cập nhật, API, sự kiện, batch, webhook, báo cáo và bản export. Từ từng điểm nhận, hỏi tiếp nó lưu trực tiếp, biến đổi, cache hay chuyển tiếp cho nơi khác.

### Bước 3 – Đối chiếu với dấu vết kỹ thuật

Có thể xem **danh sách tài nguyên cloud, schema/catalog database, cấu hình triển khai, pipeline, message broker, storage policy, log routing, backup job và metadata bên nhận**. Kiểm tra cả các tài nguyên nằm ngoài pipeline chính thức như bucket thủ công hoặc export cá nhân được cho phép theo quy trình.

Không nên suy ra chắc chắn một trường được lưu chỉ vì service có quyền đọc: cần xác minh thiết kế hoặc quan sát phù hợp. Ngược lại, một luồng không ghi trong tài liệu nhưng có dấu vết copy file phải được điều tra và bổ sung.

### Bước 4 – Đánh giá từng điểm

Với mỗi điểm, điền metadata ở mục 5; kiểm tra dữ liệu thực tế, quyền, mục đích và thời hạn. Một điểm lưu không có chủ hoặc không rõ mục đích là **vấn đề cần xử lý**, không được coi là đã đạt chỉ vì có tên trong catalog.

### Bước 5 – Đề xuất giảm bản sao

Tự hỏi:

1. Bản sao này có cần cho mục đích đã được phê duyệt không?
2. Có thể chỉ giữ các trường thực sự cần, giảm số bản ghi hoặc độ chi tiết?
3. Có thể tổng hợp tại nguồn thay vì xuất toàn bộ dữ liệu?
4. Có thể chỉ lưu mã tham chiếu với truy xuất có kiểm soát thay cho nguyên payload?
5. Có thể dùng dữ liệu giả lập trong staging, tránh sao chép production?
6. Có thể đặt TTL hoặc lịch xóa sớm hơn nhưng vẫn đáp ứng nghĩa vụ giữ?

Không có nghĩa mọi dữ liệu đều phải xóa ngay: bản sao phục hồi hoặc log an toàn có thể cần thiết. Điều quan trọng là **mỗi nơi giữ đều có mục đích, giới hạn và bằng chứng kiểm soát**.

### Bước 6 – Xác minh và duy trì theo thay đổi

Data steward duy trì bản đồ và đối chiếu định kỳ; technical owner xác minh cấu hình và hoạt động; data owner phê duyệt mục đích, phân loại hoặc ngoại lệ theo thẩm quyền. Mỗi khi thêm trường, tích hợp, môi trường, kho dữ liệu, loại log hay thay đổi retention, phải cập nhật các node và cạnh liên quan.

## 8. Liên kết điểm lưu với vòng đời và xóa dữ liệu

Muốn thực hiện xóa hoặc khử nhận dạng đúng phạm vi, trước tiên cần biết **dữ liệu tồn tại ở đâu**. Một lịch lưu giữ có thể được thiết kế theo tài sản, nhưng yêu cầu kỹ thuật phải được diễn giải cho từng điểm:

| Giai đoạn/điểm | Thông tin cần có | Kiểm soát ví dụ |
| --- | --- | --- |
| **Nguồn chính** | Mục đích và nghĩa vụ giữ hồ sơ; điều kiện hết hạn | Quy tắc xóa hoặc khử nhận dạng bản ghi |
| **Cache/index** | TTL, dependency và cách invalidation | Hủy cache/loại khỏi chỉ mục theo sự kiện xóa |
| **Queue/DLQ** | Retention và xử lý bản ghi lỗi lâu ngày | Giới hạn thời gian message và quyền xem payload |
| **Kho analytics** | Quan hệ lineage và cách xử lý bản gốc/đã tổng hợp | Propagate yêu cầu xóa nếu còn dữ liệu cá nhân |
| **File tạm/export** | Người tạo, quyền tải, thời điểm hết hạn | Dọn file, vô hiệu hóa link và kiểm soát bản tải xuống |
| **Log** | Những trường ghi được phép, lịch lưu và giới hạn truy cập | Không ghi secret, giảm payload, xóa theo lịch log |
| **Backup/DR** | Thời hạn giữ và khả năng xóa chọn lọc | Hết hạn bản sao, hạn chế phục hồi và quy trình reapply deletion sau restore |
| **Đối tác** | Quy định về thời hạn và cơ chế yêu cầu xóa | Yêu cầu xử lý theo thỏa thuận, ghi bằng chứng khi phù hợp |

### 8.1. Một yêu cầu xóa cần đi qua đâu?

~~~mermaid
flowchart TD
    REQ[Yêu cầu xóa hợp lệ / hết thời hạn] --> CHECK[Kiểm tra căn cứ và ngoại lệ lưu giữ]
    CHECK --> LOC[Tra cứu data map theo tài sản và định danh]
    LOC --> MAIN[Xử lý nguồn chính]
    LOC --> CACHE[Xử lý cache và search index]
    LOC --> DERIVED[Xử lý dữ liệu dẫn xuất còn nhận dạng]
    LOC --> PARTNER[Điều phối bên nhận có nghĩa vụ xóa]
    LOC --> BACKUP[Áp dụng lịch và biện pháp backup]
    MAIN --> VERIFY[Xác minh và lưu bằng chứng]
    CACHE --> VERIFY
    DERIVED --> VERIFY
    PARTNER --> VERIFY
    BACKUP --> VERIFY
~~~

Trong thực tế, việc **xóa từng bản ghi khỏi backup bất biến** có thể không khả thi ngay. Chính sách phải nêu thời hạn tồn tại, hạn chế truy cập, phương án hết hạn và cơ chế ngăn dữ liệu đã xóa bị đưa trở lại sử dụng sau khi phục hồi. Không báo “đã xóa ở mọi nơi” khi mới xóa bảng nguồn.

### 8.2. Lưu giữ ngắn hơn không phải lúc nào cũng đúng

Tối thiểu hóa yêu cầu giữ **không lâu hơn mức cần thiết** theo mục đích và nghĩa vụ liên quan. Nếu dữ liệu cần thiết để thực hiện giao dịch, đối soát, giải quyết khiếu nại hoặc phục hồi sau sự cố, việc giữ trong thời hạn đã được phê duyệt có thể hợp lý. Data map giúp phân biệt **thời hạn hợp lệ của bản gốc** với **bản sao tạm không còn mục đích**.

## 9. Điểm lưu trữ và mô hình đe dọa

Một điểm lưu có thể làm tăng rủi ro vì thêm tài khoản, đường truyền, chính sách quyền, vùng xử lý hoặc bên nhận. Khi xem xét từng node, hãy xây dựng ít nhất một kịch bản lộ, sửa hoặc mất dữ liệu.

| Điểm và kịch bản | Điều cần đánh giá | Ví dụ giảm rủi ro |
| --- | --- | --- |
| Bucket export có link công khai | Quyền đọc ẩn danh, thời hạn link, khối lượng và nhãn dữ liệu | Chặn công khai, cấp link ngắn hạn và dọn bản xuất |
| Cache dùng chung giữa tenant | Cô lập key, xác thực, phân tách quyền | Tenant-aware key và kiểm tra ủy quyền ở phía server |
| Log nhận token hoạt động | Quyền truy cập log, archive và thời hạn token | Ngừng ghi, xử lý log, thu hồi/đổi token |
| Read replica chưa quản lý | Nhóm được quyền, vị trí triển khai, vòng đời replica | Kiểm kê và áp dụng bảo vệ tương đương nguồn |
| Staging từ bản production | Mức dữ liệu thật, quyền kỹ sư, tích hợp ngoài | Thay bằng synthetic data, secret thử nghiệm |
| Kho BI có quyền export hàng loạt | Dữ liệu chi tiết, phạm vi người dùng, truy vấn suy luận | Tổng hợp và giới hạn trường/bản ghi, kiểm soát export |

Để đánh giá rủi ro, có thể dùng thang **khả năng xảy ra × tác động**, nhưng cần phân biệt **mức phân loại nội dung** và **rủi ro của kịch bản tại điểm lưu**. Bỏ bản sao không cần thiết có thể giảm cả số đường tiếp cận lẫn lượng dữ liệu bị ảnh hưởng. Mã hóa có thể giảm khả năng đọc trái phép trong một số kịch bản nhưng không chứng minh bản sao đó còn cần thiết.

## 10. Kiểm tra tính đầy đủ và chính xác của data map

Một bản đồ đẹp chưa chắc đúng. Các trường hợp thường gặp:

- **Điểm không có trong bản đồ nhưng tồn tại thật:** file CSV thủ công, log có payload, storage của SaaS, bucket di trú cũ.
- **Điểm có trong bản đồ nhưng đã ngừng hoạt động:** giữ lại bản ghi gây hiểu nhầm, bỏ qua nhiệm vụ xóa và thu hồi quyền.
- **Sai phạm vi trường:** catalog ghi “chỉ lưu mã đơn”, nhưng payload queue chứa cả số điện thoại.
- **Thiếu bản sao gián tiếp:** backup, DLQ, cache hay chỉ mục tìm kiếm vẫn giữ dữ liệu sau khi nguồn xóa.
- **Sai vị trí/quyền:** tài nguyên đã chuyển region hoặc đổi role mà metadata chưa cập nhật.
- **Sai retention:** chính sách ghi TTL 24 giờ nhưng cấu hình thực tế không đặt expire.

### 10.1. Nguồn bằng chứng phù hợp

| Câu hỏi cần xác minh | Bằng chứng có thể dùng |
| --- | --- |
| Điểm có tồn tại không? | Danh sách tài nguyên, inventory cloud, cấu hình hạ tầng, sơ đồ triển khai |
| Có loại dữ liệu nào? | Schema, hợp đồng API, cấu hình serializer/pipeline, mẫu dữ liệu đã được xử lý an toàn |
| Ai có thể truy cập? | IAM, role database, service account, quyền bucket, nhật ký truy cập quản trị |
| Bản sao tạo từ đâu? | Cấu hình CDC, job ETL, message subscription, backup schedule, luồng tích hợp |
| Dữ liệu lưu bao lâu? | TTL runtime, lifecycle rule, retention policy, cấu hình archive và backup |
| Xóa có hiệu quả không? | Kết quả kiểm thử, log tác vụ dọn dẹp, kiểm tra bản sao/index và quy trình restore |
| Đối tác nhận gì? | Contract, payload được duyệt, tài liệu điểm đến, bằng chứng đối soát/phê duyệt |

Khi phát hiện metadata thiếu hoặc bằng chứng mâu thuẫn, ghi **issue** với người phụ trách, mức ưu tiên, thời hạn và điều kiện xác minh đóng. Không tự đánh dấu “đã kiểm kê” chỉ vì một trường trong form có giá trị.

### 10.2. Quy tắc xác minh tự động minh họa

Ví dụ mã giả Python kiểm tra một danh sách điểm lưu đã xuất từ catalog. Mục tiêu là **phát hiện metadata thiếu**, không phải tự chứng nhận hệ thống an toàn:

~~~python
REQUIRED = {
    "storage_id",
    "kind",
    "system",
    "environment",
    "technical_owner",
    "assets",
    "purpose",
    "retention",
}

def audit_storage_point(point):
    issues = []
    for field in sorted(REQUIRED):
        if not point.get(field):
            issues.append(f"missing:{field}")

    for asset in point.get("assets", []):
        if not asset.get("classification"):
            issues.append(f"unclassified:{asset.get('asset_id', 'unknown')}")

    if point.get("kind") in {"cache", "temporary_file", "queue"}:
        retention = point.get("retention", {})
        if not retention.get("cache_ttl") and not retention.get("rule_ref"):
            issues.append("review:temporary_storage_without_ttl_or_rule")

    if not point.get("review", {}).get("evidence"):
        issues.append("missing:verification_evidence")

    return issues
~~~

Quy tắc trên chỉ là gợi ý. Một queue có retention do hệ thống quản lý và một file tạm có lịch dọn khác nhau; công cụ thực tế nên có **schema riêng cho từng loại điểm**, kiểm tra đúng trường, liên kết tới cấu hình thật và tránh cảnh báo sai vì khác tên metadata.

### 10.3. Chỉ số quản trị nên theo dõi

| Chỉ số | Cách tính | Lưu ý |
| --- | --- | --- |
| **Độ bao phủ điểm lưu** | Điểm đã được kiểm kê / tổng điểm đã phát hiện | Mẫu số phải bao gồm cả điểm tự động phát hiện và bản sao ngoài quy trình |
| **Tỷ lệ có owner** | Điểm có technical owner và data owner hợp lệ / số điểm trong phạm vi | Người được ghi có thực sự nhận trách nhiệm không? |
| **Tỷ lệ có phân loại** | Điểm nhạy cảm có nhãn phù hợp / tổng điểm nhạy cảm | Nhãn phản ánh nội dung và dữ liệu trộn hay chưa? |
| **Tỷ lệ có retention** | Điểm có quy tắc đã duyệt và có bằng chứng thực thi / tổng điểm cần giữ có thời hạn | Có tính đến cache, queue, backup, export không? |
| **Số điểm lưu không còn mục đích** | Điểm được xác nhận không còn nhu cầu nhưng chưa xử lý | Phải theo dõi tới khi thu hồi, xóa hoặc có ngoại lệ được duyệt |
| **Thời gian cập nhật map** | Từ thay đổi hệ thống đến xác minh metadata | Giúp phát hiện độ trễ gây sai lệch inventory |

Số lượng điểm lưu **không phải chỉ số an toàn duy nhất**: một điểm giữ toàn bộ bí mật không kiểm soát vẫn nguy hiểm hơn nhiều điểm được phân vùng, bảo vệ và có mục đích hợp lệ. Cần xem đồng thời nhãn, quyền, thời gian giữ, tác động và chất lượng kiểm soát.

## 11. Những sai lầm thiết kế thường gặp

| Sai lầm | Hậu quả | Cách điều chỉnh |
| --- | --- | --- |
| Chỉ vẽ database chính | Bỏ sót bản sao ở cache, log, BI, staging, backup | Lần theo từng luồng và điểm nhận; kiểm tra bản sao |
| Gộp tất cả cloud storage thành một node | Không biết tài nguyên, region, quyền hay lifecycle nào cần sửa | Phân rã theo ranh giới kiểm soát và trách nhiệm |
| Chỉ mô tả nơi truyền dữ liệu, không mô tả nơi ghi | Không thể áp dụng retention hay xóa cho từng điểm | Tách node lưu với mũi tên truyền/biến đổi |
| Đặt một retention cho mọi bản sao | Cache/CSV lưu quá lâu hoặc nguồn xóa sớm trái nghĩa vụ | Xác định mục đích và lịch riêng cho từng nơi |
| Cho rằng mã hóa làm dữ liệu ít nhạy cảm | Nhãn bị hạ sai, bỏ qua yêu cầu tối thiểu hóa | Gắn nhãn theo nội dung và tác động; mã hóa là kiểm soát |
| Cho rằng tệp tạm tự biến mất | File có thể còn sau lỗi hoặc timeout | Cơ chế dọn, hạn hết, kiểm thử tình huống lỗi |
| Cho rằng xóa ở nguồn là hoàn tất | Bản sao và đối tác vẫn còn dữ liệu | Truy theo lineage, xác minh từng nơi và ngoại lệ backup |
| Bỏ qua quyền export của BI và log | Người dùng có thể lấy dữ liệu dù không có quyền DB nguồn | Kiểm tra quyền ở từng điểm, giới hạn trường và bản ghi |
| Lưu dữ liệu thật trong catalog | Catalog trở thành nơi chứa dữ liệu nhạy cảm mới | Chỉ lưu metadata và tham chiếu đã được kiểm soát |
| Không cập nhật map khi hệ thống thay đổi | Quyền, vùng và điểm lưu thực lệch khỏi tài liệu | Gắn rà soát map với change management và kiểm thử |

## 12. Bài tập thực hành: tìm điểm lưu còn thiếu

**Tình huống:** Một ứng dụng đặt lịch dịch vụ có database production chứa tên, số điện thoại, địa chỉ và thời gian hẹn. Tài liệu data map hiện chỉ có **Appointment API → PostgreSQL**. Nhóm vận hành cho biết ứng dụng còn có Redis cache, log tập trung, báo cáo BI, một bucket chứa file export hằng ngày, bản snapshot để phục hồi, staging copy từ production và một đối tác gửi SMS nhắc lịch. Khi xử lý lỗi, ứng dụng ghi nguyên payload request; file export chưa có lịch xóa.

Hãy thực hiện các nhiệm vụ:

1. Bổ sung các điểm lưu và luồng truyền bị thiếu, phân biệt nguồn với bản sao.
2. Với từng điểm, ghi mục đích, tài sản/trường liên quan, nhãn, người quản lý, quyền và retention cần xác minh.
3. Đề xuất ba cách giảm bản sao hoặc giảm trường dữ liệu không cần thiết.
4. Chỉ ra trường hợp nào cần xử lý nhanh và bằng chứng nào dùng để xác minh sau sửa.
5. Mô tả quy trình xử lý một yêu cầu xóa hợp lệ liên quan tới lịch hẹn và những bản sao cần xem xét.

### 12.1. Đáp án định hướng

**Các điểm cần bổ sung:** PostgreSQL (nguồn), Redis (bản cache), log store (bản ghi sự kiện), kho BI và extract, object bucket (export), backup/snapshot, staging (bản sao test), cùng hệ thống của đối tác SMS nhận số điện thoại và thông tin hẹn cần thiết. Kiểm tra thêm queue, thư mục tạm, file tải về và đường truyền API nếu hạ tầng có sử dụng.

**Dữ liệu và mục đích:** PostgreSQL phục vụ vận hành lịch hẹn; Redis chỉ cache bản ghi cần thiết trong thời gian ngắn; BI nên nhận số liệu tổng hợp thay cho địa chỉ và điện thoại; SMS partner chỉ nhận số điện thoại và nội dung/timing cần gửi; log giữ request ID, trạng thái và mã lỗi thay vì payload liên hệ; staging ưu tiên dữ liệu giả lập. Mỗi điểm có owner, phạm vi người nhận và lịch giữ riêng.

**Ưu tiên giảm rủi ro:** Ngừng ghi payload nhạy cảm vào log, đánh giá và xử lý dữ liệu log đã tồn tại theo quy trình; đặt thời hạn và quyền cho file export; thay snapshot production trong staging bằng dữ liệu giả; cắt bớt dữ liệu chuyển vào BI và đối tác nếu không phục vụ mục đích. Nếu log chứa token hoặc secret còn hiệu lực, cần áp dụng quy trình xử lý sự cố và thu hồi credential phù hợp.

**Xác minh:** so sánh schema API, payload sự kiện, cấu hình filter log, quyền bucket, lifecycle policy, bằng chứng dọn file, dữ liệu staging và contract/điều kiện chia sẻ của đối tác. Thử kiểm tra trường hợp lỗi vì đây là lúc payload hay bị ghi ngoài ý muốn.

**Xóa:** xác định yêu cầu hợp lệ và ngoại lệ giữ, xử lý bản gốc, vô hiệu hóa Redis, xem xét chỉ mục/BI còn nhận dạng, log và file export theo quy trình, điều phối với đối tác; backup theo lịch và chính sách khôi phục đã được phê duyệt. Lưu bằng chứng hoàn thành hoặc những ngoại lệ có thời hạn rõ.

### 12.2. Checklist để tự rà soát một điểm lưu

- [ ] Có mã định danh, hệ thống và môi trường cụ thể; không chỉ ghi “database” hoặc “cloud”.
- [ ] Biết **nguồn**, **bản sao liên quan** và ít nhất một luồng đi/đến.
- [ ] Biết loại dữ liệu, trường nhạy cảm và **nhãn phân loại** dựa trên nội dung thực.
- [ ] Có data owner, người duy trì inventory và technical owner chịu trách nhiệm thực thi.
- [ ] Có mục đích, phạm vi bản ghi/trường và người/bên nhận được phép.
- [ ] Có thông tin tài nguyên, vùng lưu và nhà cung cấp khi cần cho đánh giá.
- [ ] Có quyền đọc, ghi, export, khôi phục và các kiểm soát kỹ thuật phù hợp.
- [ ] Có retention/TTL, trigger xóa và xử lý bản sao, backup, dữ liệu test.
- [ ] Đã kiểm tra log, cache, queue, file tạm, chỉ mục và dữ liệu đối tác.
- [ ] Có bằng chứng đối chiếu hiện trạng, ngày kiểm tra và người chịu trách nhiệm vấn đề còn mở.

**Ghi nhớ:** data map hữu ích khi nó trả lời được **“Dữ liệu này đang tồn tại ở đâu và vì sao?”** đến mức có thể hành động. Việc nhận diện điểm lưu trữ phải bao phủ cả dữ liệu gốc và các bản sao hữu hình hoặc phát sinh tự động. Từ đó, tổ chức mới áp dụng nhất quán phân loại, giới hạn chia sẻ, masking, retention, xóa dữ liệu và bảo vệ log, backup, staging trên toàn bộ vòng đời.

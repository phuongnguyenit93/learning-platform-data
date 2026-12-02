# Personal data

## Mục tiêu học tập

Sau bài học này, người học có thể:

- Giải thích **personal data (dữ liệu cá nhân)** theo khả năng nhận diện một **cá nhân cụ thể**, trực tiếp hoặc gián tiếp, và nhận biết vì sao cần xem xét cả ngữ cảnh sử dụng.
- Phân biệt dữ liệu cá nhân với **dữ liệu nhạy cảm**, **định danh trực tiếp/gián tiếp**, dữ liệu đã **masking**, **pseudonymization**, **anonymization** và dữ liệu tổng hợp.
- Đánh giá dữ liệu cá nhân ở mức **trường, bản ghi, tập dữ liệu và luồng chia sẻ**, thay vì tự động gắn cùng một mức nhạy cảm cho mọi dữ liệu.
- Lập inventory và data map cho dữ liệu cá nhân, từ khi thu thập đến xử lý, sao chép vào log/cache/backup/test, chia sẻ và xóa.
- Đề xuất nguyên tắc **thu thập tối thiểu, giới hạn mục đích, phân quyền, masking, retention, xóa dữ liệu và xác minh** cho các hệ thống ứng dụng.
- Nhận diện lỗi thường gặp khi cho rằng một chuỗi đã hash, dữ liệu công khai hoặc trường không chứa họ tên thì không còn là dữ liệu cá nhân.

## 1. Personal data là gì?

**Personal data** là thông tin **liên quan đến một cá nhân đã được xác định hoặc có thể được xác định**, trực tiếp hay gián tiếp, thông qua chính dữ liệu đó hoặc khi kết hợp với những thông tin và phương tiện nhận diện khác có liên quan.

Một số ví dụ dễ nhận thấy là tên kèm thông tin liên hệ, số điện thoại, email cá nhân, hình ảnh nhận diện được một người hoặc hồ sơ gắn với một tài khoản. Tuy nhiên, dữ liệu cá nhân **không giới hạn ở tên, số giấy tờ hay địa chỉ**. Mã khách hàng, lịch sử mua sắm, địa chỉ IP, dữ liệu thiết bị và điểm dự đoán có thể là dữ liệu cá nhân khi chúng liên quan tới một người có thể xác định.

Ví dụ một ứng dụng bán hàng chỉ lưu giá trị `customer_id = C-4821` trong bảng đơn hàng. Nếu tổ chức còn có bảng tài khoản ánh xạ `C-4821` tới tên và số điện thoại của người mua, mã này vẫn có khả năng liên kết đến cá nhân. Việc không chứa họ tên trong cùng bảng **không tự khiến dữ liệu trở thành vô danh**.

Khả năng xác định cần được đánh giá trong **bối cảnh thực tế**: những dữ liệu khác có thể kết hợp, quyền truy cập vào bảng ánh xạ, khả năng suy luận, mục đích và các phương tiện nhận diện có khả năng được sử dụng. Một tổ chức có thể không tự biết danh tính từ một tập dữ liệu, nhưng các bên nhận hoặc nguồn dữ liệu khác có thể tạo ra khả năng liên kết đáng kể.

> **Câu hỏi trọng tâm:** “Thông tin này có liên quan tới một người và người đó có thể được xác định, trực tiếp hoặc qua liên kết hợp lý, hay không?”

### 1.1. Người được mô tả và chủ thể dữ liệu

Một cá nhân có dữ liệu liên quan thường được gọi là **data subject (chủ thể dữ liệu)** trong nhiều tài liệu bảo vệ dữ liệu. Các quyền, nghĩa vụ và điều kiện xử lý cụ thể phụ thuộc luật và chính sách áp dụng, không thể suy ra hoàn toàn chỉ từ nhãn `personal_data`.

Phạm vi định nghĩa pháp lý có thể khác nhau giữa các khu vực, ngành và tình huống. Bài học này cung cấp **khung kỹ thuật và quản trị tổng quát** cho module `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION`; khi áp dụng chính thức phải đối chiếu quy định hiện hành và quyết định của bộ phận chịu trách nhiệm.

### 1.2. Không đồng nhất dữ liệu cá nhân với dữ liệu bí mật

Một email được công bố công khai và gắn với một cá nhân vẫn có thể là dữ liệu cá nhân. Một khóa API nội bộ có thể cực kỳ bí mật dù không tự mô tả con người; đó là một loại thông tin cần bảo vệ khác. Hai khái niệm liên quan nhưng không đồng nhất:

- **Personal data** mô tả quan hệ của thông tin với cá nhân có thể nhận diện.
- **Confidentiality / classification level** mô tả mức bảo vệ cần áp dụng theo chính sách và rủi ro.
- **Sensitive personal data** là nhóm dữ liệu cá nhân có đặc tính hoặc tác động đòi hỏi kiểm soát nghiêm ngặt hơn theo ngữ cảnh và, khi áp dụng, theo danh mục pháp lý liên quan.

Vì thế, **“personal data” là loại dữ liệu, không phải một mức phân loại duy nhất**.

## 2. Các loại dữ liệu cá nhân và cách nhận diện

### 2.1. Định danh trực tiếp và gián tiếp

| Nhóm | Ví dụ minh họa | Điều cần đánh giá |
|---|---|---|
| **Định danh trực tiếp** | Họ tên kèm bối cảnh, email cá nhân, số điện thoại, số định danh cá nhân | Có thể trực tiếp chỉ tới một người; tên phổ biến đứng riêng chưa chắc xác định duy nhất |
| **Định danh gián tiếp** | Mã khách hàng, cookie ID, device ID, địa chỉ IP, mã đơn | Có bảng ánh xạ, nhật ký hoặc dữ liệu khác giúp xác định một người không? |
| **Liên hệ và nơi ở** | Địa chỉ giao hàng, người nhận, thông tin liên hệ khẩn cấp | Thông tin có thể liên quan nhiều người, không chỉ chủ tài khoản |
| **Tài khoản và hoạt động** | Lịch sử đăng nhập, đơn hàng, hành vi sử dụng, lịch sử hỗ trợ | Gắn với một user ID hoặc có thể liên kết giữa các sự kiện không? |
| **Vị trí và thời gian** | Tọa độ GPS, lịch sử di chuyển, vị trí theo thời gian | Kết hợp chuỗi vị trí có thể làm lộ thói quen hoặc danh tính |
| **Hình ảnh, giọng nói** | Ảnh chân dung, bản ghi cuộc gọi, video có người | Người đó có thể nhận diện qua nội dung hay kết hợp nguồn khác không? |
| **Dữ liệu suy luận/được tạo ra** | Điểm rủi ro gắn tài khoản, phân nhóm hành vi, dự đoán sở thích | Nếu mô tả người có thể xác định, dữ liệu suy luận cũng có thể là dữ liệu cá nhân |
| **Thông tin nghề nghiệp** | Email công việc dạng tên người, lịch làm việc, đánh giá nhân sự | Bối cảnh công việc không tự loại trừ tính cá nhân của thông tin |
| **Thông tin đã công khai** | Tên và ảnh trên hồ sơ công khai | Công khai không đồng nghĩa không còn là dữ liệu cá nhân hoặc được dùng cho mọi mục đích |

**Ví dụ ngữ cảnh:** `192.0.2.14` là địa chỉ thuộc dải IP dùng cho tài liệu minh họa. Trong hệ thống thực, một địa chỉ IP được ghi kèm thời điểm, phiên đăng nhập, tài khoản hoặc metadata mạng có thể giúp liên kết tới một cá nhân. Việc đánh giá phải dựa trên dữ liệu và khả năng liên kết thực tế, không chỉ tên cột `ip_address`.

Một trường `notes` có nội dung tự do có thể vô tình chứa số điện thoại, tình trạng sức khỏe hoặc thông tin về người thứ ba. Vì thế, quét schema theo tên trường chỉ là **bước gợi ý phát hiện**, chưa đủ để xác nhận dữ liệu không có yếu tố cá nhân.

### 2.2. Dữ liệu cá nhân có thể nhạy cảm hơn do bản chất hoặc bối cảnh

Có những nhóm dữ liệu thường cần đánh giá đặc biệt, chẳng hạn thông tin sức khỏe, sinh trắc học dùng để xác định duy nhất cá nhân, chi tiết tài chính, thông tin trẻ em, vị trí chính xác hoặc dữ liệu tiết lộ khía cạnh riêng tư quan trọng. **Danh mục được luật coi là nhạy cảm không giống nhau ở mọi nơi**. Không tự tạo “danh sách pháp lý chung” cho mọi tổ chức.

Cũng không nên đánh giá chỉ theo tên nhóm. Ví dụ:

- Số điện thoại người nhận hàng dùng để liên hệ giao hàng có mục đích và rủi ro khác với một tập số điện thoại được xuất để tạo hồ sơ người dùng.
- Vùng giao hàng ở mức quận phục vụ ước tính phí có thể ít nhạy cảm hơn chuỗi vị trí chính xác theo từng phút.
- Một thống kê tổng số đơn theo tuần thường ít có nguy cơ nhận diện hơn lịch sử mua chi tiết của từng tài khoản.
- Dữ liệu về một cá nhân đã được kết hợp với thông tin sức khỏe hoặc dữ liệu tài chính có thể cần mức kiểm soát cao hơn khi đứng riêng.

Mục tiêu của phân loại là **đánh giá tác động khi dữ liệu bị lộ, sửa sai, mất hoặc sử dụng ngoài mục đích** và chọn kiểm soát tương xứng.

## 3. Những trường hợp biên: có phải personal data không?

### 3.1. Mã định danh và dữ liệu giả danh

**Pseudonymization (giả danh hóa)** là việc thay thông tin nhận dạng bằng mã hoặc giá trị khác và quản lý thêm thông tin để có thể liên kết lại trong những điều kiện nhất định.

Ví dụ:

```text
customer_id:  C-4821
external_ref: PX-7A29
mapping:      PX-7A29 -> C-4821 -> hồ sơ khách hàng
```

Nếu tổ chức còn khả năng liên kết `PX-7A29` trở lại người cụ thể thông qua bảng ánh xạ hoặc dữ liệu khác, tập giả danh vẫn cần đánh giá như dữ liệu cá nhân. Giả danh hóa có thể **giảm rủi ro khi thực hiện và bảo vệ đúng**, nhưng không đồng nghĩa ẩn danh hóa.

### 3.2. Hash, encryption và masking

| Biện pháp | Tác dụng chính | Có làm dữ liệu chắc chắn không còn là personal data? |
|---|---|---|
| **Hash** | Biến một giá trị thành đầu ra theo thuật toán hash; tùy đầu vào và cách dùng có thể vẫn đối chiếu hoặc dò đoán | **Không.** Nếu vẫn liên kết đến cá nhân hoặc có thể suy ra từ tập giá trị thì vẫn cần bảo vệ |
| **Encryption** | Giảm khả năng đọc dữ liệu khi không có khóa giải mã | **Không.** Dữ liệu có thể được giải mã và dùng theo quyền; vẫn liên quan đến cá nhân |
| **Masking** | Che một phần thông tin ở nơi hiển thị hoặc trong bản xuất | **Không.** Giá trị gốc có thể còn trong database, API, log hoặc bản sao |
| **Tokenization/pseudonymization** | Thay giá trị bằng token/mã tham chiếu | **Không mặc định.** Phụ thuộc khả năng ánh xạ và liên kết lại |
| **Aggregation** | Gom nhiều bản ghi thành số liệu tổng hợp | **Tùy trường hợp.** Nhóm quá nhỏ hoặc kết hợp nhiều chiều có thể lộ thông tin |
| **Anonymization** | Biến đổi để không còn nhận diện được cá nhân theo tiêu chí và bối cảnh áp dụng | **Chỉ khi được đánh giá và chứng minh phù hợp**, không phải tự khai |

Ví dụ hiển thị `090****567` không có nghĩa backend được phép gửi số đầy đủ cho mọi client. Quyền, mục đích, phạm vi API và bảo vệ nơi lưu vẫn phải được kiểm soát.

### 3.3. Dữ liệu ẩn danh và dữ liệu tổng hợp

**Anonymization (ẩn danh hóa)** đòi hỏi đánh giá khả năng nhận diện hoặc tái nhận diện từ dữ liệu còn lại, các nguồn có thể kết hợp và kỹ thuật có thể được sử dụng. Bỏ tên, địa chỉ hoặc thay bằng số ngẫu nhiên chỉ là **một bước biến đổi**; không đủ để tự tuyên bố ẩn danh.

Giả sử báo cáo chỉ có “1 đơn hàng tại một khu vực rất nhỏ vào 02:13”. Khi kết hợp với thông tin công khai khác, người đọc có thể suy ra ai đã đặt đơn. Vì vậy, dữ liệu tổng hợp cần được đánh giá thêm về kích thước nhóm, độ chi tiết và các kịch bản liên kết trước khi công bố rộng.

Dữ liệu tổng hợp có thể giảm rủi ro đáng kể, nhưng **không có ngưỡng số lượng nhóm phổ quát** giúp bảo đảm ẩn danh cho mọi tập và mục đích.

## 4. Personal data và các mức phân loại nội bộ

Nhiều tổ chức dùng nhãn `PUBLIC`, `INTERNAL`, `CONFIDENTIAL`, `RESTRICTED` hoặc một hệ nhãn khác. Đây là **ví dụ chính sách**, không phải các mức bắt buộc về mặt pháp lý. Việc xác định nhãn cần xem xét khả năng nhận diện, tác động, mục đích, người nhận và các ràng buộc pháp lý/chính sách.

| Nhãn minh họa | Ý nghĩa trong một chính sách mẫu | Ví dụ/ghi chú khi có personal data |
|---|---|---|
| `PUBLIC` | Được phê duyệt công bố với phạm vi xác định | Một thông tin liên hệ cá nhân được phép đăng công khai vẫn là personal data; chỉ công bố theo mục đích đã xác định |
| `INTERNAL` | Dùng nội bộ với tác động dự kiến thấp hơn | Metadata vận hành không có định danh rõ ràng, đã đánh giá nguy cơ liên kết; không tự giả định mọi dữ liệu cá nhân thuộc mức này |
| `CONFIDENTIAL` | Lộ lọt hoặc sử dụng sai có thể gây tác động đáng kể | Mã khách hàng có thể liên kết với hồ sơ, lịch sử đơn riêng lẻ, thông tin liên hệ trong bối cảnh sử dụng hạn chế |
| `RESTRICTED` | Mức cần hạn chế chặt do tác động hoặc yêu cầu đặc biệt | Bộ hồ sơ chi tiết có dữ liệu riêng tư quan trọng, thông tin tài chính/sức khỏe nhạy cảm theo chính sách, tập kết hợp có nguy cơ cao |

Bảng chỉ có tác dụng **minh họa cách suy nghĩ**. Chẳng hạn việc chọn mức cho số điện thoại phải dựa vào chính sách và tình huống cụ thể, không có quy tắc “mọi số điện thoại đều `RESTRICTED`” áp dụng cho mọi tổ chức.

Một chính sách hữu ích cần ghi:

1. **Tiêu chí gắn nhãn** dựa trên tác động và các yêu cầu bắt buộc.
2. **Đơn vị phân loại**: hệ thống, bảng, cột, file, dataset, bản ghi hoặc luồng.
3. **Quy tắc cho tập dữ liệu kết hợp**, bản xuất và bản sao.
4. **Kiểm soát tương ứng** về truy cập, chia sẻ, che dữ liệu, log, retention và xóa.
5. **Owner, quy trình xác minh, ngoại lệ và chu kỳ rà soát**.

### 4.1. Phân loại phải có độ chi tiết thích hợp

Bảng `customers` có thể chứa `customer_id`, `display_name`, `phone` và một trường ghi chú có thông tin riêng tư đặc biệt. Gắn một nhãn ở cấp database giúp có mức bảo vệ nền tảng, nhưng không đủ để quyết định trường nào được hiển thị hay chuyển cho đối tác.

Tương tự, một tệp CSV kết hợp họ tên, số điện thoại, lịch sử mua và địa chỉ cần được **đánh giá như một tập dữ liệu mới**, ngay cả khi mỗi trường đã có nhãn riêng.

Khi không thể phân loại đến cấp trường ngay, có thể áp dụng biện pháp thận trọng theo rủi ro cao hơn rồi ưu tiên rà soát. Không nên hạ mức nhãn chỉ vì chưa có thông tin.

## 5. Data inventory và data map cho personal data

Trước khi thiết kế quyền, masking, retention hoặc xóa, cần biết dữ liệu cá nhân xuất hiện ở đâu và chảy tới những hệ thống nào.

### 5.1. Những nơi cần kiểm kê

| Loại tài sản | Ví dụ trong hệ thống đặt hàng | Câu hỏi kiểm kê quan trọng |
|---|---|---|
| Database gốc | `customer_profile`, `shipping_details` | Trường nào liên quan cá nhân, owner và mục đích là gì? |
| API và integration | Checkout API, Shipping API | Payload tối thiểu là gì? Bên nhận nào được phép? |
| Event và queue | `OrderCreated`, retry, dead-letter queue | Sự kiện có gửi nguyên hồ sơ không? TTL và replay ra sao? |
| Cache và chỉ mục | Redis profile cache, search index | Dữ liệu nào được cache và vô hiệu hóa khi sửa/xóa? |
| Log và trace | Access log, error report, APM | Có request body, cookie, token, email, địa chỉ hay số điện thoại không? |
| Backup/replica | Snapshot PostgreSQL, object backup | Retention, quyền restore và nguy cơ tái xuất hiện dữ liệu sau xóa? |
| Analytics/BI | Warehouse, dashboard, CSV | Cần dữ liệu định danh hay chỉ số liệu tổng hợp? |
| Môi trường test | Staging, fixture, bản dump production | Có thể dùng dữ liệu tổng hợp, dữ liệu đã biến đổi có kiểm chứng? |
| Bên thứ ba | Vận chuyển, email provider, hỗ trợ | Trường nào được gửi, mục đích, thời hạn và trách nhiệm bên nhận? |

Sơ đồ minh họa:

```mermaid
flowchart TD
    U[Khách hàng] -->|Thông tin đặt hàng| A[Checkout API]
    A --> D[(Order DB)]
    A -->|Sự kiện đơn| Q[(Event Queue)]
    Q --> W[Shipping Worker]
    W -->|Thông tin giao cần thiết| P[Đối tác vận chuyển]
    A -->|Metadata an toàn| L[(Log/Trace)]
    D --> B[(Backup)]
    D --> C[(Cache/Search)]
    D --> X[Analytics]
    D --> T[Staging/Test theo quy trình]
```

Sơ đồ này **chưa khẳng định** mọi nơi thực sự đang giữ dữ liệu định danh. Trong triển khai thật, cần xác minh event schema, cấu hình log, dữ liệu đưa sang BI, snapshot, cache và hợp đồng/luồng tại đối tác. Đường truyền có thể chỉ chứa mã tham chiếu hoặc bản tổng hợp; phải ghi đúng nội dung.

### 5.2. Metadata cần lưu

Một bản ghi inventory cho dữ liệu cá nhân nên có `asset_id`, data owner, technical custodian, vị trí và môi trường, danh sách trường/nhóm dữ liệu, nguồn, nơi nhận, mục đích xử lý, nhãn theo chính sách, phạm vi quyền, retention, cơ chế xóa, bản sao liên quan và bằng chứng xác minh.

**Inventory nên chứa metadata, không chứa bản ghi cá nhân thô.** Đừng lưu giá trị email, số điện thoại, token, ảnh giấy tờ hoặc connection string có mật khẩu chỉ để “làm ví dụ” trong catalog quản trị.

Ví dụ YAML minh họa:

```yaml
asset_id: orders.shipping_details
asset_type: database_table
environment: production
data_owner: logistics-operations
technical_owner: order-platform
purpose_ids:
  - P-FULFILL-DELIVERY
fields:
  - name: shipment_id
    category: linkable_identifier
    personal_data: true
    classification: CONFIDENTIAL
  - name: recipient_phone
    category: direct_contact
    personal_data: true
    classification: RESTRICTED
  - name: delivery_address
    category: address
    personal_data: true
    classification: RESTRICTED
downstream_assets:
  - shipping.dispatch_queue
  - partner.shipping_request
  - recovery.orders_backup
access_policy: order-fulfillment-access-policy
retention_rule: shipping-lifecycle-policy
deletion_workflow: shipping-data-expiry
last_verified_at: "2026-11-30"
verification_state: owner_reviewed
```

Các nhãn `CONFIDENTIAL`/`RESTRICTED`, trường `personal_data: true` và rule chỉ là **đề xuất metadata để học**. Chúng không tự thực thi kiểm soát hay chứng minh rằng chủ sở hữu đã hoàn thành toàn bộ đánh giá pháp lý. `owner_reviewed` cũng chưa có nghĩa các cấu hình thực tế đã được xác minh.

## 6. Mục đích xử lý quyết định dữ liệu nào thực sự cần

Định nghĩa dữ liệu cá nhân giúp xác định **đối tượng cần bảo vệ**. **Purpose statement** giúp xác định vì sao từng trường được thu thập, xử lý và chia sẻ. Hai hoạt động phải gắn với nhau.

Ví dụ mục đích giao hàng:

> “Sử dụng tên người nhận, thông tin liên hệ và địa chỉ của đơn đang xử lý để tổ chức giao hàng và liên hệ khi giao.”

Đối chiếu từng trường:

| Trường | Có cần cho mục đích giao hàng minh họa? | Hướng xử lý |
|---|---|---|
| `shipment_id` | Có, để điều phối và đối chiếu đơn | Chỉ dùng cho các đơn trong phạm vi phụ trách |
| `recipient_name` | Thường cần để giao đúng người | Giới hạn quyền theo đơn và chỉ gửi đối tác khi cần |
| `recipient_phone` | Có thể cần để liên hệ giao | Chỉ cung cấp cho vai trò/đối tác phục vụ đơn đang giao |
| `delivery_address` | Cần để giao tới đúng nơi | Bảo vệ khi truyền/lưu, hạn chế log và bản xuất |
| `date_of_birth` | Không thấy cần cho quy trình giao thông thường | Không đưa vào DTO giao hàng nếu chưa có mục đích hợp lệ riêng |
| `marketing_preferences` | Không liên quan trực tiếp tới thực hiện giao | Không chia sẻ cho đối tác chỉ vì field đã có trong hồ sơ |
| `browsing_history` | Không cần cho mục đích này | Không đưa vào API/event dành cho giao hàng |

Đây là phân tích **nhu cầu nghiệp vụ minh họa**, không tự xác định điều kiện pháp lý cho hoạt động. Một trường có thể cần cho mục đích khác, nhưng phải được mô tả và quản trị riêng.

### 6.1. Mục đích và căn cứ xử lý không phải một

Có thể xác định rất rõ “gửi biên nhận cho đơn hàng đã hoàn tất” nhưng vẫn cần người có trách nhiệm đánh giá điều kiện/căn cứ xử lý, nghĩa vụ minh bạch, người nhận, quyền của chủ thể dữ liệu và các yêu cầu khác theo quy định áp dụng.

Không giả định rằng xử lý dữ liệu cá nhân **lúc nào cũng dựa vào sự đồng ý**, cũng không giả định một mục đích hợp lý tự đủ để cho phép xử lý. Căn cứ và điều kiện xử lý phải được xác định theo khung pháp lý áp dụng, không thể suy ra từ nhãn phân loại.

### 6.2. Ngăn mở rộng mục đích ngoài phạm vi

Email dùng để gửi biên nhận có thể đồng thời phục vụ quảng cáo, nhưng **đây có thể là mục đích khác** cần đánh giá độc lập. Một nhóm không nên xuất toàn bộ email khách hàng để gửi tin tiếp thị chỉ vì họ đã có quyền truy cập dữ liệu phục vụ đơn hàng.

Khi thêm consumer, nhà cung cấp hoặc tính năng mới, cần xem lại purpose statement, tập trường, căn cứ/điều kiện xử lý, thông báo và quyền lựa chọn của người dùng khi áp dụng, thời hạn lưu, điểm tạo bản sao và quyền truy cập.

## 7. Tối thiểu hóa dữ liệu cá nhân trong thiết kế hệ thống

**Data minimization** yêu cầu cân nhắc hạn chế dữ liệu theo mục đích, độ chi tiết, phạm vi người nhận và thời gian tồn tại. Với personal data, cần thực hiện từ thiết kế biểu mẫu tới API, job, báo cáo và môi trường kiểm thử.

### 7.1. Tối thiểu khi thu thập

- **Không thu trước để dành:** chỉ yêu cầu ngày sinh, địa chỉ đầy đủ hoặc thông tin định danh bổ sung khi có mục đích được xác định và điều kiện xử lý tương ứng.
- **Chọn độ chi tiết phù hợp:** nếu chỉ cần vùng giao hàng, chưa chắc phải thu GPS chính xác liên tục.
- **Giải thích trường bắt buộc/tùy chọn:** một trường được đánh dấu optional không có nghĩa tự nhiên cần thiết cho mục đích.
- **Hạn chế free text:** trường ghi chú tự do dễ nhận thông tin về sức khỏe, gia đình hoặc người thứ ba ngoài dự kiến; áp dụng hướng dẫn nhập và kiểm soát thích hợp.

### 7.2. Tối thiểu khi truy vấn và truyền dữ liệu

Ví dụ một worker chỉ cần mã vận đơn, tên, số liên hệ và địa chỉ:

```sql
SELECT shipment_id, recipient_name, recipient_phone, delivery_address
FROM shipping_details
WHERE shipment_id = :shipment_id
  AND status = 'READY_FOR_DISPATCH';
```

SQL minh họa chỉ cho thấy **chọn đúng field và bản ghi**. Nó không tự kiểm tra người gọi có quyền xử lý đơn hoặc mục đích thích hợp. Kiểm tra quyền phải được thực hiện ở tầng phù hợp trước khi trả dữ liệu.

Một DTO cho đối tác có thể có dạng:

```json
{
  "shipment_id": "SHIP-0317",
  "recipient": {
    "name": "Nguoi Nhan Mau",
    "phone": "0900000000",
    "delivery_address": "Dia chi gia lap"
  }
}
```

Địa chỉ và số liên hệ ở ví dụ chỉ là giá trị giả định; trong hệ thống thật phải áp dụng quyền, bảo mật đường truyền, hạn chế bản sao, log redaction và ràng buộc xử lý với bên nhận.

### 7.3. Tối thiểu bản sao và phạm vi chia sẻ

- Nếu consumer chỉ cần mã đơn, cân nhắc gửi ID thay cho toàn bộ object; đánh giá thêm khả năng sẵn sàng và truy vấn khi source gián đoạn.
- Nếu BI chỉ cần số đơn theo tuần, cân nhắc tổng hợp ở nguồn thay vì đồng bộ danh tính và lịch sử chi tiết.
- Hạn chế CSV xuất hàng loạt, email đính kèm và link tải; xác định owner, quyền và thời hạn.
- Tránh đưa production data sang staging/test khi có thể tạo dữ liệu tổng hợp phù hợp yêu cầu kiểm thử.
- Ghi rõ mọi bản sao trong inventory, kể cả những nơi dữ liệu bị lưu tự động như retry queue, log, cache và backup.

Tối thiểu hóa không đồng nghĩa xóa hết các bản dự phòng cần thiết. Backup và replica có thể phục vụ phục hồi, tính sẵn sàng và nghĩa vụ lưu giữ; cần cân bằng số bản, thời hạn, quyền và mục tiêu RPO/RTO.

## 8. Kiểm soát personal data theo vòng đời

### 8.1. Thu thập và truyền

Tại API/form, xác định mục đích, thu đúng trường và kiểm tra dữ liệu đầu vào. Khi truyền giữa các service hoặc tới đối tác, dùng cơ chế bảo vệ phù hợp như xác thực hệ thống, kiểm soát quyền, mã hóa đường truyền và giới hạn trường. Cần đánh giá **cả dữ liệu phía client** nếu trình duyệt hoặc ứng dụng giữ cache, local storage hoặc bản offline.

Không log raw request chỉ để debug. Token, cookie, header nhận dạng và trường liên hệ có thể đi vào access log, reverse proxy hoặc APM nếu cấu hình thiếu kiểm soát.

### 8.2. Lưu trữ, phân quyền và masking

Mã hóa khi lưu và phân quyền truy cập có vai trò bổ sung cho nhau: mã hóa không tự bảo đảm rằng mọi tài khoản được cấp khóa đều có lý do công việc để xem dữ liệu.

Với giao diện hỗ trợ, có thể hiển thị `090****567` cho các thao tác không cần số đầy đủ. Khi có nhu cầu liên hệ được phê duyệt, hệ thống kiểm tra quyền theo **vai trò, đối tượng đơn hàng và mục đích** trước khi cho xem đầy đủ. Audit event nên chỉ ghi metadata đủ phục vụ kiểm tra.

**Masking ở UI không bảo vệ một API vẫn trả về toàn bộ trường bị che**. Cần kiểm tra cả DTO, response, file export, cache, clipboard, log và ảnh chụp màn hình theo ngữ cảnh.

### 8.3. Log, trace và monitoring

Một log chứa `request_id`, thời gian, tên endpoint, mã lỗi thường hữu ích cho mục đích vận hành. Log chứa số điện thoại, email đầy đủ, địa chỉ hoặc toàn bộ JSON request có thể tạo một bản sao dữ liệu cá nhân ở hệ thống quan sát.

Nên:

1. Thiết kế schema log theo nhu cầu điều tra lỗi, tránh dump toàn bộ đối tượng.
2. Redact hoặc bỏ trường nhạy cảm **trước khi phát log**.
3. Kiểm tra cả happy path, error path, timeout, retry và exception handler.
4. Áp dụng quyền đọc log và retention riêng, kiểm soát export/truyền sang nhà cung cấp quan sát.
5. Rà soát log cũ và kho lưu dài hạn khi đã phát hiện dữ liệu cá nhân từng bị ghi không cần thiết.

### 8.4. Backup, archive và phục hồi

Backup có thể chứa nguyên trạng personal data của nhiều thời điểm. Vì vậy cần xác định:

- Mục tiêu khôi phục và lý do giữ bản sao.
- Người có quyền tạo, tải, đọc, khôi phục và xóa bản backup.
- Mã hóa, quản lý khóa, nơi lưu và số bản cần thiết.
- Retention, lịch hết hạn, ngoại lệ hoặc yêu cầu giữ.
- Quy trình kiểm tra khi dữ liệu đã bị xóa ở nguồn nhưng **tái xuất hiện sau khi khôi phục backup cũ**.

Không tuyên bố “đã xóa toàn bộ” chỉ vì lệnh DELETE ở database chính thành công. Với backup bất biến, việc xóa từng bản ghi ngay có thể không khả thi hoặc không phù hợp nghĩa vụ giữ; cần kiểm soát quyền, vòng đời và xử lý khi restore theo chính sách đã được phê duyệt.

### 8.5. Kiểm thử và phát triển

Dữ liệu cá nhân vẫn là dữ liệu cá nhân nếu được chép sang môi trường test. Đổi tên bảng, chạy trong mạng nội bộ hoặc che vài chữ số không tự làm dữ liệu ẩn danh.

Ưu tiên:

- Dùng **synthetic data** tạo ra riêng cho test, bao gồm trường hợp biên mong muốn.
- Chỉ dùng tập có biến đổi khi đã đánh giá khả năng nhận diện lại và được phép sử dụng.
- Tách tài khoản và quyền giữa production và staging.
- Giới hạn thời gian giữ fixture, backup test và log test.
- Kiểm tra công cụ bên ngoài dùng cho kiểm thử hoặc quan sát không nhận thêm dữ liệu không cần thiết.

## 9. Retention, cập nhật và xóa personal data

Việc một trường được phân loại personal data không tự cho biết phải giữ nó **bao nhiêu ngày**. Retention phải dựa trên mục đích, nghĩa vụ lưu giữ, yêu cầu khôi phục, chính sách và các điều kiện pháp lý thực sự áp dụng.

Một quy tắc vòng đời có thể xác định:

| Trường | Ý nghĩa |
|---|---|
| `asset_id` | Tài sản/kho lưu giữ dữ liệu |
| `purpose_id` | Mục đích hoặc nhóm mục đích hợp lệ của việc giữ |
| `retention_trigger` | Sự kiện bắt đầu tính thời hạn: đơn hoàn tất, tài khoản đóng... |
| `retention_period` | Khoảng thời gian đã được phê duyệt |
| `exceptions` | Trường hợp giữ theo nghĩa vụ hoặc lý do đã đánh giá |
| `deletion_path` | Job xóa, hết hạn object, invalidation cache, xử lý downstream |
| `verification` | Bằng chứng job và cách theo dõi lỗi/exceptions |
| `owner` | Người chịu trách nhiệm quyết định và kiểm tra kết quả |

### 9.1. Dòng xử lý yêu cầu xóa

```mermaid
flowchart TD
    R[Yêu cầu hoặc sự kiện hết hạn] --> V[Xác minh phạm vi, điều kiện, ngoại lệ]
    V --> I[Tra inventory, lineage và data map]
    I --> D[(Dữ liệu nguồn)]
    I --> C[(Cache / Search)]
    I --> Q[(Queue / Export / BI)]
    I --> P[Đối tác nhận dữ liệu]
    I --> B[(Backup / Archive)]
    D --> E[Đối chiếu kết quả]
    C --> E
    Q --> E
    P --> E
    B --> E
    E --> F[Ghi bằng chứng tối thiểu và theo dõi tồn đọng]
```

Đây là sơ đồ quản trị, **không ngụ ý mọi nhánh phải xóa ngay cùng lúc**. Trước tiên phải xác minh yêu cầu và điều kiện xử lý. Các nơi nhận có thể có nghĩa vụ, giới hạn kỹ thuật hoặc thỏa thuận riêng. Với nơi không thể xử lý ngay, phải có owner, thời hạn, biện pháp hạn chế và trạng thái tồn đọng.

Bằng chứng nên lưu mã yêu cầu, tài sản, thời điểm, kết quả và ngoại lệ; tránh tạo bản sao dữ liệu cá nhân mới trong log xóa.

## 10. Gắn nhãn personal data trong inventory và quy trình triển khai

Một chính sách có thể định nghĩa nhãn ở cấp field rồi suy ra yêu cầu cho dataset/bản xuất. Nhưng việc xác định loại dữ liệu cá nhân thường cần phối hợp **discovery tự động và xác minh nghiệp vụ**.

### 10.1. Phát hiện theo schema và ngữ cảnh

Tên trường `email`, `phone`, `date_of_birth` là chỉ dấu hữu ích nhưng không hoàn toàn đáng tin. Trường `payload`, `comment` hoặc `metadata` có thể chứa thông tin cá nhân dù tên không gợi ý.

Các bước thực tế:

1. **Phát hiện:** rà soát schema, API contract, event schema, kho lưu, hệ thống logging và inventory hiện có.
2. **Nhận diện dữ liệu:** phân biệt định danh trực tiếp, gián tiếp, hành vi, suy luận, dữ liệu tự do và khả năng liên kết.
3. **Xác định mục đích:** mỗi trường được dùng cho hoạt động nào, ai là owner?
4. **Gắn nhãn và kiểm soát:** xét rủi ro, tác động, điều kiện xử lý; dùng chính sách phân loại của tổ chức.
5. **Xác minh:** người phụ trách kiểm tra nhãn và nội dung thực trong phạm vi được phép.
6. **Duy trì:** rà soát khi thêm trường, consumer, export, đối tác, dữ liệu tổng hợp hoặc môi trường mới.

Công cụ DLP hoặc phát hiện bằng regex có thể có **false positive và false negative**. Chuỗi số giống điện thoại có thể là mã đơn; một đoạn văn không có mẫu cố định vẫn có thể tiết lộ thông tin riêng tư. Việc lấy mẫu để xác minh cũng phải tuân theo quyền, mục đích và giới hạn truy cập.

### 10.2. Chính sách quản lý theo bản sao và nơi nhận

Một field được gắn nhãn ở database không bảo đảm nhãn đã đi theo dữ liệu qua queue, file CSV hoặc bên thứ ba. Cần liên kết `asset_id` và `flow_id`, xác định mapping và bản sao; khi chuyển sang hệ thống nhận, phải giữ được thông tin về mức bảo vệ và các nghĩa vụ áp dụng.

Nếu một bản export chứa nhiều nhóm dữ liệu, hãy **đánh giá lại toàn bộ tập hợp**. Không chỉ lấy nhãn của trường ít nhạy cảm nhất. Tương tự, việc sao chép dữ liệu đã pseudonymize vẫn cần xét khả năng liên kết với bảng ánh xạ hoặc các nguồn khác ở bên nhận.

### 10.3. Quy tắc kỹ thuật minh họa

Bảng sau là yêu cầu thiết kế mẫu để chuyển kết quả phân loại thành kiểm soát:

| Tình huống | Quyết định kỹ thuật cần kiểm tra | Bằng chứng thích hợp |
|---|---|---|
| API hỗ trợ chỉ cần trạng thái đơn | DTO chỉ chứa trạng thái/mã đơn; không trả liên hệ khi chưa cần | Contract test trên response |
| Nhân viên cần xem số điện thoại khi liên hệ giao | Quyền theo vai trò, đơn và mục đích; mặc định masking | Access control test và kiểm tra UI/API |
| Event cho service phân tích | Không đưa dữ liệu trực tiếp định danh nếu chỉ cần thống kê | Event schema và test payload |
| Log checkout có đường lỗi | Không ghi nguyên request và token | Test log normal/error/retry |
| CSV xuất nhà vận chuyển | Chỉ những đơn đang giao và trường cần thiết; có giới hạn tải | Đánh giá bộ trường, quyền và TTL xuất |
| Sao chép dữ liệu sang staging | Dùng synthetic data hoặc biến đổi được phê duyệt | Kết quả kiểm tra fixture và thời hạn |
| Xóa hồ sơ hết hạn | Xử lý nguồn và các bản sao theo chính sách | Report xóa, kết quả downstream, trạng thái ngoại lệ |

## 11. Ví dụ xuyên suốt: thông tin khách hàng trong hệ thống bán hàng

Giả sử bảng hồ sơ có trường:

```text
customer_id | display_name | phone | email | delivery_address | birth_date
```

Ứng dụng phục vụ bốn hoạt động: giao hàng, gửi biên nhận, hỗ trợ khách hàng và phân tích số đơn theo vùng. Một cách đánh giá được minh họa như sau:

| Mục đích | Dữ liệu tối thiểu cần xét | Đường nhận hoặc xử lý | Điều phải hạn chế |
|---|---|---|---|
| Giao hàng | Mã đơn, tên người nhận, số liên hệ, địa chỉ | Shipping service/đối tác | Không truyền ngày sinh, email quảng cáo hay lịch sử duyệt |
| Gửi biên nhận | Email nhận, mã đơn và chi tiết giao dịch cần thể hiện | Receipt service/email provider | Không dùng mặc nhiên email giao dịch cho mục đích tiếp thị |
| Hỗ trợ yêu cầu đơn | Mã đơn, trạng thái; liên hệ chỉ khi quy trình yêu cầu | Support UI/API | Che mặc định các trường không cần hiển thị đầy đủ |
| Thống kê theo vùng | Số đơn, thời gian, vùng ở mức phù hợp | Aggregation job/BI | Không giữ hồ sơ định danh nếu báo cáo không cần |

Nếu `birth_date` được đưa vào bảng chỉ “để sau này dùng”, nhóm thiết kế cần đặt lại câu hỏi về mục đích và sự cần thiết. Việc một trường đã được thu thập cho hoạt động khác không tạo ra quyền sử dụng vô hạn.

### 11.1. Minh họa xử lý sự cố

Sau một bản release, ứng dụng bắt đầu ghi toàn bộ `shipping_request` vào log lỗi. Nhóm vận hành cần:

1. **Ngăn phát sinh thêm:** sửa nơi ghi log và cấu hình redaction ở nguồn.
2. **Khoanh vùng:** xác định collector, nhà cung cấp, bản sao log, người có quyền, thời hạn.
3. **Đánh giá:** nhận diện nhóm dữ liệu cá nhân và mức độ ảnh hưởng theo chính sách, xem có nghĩa vụ xử lý sự cố nào áp dụng.
4. **Xử lý dữ liệu đã ghi:** theo phạm vi quyền và retention, hạn chế truy cập, loại dữ liệu không cần thiết khi được phép.
5. **Xác minh:** kiểm tra log ở cả luồng bình thường và đường lỗi; lưu bằng chứng mức metadata.
6. **Cập nhật:** inventory, data map, tiêu chí review và hướng dẫn code để tránh tái diễn.

Xóa một dòng log mẫu **không chứng minh** toàn bộ kho log và bản sao đã được xử lý; phạm vi xác minh phải được mô tả trung thực.

## 12. Sai lầm thường gặp

| Nhận định hoặc cách làm sai | Rủi ro | Cách tiếp cận phù hợp hơn |
|---|---|---|
| “Không có tên thì không phải personal data.” | Bỏ sót mã có thể ánh xạ, IP, cookie và dữ liệu hành vi | Xét khả năng liên kết trực tiếp/gián tiếp và bối cảnh |
| “Đã hash email thì đã ẩn danh.” | Giá trị hash có thể bị đối chiếu, liên kết hoặc dò với tập ứng viên | Đánh giá pseudonymization, khả năng tái nhận diện và quyền |
| “Dữ liệu công khai không còn là personal data.” | Sử dụng vượt mục đích, thiếu kiểm soát với dữ liệu liên quan cá nhân | Tách tính công khai khỏi bản chất dữ liệu và điều kiện xử lý |
| “Mọi personal data đều có cùng nhãn cao nhất.” | Không phản ánh tác động, mục đích và yêu cầu phù hợp từng dữ liệu | Dùng tiêu chí phân loại theo chính sách, có mức nền và ngoại lệ rõ |
| “Email công việc và lịch sử nhân viên là dữ liệu doanh nghiệp nên không liên quan cá nhân.” | Bỏ sót dữ liệu mô tả một nhân viên có thể xác định | Đánh giá người được mô tả và khả năng nhận diện |
| “Mã hóa đã bảo vệ xong.” | Người có khóa/quyền vẫn có thể đọc hoặc xuất sai mục đích | Kết hợp phân quyền, minimization, auditing và retention |
| “Masking ở màn hình là đủ.” | API, cache, export hoặc log vẫn chứa dữ liệu đầy đủ | Kiểm tra mọi điểm dữ liệu tồn tại và được truyền |
| “Staging trong mạng nội bộ nên dùng production dump thoải mái.” | Tạo bản sao nhạy cảm ở môi trường quyền rộng | Ưu tiên synthetic data, phê duyệt ngoại lệ và giới hạn thời gian |
| “TTL cache xóa luôn mọi bản sao.” | Backup cache, queue, export hoặc bên thứ ba vẫn giữ | Dùng inventory/lineage và quy trình xóa theo từng nơi |
| “Đã phân loại một lần là xong.” | Trường mới, dữ liệu kết hợp và bên nhận làm thay đổi rủi ro | Review theo sự kiện thay đổi và đối chiếu định kỳ |
| “Giữ nhiều dữ liệu phòng khi cần.” | Tăng phạm vi lộ, chi phí, khó quản lý vòng đời | Gắn từng trường với mục đích, thời hạn và người chịu trách nhiệm |

## 13. Bài thực hành: phân loại dữ liệu cho tính năng giao hàng

**Tình huống:** Một hệ thống nhận đơn hàng gồm `customer_id`, tên người nhận, số điện thoại, địa chỉ, mã đơn, ngày sinh, tọa độ giao hàng chính xác và ghi chú tự do. Đơn được xử lý qua Order API, database, queue, worker, đối tác vận chuyển, kho BI, application log, backup và staging.

### 13.1. Yêu cầu

1. Phân biệt những trường nào là **định danh trực tiếp**, **định danh gián tiếp**, dữ liệu cá nhân có độ nhạy cao tùy ngữ cảnh và dữ liệu không đủ để kết luận khi đứng riêng.
2. Lập bảng `asset_id`/`flow_id` để kiểm kê dữ liệu cá nhân tại database, queue, đối tác, log, BI, backup và staging; đánh dấu nơi chưa biết phạm vi dữ liệu.
3. Viết purpose statement cho việc giao hàng. Đề xuất bộ trường tối thiểu cho API gửi đối tác.
4. Đánh giá việc phát sinh file CSV toàn bộ đơn để đối tác “tham khảo”; chỉ ra thông tin nào có thể loại hoặc thay bằng truy vấn theo nhu cầu.
5. Đề xuất các kiểm soát: phân quyền theo đơn, masking tại giao diện, redaction log, TTL phù hợp, giới hạn bản sao và kiểm thử với synthetic data.
6. Mô tả cách xử lý khi khách đổi địa chỉ hoặc khi dữ liệu đến hạn/xác nhận yêu cầu xóa hợp lệ, gồm cache, queue, export, backup và đối tác.
7. Nêu ba **bằng chứng kiểm tra** giúp chứng minh thiết kế đã áp dụng các kiểm soát tương ứng.

### 13.2. Gợi ý lời giải

| Trường/tài sản | Đánh giá ban đầu | Hành động gợi ý |
|---|---|---|
| `customer_id` | Định danh gián tiếp nếu có mapping tới người | Giới hạn người có bảng đối chiếu và phạm vi sử dụng |
| Tên, điện thoại, địa chỉ | Liên quan trực tiếp người nhận; mức bảo vệ theo chính sách | Chỉ gửi cho đơn đang giao, hạn chế log và bản xuất |
| `birth_date` | Personal data, có thể nhạy cảm hơn theo ngữ cảnh | Không chuyển cho đối tác giao hàng nếu không có mục đích cụ thể |
| GPS chính xác | Có thể liên quan tới cá nhân và hành vi di chuyển | Chỉ thu nếu thực sự cần, đánh giá độ chính xác và thời gian giữ |
| `order_id` | Có thể liên kết với người trong hệ thống | Không công khai cùng dữ liệu ánh xạ hoặc chi tiết giao dịch |
| `free_text_notes` | Không thể kết luận chỉ từ tên cột; có thể chứa dữ liệu nhạy cảm | Hạn chế nhập, rà soát nội dung theo quyền và tránh gửi tự do |
| Log request | Có thể chứa personal data do serialization | Không ghi raw request; test cả đường lỗi và retry |
| BI dataset | Không mặc nhiên cần dữ liệu nhận diện | Tổng hợp theo thời gian/vùng, kiểm tra rủi ro liên kết |
| Staging copy | Nếu chép production thì có thể vẫn là personal data | Dùng synthetic data hoặc biến đổi được phê duyệt |
| Backup | Thường chứa toàn bộ bản ghi ở thời điểm backup | Giữ theo mục tiêu khôi phục, kiểm soát quyền, retention và xử lý restore |

Một purpose statement mẫu:

> “Sử dụng thông tin người nhận và đơn đang cần giao để điều phối vận chuyển, liên hệ khi giao và xác nhận tình trạng đơn hàng.”

Với mục đích này, một API giao hàng có thể dùng mã vận đơn, tên, số liên hệ và địa chỉ trong phạm vi đơn. Nhu cầu gửi GPS chính xác, ngày sinh hoặc ghi chú nguyên văn cần được đánh giá riêng; không mặc nhiên lấy theo object nguồn.

### 13.3. Tiêu chí tự kiểm tra

Một bài làm có chất lượng cần nêu được **lý do một trường liên quan tới cá nhân**, **khả năng liên kết**, **ngữ cảnh đánh giá nhãn**, **mục đích cụ thể**, **nơi dữ liệu đi qua**, **đầu mối trách nhiệm**, **quy tắc lưu/xóa** và **bằng chứng vận hành**. Không tự gán một mức nhạy cảm hoặc thời hạn pháp lý cố định cho mọi dữ liệu cá nhân.

## 14. Checklist áp dụng personal data trong hệ thống

- [ ] Đã đánh giá cả định danh trực tiếp, gián tiếp, dữ liệu suy luận và khả năng liên kết qua tập khác.
- [ ] Đã phân biệt personal data, sensitive personal data và nhãn classification nội bộ.
- [ ] Đã có purpose statement, owner và điều kiện xử lý cần được xác minh theo quy định áp dụng.
- [ ] Đã xác định trường và phạm vi bản ghi tối thiểu cho từng chức năng/consumer.
- [ ] Đã kiểm kê database, API, cache, queue, log, export, analytics, backup, test và đối tác.
- [ ] Đã áp dụng nhãn và kiểm soát phù hợp theo mức rủi ro, chú ý dữ liệu kết hợp.
- [ ] Đã thiết kế quyền theo vai trò/đối tượng/mục đích và masking ở điểm hiển thị phù hợp.
- [ ] Không ghi nguyên payload, thông tin liên hệ hoặc token vào log nếu không thực sự cần và được kiểm soát.
- [ ] Có quy tắc retention, xóa/hết hạn và cách xử lý bản sao, backup, đối tác khi áp dụng.
- [ ] Đã đánh giá pseudonymization, aggregation hoặc anonymization thay vì tự tuyên bố dữ liệu vô danh.
- [ ] Môi trường test ưu tiên dữ liệu tổng hợp; ngoại lệ có owner, kiểm soát và thời hạn rõ.
- [ ] Có kiểm tra lại khi thay đổi trường, mục đích, bên nhận, hệ thống hoặc chính sách.

**Ghi nhớ:** Personal data được nhận diện theo **mối liên hệ với cá nhân có thể xác định**, không chỉ theo tên trường hoặc mức độ bí mật. Phân loại đúng phải xét ngữ cảnh, khả năng kết hợp và tác động; quản trị đúng cần nối nhãn đó với **mục đích xử lý, dữ liệu tối thiểu, quyền chia sẻ, masking, retention, xóa và kiểm soát mọi bản sao** trong vòng đời.

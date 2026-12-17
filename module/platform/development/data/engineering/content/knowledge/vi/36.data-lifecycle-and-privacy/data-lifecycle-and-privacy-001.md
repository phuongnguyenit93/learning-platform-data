# Phân loại dữ liệu cá nhân và xác định mục đích sử dụng

Trong một lakehouse, dữ liệu khách hàng có thể đi từ ứng dụng vào luồng sự kiện, được chuẩn hóa bởi Spark, biến đổi thành các mô hình dbt và tiếp tục xuất hiện trên dashboard, API, notebook hoặc tệp chia sẻ. Một trường **email** được thu thập để gửi xác nhận đơn hàng không mặc nhiên được phép đưa vào danh sách tiếp thị. Tương tự, việc thay tên khách hàng bằng mã định danh không tự động làm dữ liệu trở thành vô danh nếu mã đó vẫn kết nối được với hồ sơ gốc.

Để thiết kế hệ thống vừa hữu ích vừa tôn trọng riêng tư, data engineer cần trả lời hai câu hỏi trước khi triển khai pipeline: **“Dữ liệu này có thể liên quan đến cá nhân nào?”** và **“Dữ liệu này được xử lý cho mục đích cụ thể nào, theo những điều kiện nào?”**. Câu trả lời phải trở thành metadata và quy tắc vận hành có thể kiểm tra xuyên suốt vòng đời dữ liệu.

Bài học thuộc chương **Vòng đời và riêng tư** trong module **DATA_ENGINEERING**. Nội dung gắn với thiết kế kho dữ liệu/lakehouse, thu thập và biến đổi batch/streaming, điều phối tác vụ, kiểm tra chất lượng, lineage và DataOps với dbt, Spark cùng các công cụ liên quan.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Nhận diện dữ liệu cá nhân trực tiếp, gián tiếp, dữ liệu cần bảo vệ đặc biệt và dữ liệu suy luận từ hành vi.
2. Phân biệt **mức độ nhạy cảm**, **khả năng nhận diện**, **mục đích xử lý**, **căn cứ/điều kiện cho phép xử lý** và **thời hạn lưu giữ**.
3. Lập bản đồ **trường dữ liệu → mục đích → consumer → kiểm soát → thời hạn** trong một pipeline.
4. Thiết kế metadata và policy phù hợp để hạn chế sử dụng ngoài mục đích, hạn chế thu thập thừa và kiểm tra việc chia sẻ dữ liệu.
5. Đề xuất cách thực thi tại ingestion, silver/gold, warehouse, BI và kênh export; xử lý thay đổi mục đích, thu hồi lựa chọn và yêu cầu của chủ thể dữ liệu trong phạm vi áp dụng.
6. Kiểm thử các luồng được phép và bị từ chối, theo dõi bằng chứng để phục vụ kiểm toán và DataOps.

## 2. Dữ liệu cá nhân là gì trong hệ thống dữ liệu?

Về mặt kỹ thuật, một giá trị nên được đánh giá như **dữ liệu cá nhân** khi nó liên quan đến một người đã được nhận diện hoặc **có thể nhận diện** bằng những phương tiện và bối cảnh liên quan. Không chỉ trường tên hoặc số giấy tờ mới đáng chú ý; một số trường trở nên có khả năng nhận diện khi liên kết với dữ liệu khác.

### 2.1. Nhóm dữ liệu cần phân loại

| Nhóm | Ví dụ trong nền tảng dữ liệu | Điểm cần kiểm tra |
| --- | --- | --- |
| **Định danh trực tiếp** | Họ tên, email cá nhân, số điện thoại, số giấy tờ | Có thể chỉ tới cá nhân theo ngữ cảnh sử dụng |
| **Định danh gián tiếp** | Customer ID, device ID, cookie ID, địa chỉ IP, mã giao dịch có thể tra cứu | Có bảng ánh xạ hoặc nguồn bổ trợ để nhận diện không? |
| **Thuộc tính, hành vi** | Lịch sử đơn hàng, vị trí, thời điểm di chuyển, lịch sử truy vấn | Tổ hợp thuộc tính có tạo dấu vết riêng của một người không? |
| **Dữ liệu suy luận** | Điểm dự đoán rời bỏ, phân nhóm chi tiêu, hồ sơ sở thích | Suy luận gắn với một người vẫn có thể là dữ liệu cá nhân |
| **Thông tin có độ nhạy cao** | Hồ sơ sức khỏe, số định danh theo luật áp dụng, sinh trắc học dùng để nhận dạng, thông tin tài chính chi tiết | Có nghĩa vụ bảo vệ riêng, mức tác động cao hơn hoặc điều kiện xử lý đặc thù không? |
| **Nội dung tự do** | Ghi chú hỗ trợ, tài liệu đính kèm, log, ảnh, bản ghi âm, free-text | Người dùng có thể nhập bất kỳ dữ liệu cá nhân nào ngoài schema |
| **Đầu ra dẫn xuất** | Tập đặc trưng ML, embedding, bảng tổng hợp theo nhóm rất nhỏ | Có thể liên kết, suy luận hoặc tái nhận diện không? |

**Phân loại theo tên cột là chưa đủ.** Ví dụ, **customer_id** có thể chỉ là khóa số nguyên trong một bảng, nhưng khi kết hợp với **customer_profile** sẽ kết nối tới email, địa chỉ và lịch sử mua hàng. Dù bảng giao dịch không chứa tên, các bản ghi vẫn có thể liên quan đến cá nhân có thể nhận diện.

### 2.2. Mức nhạy cảm và loại dữ liệu là hai chiều khác nhau

Một taxonomy nội bộ minh họa có thể dùng **Public, Internal, Confidential, Restricted** để mô tả mức độ bảo vệ; đồng thời gắn nhãn loại như **pii.contact**, **pii.identifier**, **pii.location**, **pii.behavior**, **pii.health**, **pii.financial**, **credentials**. Các mức và nhãn này là **quy ước kỹ thuật ví dụ**, không phải thuật ngữ pháp lý chung cho mọi quốc gia.

| Tài sản/trường | Loại dữ liệu đề xuất | Mức bảo vệ minh họa |
| --- | --- | --- |
| **customers.email** | pii.contact | Confidential |
| **customers.national_id** | pii.government_id | Restricted |
| **orders.customer_id** | pii.pseudonymous_identifier | Confidential hoặc Internal có kiểm soát, tùy bối cảnh và khả năng liên kết |
| **locations.device_position** | pii.location | Restricted trong tình huống theo dõi vị trí chi tiết |
| **support.free_text** | pii.possible_unstructured | Giới hạn nghiêm ngặt cho đến khi quét/xác minh |
| **report.total_sales_daily** | aggregate.possibly_non_personal | Chỉ xem xét giảm mức sau đánh giá kích thước nhóm và khả năng suy luận |

Việc một bảng là **Internal** không có nghĩa cá nhân không thể nhận diện từ nó. Ngược lại, một tài sản được gắn **Restricted** có thể do bí mật kinh doanh dù không chứa dữ liệu cá nhân. Do đó cần lưu rõ cả **is_personal_data**, **data_categories**, **classification** và **reidentification_risk** khi hệ thống hỗ trợ.

### 2.3. Pseudonymization khác anonymization

- **Pseudonymization (giả danh):** thay email bằng token hoặc customer key, lưu bảng ánh xạ ở nơi riêng. Khả năng liên kết hoặc khôi phục danh tính có thể vẫn tồn tại. Trong nhiều bối cảnh, dữ liệu giả danh vẫn là dữ liệu cá nhân.
- **Anonymization (ẩn danh có đánh giá):** xử lý để cá nhân không còn có thể được nhận diện bằng các phương tiện có thể được sử dụng một cách hợp lý theo bối cảnh đánh giá. Cần xem xét kết hợp dữ liệu, dữ liệu bên ngoài, nhóm nhỏ và thay đổi công nghệ theo thời gian.
- **Masking (che khi hiển thị):** có thể chỉ thay cách người dùng nhìn thấy giá trị, còn dữ liệu gốc vẫn tồn tại và cần bảo vệ.
- **Encryption (mã hóa):** bảo vệ khi lưu/truyền và kiểm soát khóa, nhưng người có quyền giải mã vẫn có thể truy cập dữ liệu cá nhân.

Ví dụ, băm email bằng thuật toán ổn định, không có khóa và không có biện pháp chống dò không mặc nhiên làm dữ liệu vô danh: các email phổ biến có thể bị dò đoán, và cùng một giá trị băm cho phép nối dữ liệu từ nhiều nguồn.

## 3. Xác định mục đích sử dụng: hỏi điều gì trước khi ingest?

**Mục đích xử lý (processing purpose)** mô tả kết quả nghiệp vụ cụ thể mà tổ chức muốn đạt được khi thu thập, lưu, đọc, biến đổi hoặc chia sẻ dữ liệu. Một mô tả “để phân tích”, “để cải thiện sản phẩm” hoặc “để vận hành” thường quá rộng để quyết định consumer nào thực sự được dùng những trường nào.

Mục đích tốt nên:

1. **Rõ ràng:** nêu hoạt động và kết quả cần đạt, chẳng hạn “gửi biên nhận cho đơn hàng vừa hoàn tất”.
2. **Xác định trước hoặc được ghi nhận hợp lệ:** có người chịu trách nhiệm và phạm vi dữ liệu.
3. **Có giới hạn:** biết dữ liệu nào cần thiết, consumer nào được dùng, hành động nào được phép, điều kiện nào đi kèm.
4. **Có thể kiểm chứng:** có metadata, policy, access log và tiêu chí để phát hiện sử dụng sai mục đích.
5. **Có vòng đời:** thời điểm bắt đầu, điều kiện dừng và quy tắc lưu giữ/xóa dữ liệu.

### 3.1. Ví dụ phân tách ba mục đích

| Purpose ID | Mục đích cụ thể | Trường có thể cần | Consumer | Điều kiện cần được xác nhận |
| --- | --- | --- | --- | --- |
| **fulfill_order** | Giao hàng và gửi xác nhận đơn đã đặt | order_id, địa chỉ giao, liên hệ cần thiết, trạng thái | order-service, delivery-service | Quan hệ với giao dịch, quyền/điều kiện xử lý được xác nhận |
| **customer_support_case** | Trả lời một yêu cầu hỗ trợ có mã ca | customer_id, email liên hệ, đơn hàng liên quan, ghi chú giới hạn | support-service, nhân viên được phân công | Có ca hợp lệ, chỉ truy cập hồ sơ liên quan, có ghi nhận truy cập |
| **marketing_opt_in** | Gửi ưu đãi cá nhân hóa theo đăng ký hợp lệ | Email hoặc kênh liên lạc đã đăng ký, tùy chọn nhận tin | marketing-platform | Kiểm tra lựa chọn hiện hành và điều kiện pháp lý/chính sách trước khi gửi |
| **sales_trend_reporting** | Phân tích xu hướng doanh thu theo ngày | thời điểm, doanh thu, số lượng đơn; định danh chỉ khi cần cho phép tính | analytics warehouse, BI | Tối thiểu hóa định danh, chống suy luận từ nhóm quá nhỏ |

Đây là **ví dụ thiết kế**. Việc một mục đích có được pháp luật cho phép hoặc cần đồng ý/giải trình riêng phụ thuộc **loại dữ liệu, hoạt động thực tế, chủ thể, nơi áp dụng luật và nghĩa vụ cụ thể**; kỹ sư phải dùng chính sách đã được bộ phận có thẩm quyền của tổ chức phê duyệt.

Không biến mục đích thành vai trò. Một nhân viên phân tích có quyền vào warehouse chưa chắc có quyền dùng email để tiếp thị; và một dịch vụ gửi email cần xác minh purpose/authorization riêng cho từng luồng, không chỉ dựa vào service account.

### 3.2. Mục đích, căn cứ xử lý và quyền lựa chọn không đồng nhất

**Mục đích** trả lời: “Dùng dữ liệu để làm gì?”.

**Căn cứ hoặc điều kiện xử lý** trả lời: “Vì sao hoạt động đó được phép trong phạm vi áp dụng?”. Tùy khung pháp lý có thể có những căn cứ khác nhau và yêu cầu khác nhau, chẳng hạn đồng ý hợp lệ hoặc điều kiện liên quan đến hợp đồng, nghĩa vụ luật định, lợi ích được luật cho phép. Không giả định **mọi hoạt động đều cần consent**, cũng không giả định có một “căn cứ” tự khai là đủ.

**Lựa chọn/trạng thái của cá nhân** (ví dụ, đăng ký/thu hồi nhận tin) là tín hiệu phải được kiểm tra khi hoạt động phụ thuộc vào tín hiệu ấy. Một hành động thu hồi có thể khiến một mục đích phải dừng nhưng không mặc nhiên xóa dữ liệu đang cần giữ cho một mục đích khác được phép.

**Thời hạn lưu giữ** trả lời: “Được giữ dữ liệu đến khi nào?”. Thời hạn này có thể khác giữa mục đích giao dịch, hỗ trợ và tiếp thị, và cần xét nghĩa vụ giữ hồ sơ, quy trình xử lý yêu cầu và ngoại lệ hợp lệ.

Những chiều này nên được lưu riêng, vì cùng **email** có thể xuất hiện trong nhiều mục đích với điều kiện khác nhau.

### 3.3. Tái sử dụng dữ liệu: từ “đã có” sang “có được dùng”

Một data engineer dễ nghĩ: dữ liệu đã nằm trong lakehouse thì mọi nhóm có quyền đọc bảng đều có thể phân tích. Thực tế, **khả năng kỹ thuật để đọc** không chứng minh **quyền sử dụng cho mục đích mới**.

Trước khi cho phép reuse, cần hỏi:

- Mục đích mới có được bao phủ bởi thông tin đã cung cấp và các điều kiện xử lý đã xác nhận không?
- Nó có tương thích với mục đích ban đầu theo quy tắc hiện hành không, hay cần quy trình đánh giá/phê duyệt mới?
- Consumer có cần dữ liệu định danh hay chỉ cần số liệu tổng hợp?
- Có trường nhạy cảm hoặc dữ liệu của nhóm chủ thể cần điều kiện đặc thù không?
- Có chuyển cho bên thứ ba, sang vùng địa lý khác hoặc đưa vào mô hình AI/ML không?
- Có cần thay đổi retention, phân quyền, tài liệu thông báo và cơ chế xử lý yêu cầu của chủ thể dữ liệu không?

Khi chưa rõ, đánh dấu **pending_privacy_review** và giới hạn quyền xuất bản/sử dụng cho mục đích mới. Không suy ra hợp lệ chỉ từ việc bước ETL chạy thành công.

## 4. Lập bản đồ dữ liệu cá nhân gắn với mục đích

Đầu ra thiết thực của công việc phân loại là một **data-purpose inventory**. Nó nối giá trị nghiệp vụ của dữ liệu với những kiểm soát cần áp dụng trong hệ thống.

| Thuộc tính metadata | Câu hỏi | Ví dụ minh họa |
| --- | --- | --- |
| **asset_id / field_id** | Dữ liệu nằm ở đâu? | lakehouse.silver.customer_profile.email |
| **personal_data_categories** | Liên quan cá nhân theo cách nào? | pii.contact |
| **classification** | Cần bảo vệ ở mức nào? | Confidential |
| **subject_type** | Dữ liệu của ai? | customer |
| **source / collection_context** | Thu ở tương tác nào? | checkout contact form |
| **purpose_id** | Dùng để làm gì? | fulfill_order |
| **lawful_condition_ref** | Điều kiện cho phép đã được đánh giá ở đâu? | privacy-policy-registry/order-v3 |
| **allowed_consumers / actions** | Ai được đọc/biến đổi/xuất? | order-service / transactional-message |
| **minimum_fields** | Cần giữ trường nào cho mục đích? | order_id, email, delivery_status |
| **retention_policy_ref** | Khi nào xét xóa/ẩn danh? | order-contact-retention-v2 |
| **owner / steward** | Ai phê duyệt và rà soát? | orders-domain / privacy-steward |
| **lineage / derivatives** | Dữ liệu đã đi tới đâu? | bronze → silver → outbound notifications |
| **review_status / version** | Còn hiệu lực không? | approved / policy-v3 |

Không đưa căn cứ pháp lý, ngày lưu giữ hay ngoại lệ vào metadata bằng một chuỗi do kỹ sư đoán. Nên tham chiếu đến **registry/quyết định đã được phê duyệt**, có ngày hiệu lực, phạm vi và người chịu trách nhiệm.

### 4.1. Ví dụ registry mục đích và nhãn dữ liệu

Mẫu YAML sau là **mô hình minh họa độc lập nhà cung cấp**, không phải cấu hình áp dụng trực tiếp vào một sản phẩm catalog:

~~~yaml
purposes:
  fulfill_order:
    owner: orders-domain
    description: "Hoàn tất đơn và gửi xác nhận giao dịch"
    condition_ref: privacy-approval/order-service-v3
    retention_ref: retention/order-contact-v2
    permitted_consumers: [order-service, transactional-mailer]
    status: approved
  marketing_opt_in:
    owner: marketing-domain
    description: "Gửi ưu đãi theo lựa chọn nhận tin hợp lệ"
    condition_ref: privacy-approval/marketing-v2
    retention_ref: retention/marketing-contact-v2
    permitted_consumers: [marketing-platform]
    requires_active_preference: true
    status: approved

assets:
  lakehouse.silver.customer_profile:
    owner: customer-domain
    subject_type: customer
    contains_personal_data: true
    columns:
      email:
        categories: [pii.contact]
        classification: Confidential
        purposes: [fulfill_order, marketing_opt_in]
        controls: [purpose_check, column_access_control, audit]
      customer_id:
        categories: [pii.pseudonymous_identifier]
        classification: Confidential
        purposes: [fulfill_order]
        controls: [least_privilege, audit]
      support_notes:
        categories: [pii.possible_unstructured]
        classification: Restricted
        purposes: []
        review_status: pending_privacy_review
        controls: [deny_default, prevent_export]
~~~

**Hai lưu ý quan trọng:** một cột được khai báo có thể phục vụ nhiều mục đích **không có nghĩa mọi bản ghi đều được phép dùng cho tất cả mục đích**; cần kiểm tra quyền/trạng thái ở cấp chủ thể hoặc bản ghi nếu chính sách yêu cầu. Ngoài ra, metadata này chỉ mang tính mô tả cho tới khi công cụ truy vấn và kênh xuất dữ liệu thực sự thi hành chính sách.

### 4.2. Thiết kế định danh purpose

Nên dùng **purpose_id ổn định** cho hệ thống (ví dụ **fulfill_order**, **marketing_opt_in**) và giữ mô tả dễ hiểu với người nghiệp vụ. Khi ý nghĩa mục đích thay đổi đáng kể, cần quy trình version và đánh giá lại quyền đã cấp.

Tránh giá trị mơ hồ như **general_analytics** không có ranh giới. Cũng tránh quá nhiều purpose trùng nhau nhưng không có chính sách phân biệt. Mỗi purpose nên có **người sở hữu**, **phạm vi dữ liệu**, **consumer**, **điều kiện**, **retention**, **ngày hiệu lực** và **cách rà soát**.

## 5. Quy trình phân loại và xác định mục đích từng bước

### Bước 1 — Kiểm kê dữ liệu và các bản sao

Lập inventory của database, topic, landing bucket, bronze/silver/gold, view BI, ML feature, notebook, API, cache, file export, backup và log. Phân biệt **dữ liệu cấu trúc** với **free-text**, tài sản gốc với tài sản dẫn xuất và bảng chính thức với bản sao ngoài pipeline.

Xác định **nguồn nhập**, **hành trình qua lineage**, **consumer hiện tại** và **những người có thể truy cập thực tế**. Danh sách tài sản chưa đủ: cần chỉ ra đường từ dữ liệu tới hành động sử dụng.

### Bước 2 — Phát hiện và xác nhận dữ liệu cá nhân

Dùng tên trường và schema, mô hình phát hiện, pattern, data profiling có kiểm soát, tài liệu nghiệp vụ và đánh giá của source owner. Với dữ liệu tự do hoặc schema mới, coi kết quả phát hiện là **đề xuất có độ tin cậy**, không phải kết luận cuối cùng.

Không copy payload PII vào log để “làm bằng chứng”. Ghi metadata như **asset, field, detected_category, scan_version, count, review_status, evidence_ref**, với quyền truy cập thích hợp.

### Bước 3 — Gắn mục đích vào luồng thực tế

Phỏng vấn producer và consumer: mỗi trường xuất hiện **vì mục đích gì**, chức năng nào sẽ dùng, dữ liệu có thể được chia sẻ cho ai và đâu là đầu ra bắt buộc. Ghi đầy đủ cả những **mục đích bị cấm** khi đó là yêu cầu quản trị hữu ích, chẳng hạn log truy cập không được tái sử dụng để lập hồ sơ tiếp thị.

### Bước 4 — Xác minh điều kiện xử lý và nguyên tắc tối thiểu

Owner và người phụ trách chính sách/riêng tư xác nhận mục đích, điều kiện xử lý, thông báo/lựa chọn cần thiết, quyền của chủ thể và thời hạn lưu giữ. Kỹ sư chuyển quyết định đã được duyệt thành **rule có thể chạy**. Với trường không cần dùng cho một mục đích, loại nó ra khỏi dataset hoặc đầu ra phục vụ mục đích ấy.

### Bước 5 — Thực thi theo điểm truy cập

Thi hành tại ingestion, transformation, serving và export. Ưu tiên chặn **đường truy cập ngoài phạm vi** thay vì chỉ hiển thị nhãn trong catalog. Thêm kiểm tra dựa trên vai trò, mục đích, quan hệ với hồ sơ, chính sách lưu giữ và quyền thực tế của service account.

### Bước 6 — Theo dõi và cập nhật

Khi schema đổi, consumer mới xuất hiện, mục đích thay đổi hoặc người dùng thay đổi lựa chọn, cần đánh giá lại toàn bộ tài sản chịu ảnh hưởng theo lineage. Ghi ngày hiệu lực và kiểm tra các bản sao ngoài tuyến chính, kể cả export đã phát hành.

~~~mermaid
flowchart TD
    A[Phát hiện tài sản và dữ liệu cá nhân] --> B[Phân loại và owner xác nhận]
    B --> C[Xác định mục đích và điều kiện xử lý]
    C --> D[Map trường - purpose - consumer - retention]
    D --> E[Triển khai policy tại pipeline và điểm truy cập]
    E --> F[Kiểm thử quyền, mục đích và xuất dữ liệu]
    F --> G[Giám sát, lineage, lịch sử thay đổi]
    G --> H{Thay đổi dữ liệu hoặc mục đích?}
    H -- Có --> B
    H -- Không --> G
~~~

## 6. Kiểm soát mục đích xuyên suốt lakehouse

Trong hệ thống DATA_ENGINEERING, dữ liệu cá nhân thường trải qua nhiều lớp:

~~~text
Ứng dụng / CRM / event / API
    → Ingestion và schema validation
    → Bronze: dữ liệu gần nguồn, truy cập hạn chế
    → Silver: chuẩn hóa, gắn nhãn trường và liên kết chủ thể
    → Gold: data product được thiết kế cho mục đích riêng
    → BI / API / ML / tệp xuất / đối tác
                  ↘ audit và lineage
~~~

### 6.1. Ingestion và bronze

- **Data minimization tại nguồn:** nếu luồng chỉ cần sự kiện tổng hợp, không gửi toàn bộ hồ sơ khách hàng vào warehouse.
- **Schema/privacy gate:** phát hiện trường nhạy cảm mới, kiểm tra contract và chuyển dữ liệu chưa được duyệt vào vùng hạn chế.
- **Access control:** raw payload và log ingestion thường chứa dữ liệu chi tiết nhất; giới hạn quyền của cả người lẫn service principal.
- **Retention:** bronze không phải vùng “giữ mãi để sau dùng”. Thời hạn và trách nhiệm xóa phải được quy định.
- **Event metadata:** giữ source ID, schema version, purpose/collection context khi được xác thực; tránh lưu thông tin lựa chọn vào một cột tùy ý không được kiểm soát.

### 6.2. Silver

Tại silver, chuẩn hóa định danh và phép nối có thể làm tăng khả năng nhận diện. Bảng **customer_id ↔ email** khiến nhiều giao dịch từ bảng khác trở thành dữ liệu liên quan cá nhân nếu kết nối được.

Gắn **lineage cấp cột khi khả thi**, loại bỏ trường không cần, phân vùng theo data product và thiết lập quyền tối thiểu. Khi sinh token, cần giữ bảng ánh xạ/token vault ở vùng được bảo vệ, kiểm soát khóa và người được phép tái liên kết.

### 6.3. Gold và consumer

Không nên cho mỗi nhóm một view trên bảng silver đầy đủ rồi chỉ dựa vào lời hứa không dùng trường ngoài mục đích. Thiết kế các **data product hướng mục đích**:

| Sản phẩm | Dữ liệu đầu ra đề xuất | Kiểm soát |
| --- | --- | --- |
| **order_fulfillment_contact** | Các trường liên hệ tối thiểu của đơn đang xử lý | Quyền theo đơn, thời hạn, truy cập có audit |
| **support_case_view** | Dữ liệu hồ sơ liên quan ca hỗ trợ | Kiểm tra ca được phân công, masking các trường không cần |
| **sales_daily_aggregate** | Ngày, doanh thu, số lượng đơn | Kiểm tra nhóm nhỏ, tổng hợp trước khi xuất BI |
| **marketing_contact_eligible** | Kênh liên hệ cần thiết cho người có trạng thái đủ điều kiện | Xác thực lựa chọn hiện hành tại thời điểm sử dụng, giới hạn export |

**Cấp quyền bằng role chỉ là một lớp**. Một nhân viên hỗ trợ có thể được truy cập email của một khách hàng trong ca được phân công nhưng không được tải toàn bộ danh sách email để sử dụng cho mục đích khác. Cần kiểm tra **purpose, action, subject/context** tại đường truy vấn hoặc gateway đáng tin cậy.

### 6.4. Kiểm soát tại điểm quyết định

~~~mermaid
flowchart LR
    A[Người dùng / service account] --> B[Identity và ngữ cảnh được xác thực]
    B --> C[Policy decision]
    D[Catalog: classification, purpose, retention] --> C
    E[Registry: lựa chọn, điều kiện và quyền] --> C
    C --> F{Cho phép hành động?}
    F -- Có --> G[Query / API / export có ràng buộc]
    F -- Không --> H[Từ chối hoặc che dữ liệu]
    G --> I[Audit theo purpose và asset]
    H --> I
~~~

Tuyên bố purpose từ giao diện ứng dụng **không nên được tin chỉ vì client truyền một chuỗi**. Một ứng dụng hoặc dịch vụ đáng tin cần xác thực ngữ cảnh, tạo thông tin ủy quyền và truyền cho policy engine để đối chiếu với quyền của người dùng và mục đích đã phê duyệt. Đường truy vấn trực tiếp, notebook, BI export và tài khoản dịch vụ phải chịu kiểm soát tương ứng.

Ví dụ SQL **giả mã** minh họa cách một lớp truy cập có thể buộc kiểm tra cả purpose và trạng thái đủ điều kiện:

~~~sql
SELECT
    p.customer_id,
    p.email
FROM secure.customer_profile AS p
WHERE authorized_for_purpose(
        verified_identity(),
        verified_purpose(),
        'marketing_opt_in'
      )
  AND active_contact_preference(p.customer_id, 'marketing_opt_in') = TRUE;
~~~

Hàm **authorized_for_purpose**, **verified_identity**, **verified_purpose** và **active_contact_preference** là **hàm giả định**, không phải hàm SQL có sẵn trong mọi hệ quản trị. Nếu người dùng còn quyền đọc bảng gốc **secure.customer_profile** để né view hoặc query trên, chính sách chưa được bảo vệ đầy đủ. Cần thực thi quyền tại các lớp storage/query/API và kiểm thử đường truy cập vòng.

## 7. Lựa chọn, thu hồi và thay đổi mục đích trong luồng dữ liệu

Một số mục đích phụ thuộc vào trạng thái lựa chọn của cá nhân. Ví dụ **marketing_opt_in** có thể được phép khi có đăng ký hợp lệ và phải dừng theo điều kiện thu hồi áp dụng. Trạng thái đó phải được xác thực bằng dữ liệu có **nguồn đáng tin cậy, phiên bản và dấu thời gian**.

### 7.1. Preference ledger

Một cấu trúc minh họa:

~~~yaml
preference_event:
  subject_ref: "subject-token-72"
  purpose_id: marketing_opt_in
  event_type: revoked
  event_time: "2026-12-16T09:00:00Z"
  recorded_at: "2026-12-16T09:00:03Z"
  source_system: preference-center
  source_event_id: "pref-event-998"
  notice_version: "notice-v5"
  evidence_ref: "restricted://preferences/pref-event-998"
~~~

Mục đích của event không phải sao chép lại toàn bộ nội dung biểu mẫu hoặc dữ liệu liên lạc vào log. **subject_ref** vẫn có thể là dữ liệu cá nhân giả danh nếu còn nối được tới chủ thể, vì vậy ledger cần bảo vệ phù hợp.

Để xác định trạng thái hiện hành, xử lý **thứ tự sự kiện, bản ghi trùng, sự kiện đến muộn và hiệu lực**. Không dùng quy tắc “event đến hệ thống sau cùng luôn thắng” nếu **event_time** hoặc quy tắc nghiệp vụ cho kết quả khác. Cần phân biệt **thời điểm cá nhân thực hiện lựa chọn** với **thời điểm hệ thống nhận được**.

### 7.2. Thu hồi không đơn giản là DELETE một dòng

Khi có sự kiện thu hồi cho mục đích phụ thuộc vào lựa chọn đó, Data Engineering thường phải:

1. Chặn sử dụng mới trong các consumer liên quan từ thời điểm có hiệu lực theo chính sách.
2. Cập nhật cache, audience list, data mart và job export định kỳ; ngăn danh sách cũ tiếp tục được dùng.
3. Xử lý các bản sao đã được phân phối theo quy trình áp dụng, gồm thông báo và yêu cầu thực hiện với đối tác nếu cần.
4. Đánh giá cần xóa/ẩn danh dữ liệu nào cho mục đích đã dừng, và dữ liệu nào tiếp tục được giữ vì mục đích khác hợp lệ hoặc nghĩa vụ lưu giữ.
5. Ghi bằng chứng xử lý, job id, phiên bản policy và kết quả đối soát.

Ví dụ, việc một cá nhân từ chối nhận ưu đãi **không đồng nghĩa tự động phải xóa lịch sử đơn hàng** nếu lịch sử đó còn cần cho mục đích khác được phép. Ngược lại, không thể giữ nguyên một danh sách tiếp thị đang hoạt động chỉ vì email còn tồn tại trong hệ thống giao dịch.

### 7.3. Batch, streaming và consistency

Trong batch, có thể chụp snapshot trạng thái lựa chọn tại thời điểm dựng audience, nhưng cần quy định **thời gian sống** và bắt buộc kiểm tra lại trạng thái trước khi thực hiện hành động quan trọng (ví dụ gửi thông điệp). Trong streaming, cần truyền sự kiện thu hồi qua consumer và theo dõi độ trễ. Cả hai kiến trúc cần chống lỗi **event đến muộn**, **retry** và **idempotency**.

Một thao tác xuất danh sách đã kiểm tra lúc 08:00 không bảo đảm tất cả bản ghi vẫn đủ điều kiện lúc gửi lúc 17:00. Thiết kế an toàn là kiểm tra trạng thái đủ điều kiện **gần thời điểm sử dụng**, theo SLA và chính sách được xác định rõ.

## 8. Tối thiểu hóa dữ liệu và giới hạn thời gian lưu giữ

**Data minimization** yêu cầu xác định dữ liệu thực sự cần cho một mục đích, độ chính xác cần thiết và thời gian cần giữ. Không nên mặc định sao chép tất cả cột nguồn vào mọi data mart vì “biết đâu sau này dùng”.

Ví dụ, để đo xu hướng doanh thu toàn nền tảng theo ngày, consumer có thể chỉ cần **ngày, tiền tệ, tổng doanh thu và số đơn**. Không nên đưa **email, số điện thoại, địa chỉ giao hàng** vào mart đó nếu phép tính không cần.

### 8.1. Kiểm soát theo chu kỳ sống

| Giai đoạn | Câu hỏi riêng tư | Biện pháp Data Engineering |
| --- | --- | --- |
| **Thu thập** | Có cần trường này cho mục đích đã xác định? | Contract, schema allowlist, giới hạn sự kiện/thuộc tính |
| **Lưu trữ** | Ai có thể truy cập; có bản sao ngoài quản trị? | Catalog, encryption, IAM, kiểm kê storage và cache |
| **Biến đổi** | JOIN có tăng khả năng nhận diện; output có vượt mục đích? | Column lineage, data minimization, policy gate |
| **Sử dụng/chia sẻ** | Consumer có đúng mục đích và điều kiện hiện hành? | Purpose-aware access, masked views, export control |
| **Lưu giữ** | Còn cần cho mục đích hợp lệ không, có quy định giữ hồ sơ không? | Retention registry, deadline theo nguồn và policy |
| **Xóa/ẩn danh** | Những bản sao nào phải xử lý; có ngoại lệ hợp lệ nào? | Deletion workflow, lineage, đối soát các bản sao |
| **Kiểm toán** | Có chứng cứ đã làm đúng? | Access log giảm nhạy cảm, policy version, job/run ID |

Thời hạn có thể tính từ thời điểm tạo hồ sơ, kết thúc giao dịch, giải quyết ca hỗ trợ hoặc sự kiện khác được phê duyệt. Không nên tự đặt “giữ 30/90/365 ngày” cho mọi dữ liệu. Trong hệ thống thực, cần xem xét **snapshot, time travel, backup, object version, DLQ, log, ML feature, môi trường thử nghiệm và file đã xuất**, đồng thời phân biệt khả năng xóa tức thì với xóa theo chu trình vận hành được chấp thuận.

### 8.2. Quyền và yêu cầu liên quan chủ thể dữ liệu

Tùy pháp luật và tình huống, cá nhân có thể có các quyền hoặc yêu cầu như xem, sửa, xóa, hạn chế xử lý, phản đối hoặc thay đổi lựa chọn. Hệ thống dữ liệu phải hỗ trợ **định vị tài sản liên quan, xác minh phạm vi, phối hợp owner, thực hiện đúng nghĩa vụ và lưu bằng chứng**.

Không nên lập trình quy tắc “có yêu cầu thì xóa mọi thứ ngay” hoặc “không bao giờ xóa do còn backup” mà không xem điều kiện, ngoại lệ và nghĩa vụ pháp lý được tổ chức phê duyệt. Đối với kỹ sư, nhiệm vụ là thiết kế **subject lookup**, **lineage**, **workflow xóa/sửa**, **audit** và **khả năng kiểm chứng kết quả** dưới sự chỉ đạo của chính sách có hiệu lực.

## 9. Ví dụ triển khai với dbt, Spark và DataOps

### 9.1. dbt: metadata là đầu vào cho policy

Ví dụ mô tả cột trong một mô hình dbt:

~~~yaml
version: 2

models:
  - name: dim_customer
    description: "Hồ sơ khách hàng đã chuẩn hóa"
    config:
      meta:
        owner: customer-domain
        contains_personal_data: true
        review_status: approved
    columns:
      - name: customer_id
        data_type: string
        config:
          meta:
            category: pii.pseudonymous_identifier
            purposes: [fulfill_order, customer_support_case]
      - name: email
        data_type: string
        config:
          meta:
            category: pii.contact
            classification: Confidential
            purposes: [fulfill_order, customer_support_case, marketing_opt_in]
            purpose_enforcement_required: true
      - name: support_notes
        data_type: string
        config:
          meta:
            category: pii.possible_unstructured
            review_status: pending_privacy_review
~~~

**Meta trong dbt không tự kích hoạt kiểm soát mục đích**. Hệ thống cần đồng bộ metadata tới catalog/policy registry, kiểm tra mapping tài sản với bảng thực trong warehouse và áp dụng phân quyền/query policy tại điểm truy cập. Các bài kiểm tra **not_null**, **unique** có ích cho chất lượng dữ liệu nhưng không chứng minh một truy vấn tiếp thị đã được phép.

Một gate trước khi publish mô hình mới có thể yêu cầu: **mỗi trường cá nhân có category và owner**, **mỗi đường xuất có purpose đã duyệt**, **không có trường mới chưa phân loại**, và **policy triển khai tại warehouse được kiểm thử bằng danh tính thiếu quyền**.

### 9.2. Spark: dựng data product tối thiểu

Ví dụ Spark dưới đây chỉ minh họa **chọn trường cần thiết cho báo cáo doanh thu** sau khi nguồn đã được chuẩn hóa và quyền xử lý được xác nhận. Các phép tổng hợp vẫn cần đánh giá nguy cơ lộ thông tin qua nhóm quá nhỏ trước khi chia sẻ.

~~~python
from pyspark.sql import functions as F

# silver_orders đã qua kiểm tra schema, contract và quyền xử lý.
# Các trường dùng: order_id, ordered_at, currency, amount_minor.
# Không đưa email, phone hoặc địa chỉ giao hàng vào mart này.
sales_daily = (
    silver_orders
    .select("order_id", "ordered_at", "currency", "amount_minor")
    .groupBy(
        F.to_date("ordered_at").alias("order_day"),
        "currency",
    )
    .agg(
        F.countDistinct("order_id").alias("order_count"),
        F.sum("amount_minor").alias("total_amount_minor"),
    )
)

# Còn phải kiểm tra nhóm nhỏ, chất lượng và quyền truy cập
# trước khi publish vào data product của mục đích sales_trend_reporting.
~~~

Trong triển khai thật, cần định nghĩa rõ **chính sách timezone/ngày nghiệp vụ**, quy tắc xử lý đơn hủy/hoàn, cách biểu diễn tiền tệ và completeness của nguồn. Việc bỏ các cột định danh trực tiếp không đủ để khẳng định output có thể công khai; đối với tập ít đơn theo ngày hoặc phân khúc rất hẹp, có thể cần tổng hợp thêm, giới hạn nhóm hoặc biện pháp bảo vệ khác.

### 9.3. Những chốt kiểm tra tự động

| Điểm chốt | Điều kiện cần kiểm tra | Phản ứng khi không đạt |
| --- | --- | --- |
| Schema change tại ingestion | Trường mới có thể chứa PII đã được phân loại/mục đích phê duyệt? | Cách ly, hạn chế quyền và yêu cầu review |
| Build silver | Mapping dữ liệu và column lineage còn đúng? | Chặn triển khai hoặc đánh dấu cần xử lý |
| Publish gold | Trường đầu ra có đúng mức tối thiểu cho purpose của mart? | Chặn publish và thông báo owner |
| Cấp quyền BI/API | Danh tính và mục đích truy cập có được xác thực? | Deny/mask và ghi audit |
| Audience marketing | Trạng thái lựa chọn có đủ điều kiện tại thời điểm sử dụng? | Loại khỏi audience và đối soát |
| Retention sweep | Có tài sản quá hạn và bản sao chưa xử lý? | Tạo tác vụ xử lý, theo dõi ngoại lệ |
| Export/third party | Bên nhận, mục đích và phạm vi chia sẻ đã được duyệt? | Chặn export, mở quy trình phê duyệt |

### 9.4. Các chỉ số vận hành

Có thể theo dõi **tỷ lệ cột được phân loại**, **tỷ lệ tài sản có purpose owner và retention ref**, **số consumer chưa được ánh xạ mục đích**, **số lần truy cập bị từ chối**, **thời gian lan truyền sự kiện thu hồi**, **số bản export quá hạn**, **mức tồn đọng yêu cầu xử lý dữ liệu** và **tỷ lệ kiểm thử policy đạt**.

Chỉ số “100% cột có nhãn” không chứng minh chính sách đã được thực thi. Nên chạy cả **positive test** (truy cập hợp lệ hoạt động) và **negative test** (đọc sai purpose, tải trực tiếp bảng gốc, dùng trạng thái lựa chọn đã thu hồi đều bị từ chối).

## 10. Bài thực hành: phân loại dữ liệu và điều kiện phục vụ ba mục đích

**Bối cảnh giả định:** Một ứng dụng bán hàng có **20.000 khách hàng** trong bảng **silver.customer_profile**, với các trường:

| Trường | Ý nghĩa |
| --- | --- |
| **customer_id** | Khóa nội bộ, nối được với đơn hàng và bảng email |
| **email** | Địa chỉ email liên lạc |
| **phone** | Điện thoại hỗ trợ giao hàng |
| **shipping_address** | Địa chỉ giao hàng |
| **order_count_90d** | Số đơn trong 90 ngày gần nhất |
| **lifetime_spend_minor** | Tổng chi tiêu theo đơn vị nhỏ nhất |
| **support_free_text** | Ghi chú do khách hàng/nhân viên hỗ trợ nhập |
| **marketing_preference** | Trạng thái nhận tin từ hệ thống quản lý lựa chọn đáng tin cậy |

Các nhóm muốn sử dụng dữ liệu như sau:

1. **Đơn hàng:** cần kênh liên lạc và địa chỉ giao cho đơn đang xử lý.
2. **Phân tích doanh thu:** cần xu hướng chi tiêu tổng hợp theo ngày, không cần tên, email, số điện thoại và địa chỉ.
3. **Tiếp thị:** cần email cho người đủ điều kiện nhận ưu đãi theo mục đích **marketing_opt_in**.

Trong **20.000** khách hàng, dữ liệu ledger xác nhận có **13.500** người từng đồng ý nhận tin; đến thời điểm tạo audience, **1.500** người trong số đó đã thu hồi hợp lệ. **6.500** người còn lại chưa từng có đồng ý được xác minh cho mục đích này. Giả sử không có trạng thái thiếu/đang tranh chấp khác, và chính sách nội bộ đã được phê duyệt quy định phải có lựa chọn nhận tin đang hiệu lực cho chiến dịch giả định.

### Yêu cầu

1. Phân loại từng trường theo khả năng nhận diện và loại dữ liệu; giải thích tại sao **customer_id**, **order_count_90d** và **lifetime_spend_minor** vẫn có thể liên quan dữ liệu cá nhân khi gắn với một hồ sơ.
2. Lập ma trận **mục đích → trường tối thiểu → consumer → kiểm soát** cho cả ba mục đích. Chỉ rõ trường nào **không cần** cho mart phân tích doanh thu.
3. Tính **số người đủ điều kiện xuất email cho tiếp thị** và số người phải loại khỏi audience tại thời điểm kiểm tra đã cho. Không dùng thống kê này để suy ra tính hợp lệ của một chiến dịch thực tế khác.
4. Nếu file xuất tiếp thị được tạo lúc 08:00 nhưng gửi lúc 17:00, cần kiểm tra lại điều gì và tại điểm nào để tôn trọng các sự kiện thu hồi có thể phát sinh trong ngày?
5. Một consumer mới yêu cầu sao chép **support_free_text** vào bảng phân tích hành vi. Xác định các câu hỏi và bước phê duyệt cần làm trước khi cho phép.
6. Đề xuất ít nhất bốn test trong pipeline để bảo vệ mục đích và chống rò rỉ, trong đó có một **negative test** cố ý đọc sai purpose.

### Gợi ý tự đối chiếu

**Câu 1.** **email, phone, shipping_address** là thông tin liên hệ/địa chỉ có khả năng nhận diện; **customer_id** là khóa giả danh nhưng còn nối được với hồ sơ; **order_count_90d** và **lifetime_spend_minor** là dữ liệu hành vi/tài chính gắn với một người nên vẫn phải phân loại theo ngữ cảnh. **support_free_text** phải coi là có khả năng chứa PII và thông tin nhạy cảm ngoài dự kiến; giữ quyền hạn chế cho đến khi có xử lý phù hợp. **marketing_preference** liên quan một chủ thể và mục đích, cần hạn chế truy cập/ghi vết.

**Câu 2.** Đơn hàng dùng **địa chỉ/điện thoại/email cần thiết cho đơn đang xử lý** với quyền theo đơn. Phân tích doanh thu dùng dữ liệu tổng hợp và kiểm tra nhóm nhỏ; không đưa trực tiếp **email, phone, shipping_address, support_free_text** vào mart. Tiếp thị chỉ dùng **email** cùng điều kiện lựa chọn được xác thực; không cần **shipping_address** hay ghi chú hỗ trợ. Consumer và các bản export phải giới hạn theo purpose.

**Câu 3.** Số lựa chọn đang hiệu lực là **13.500 − 1.500 = 12.000**. Số người không đủ điều kiện theo giả định là **1.500 + 6.500 = 8.000**. Kiểm tra tổng: **12.000 + 8.000 = 20.000**. Đây là số liệu mô phỏng, không tự chứng minh toàn bộ điều kiện pháp lý/vận hành khác đã đạt.

**Câu 4.** Trạng thái nhận tin phải được kiểm tra **gần thời điểm gửi thực tế**, tại service/gateway thực hiện gửi hoặc ngay trước thao tác đó theo chính sách. Cần loại các trường hợp thu hồi sau 08:00, kiểm tra event đến muộn và ghi nhận kết quả đối soát. Kiểm tra một lần khi xuất file là chưa đủ.

**Câu 5.** Hỏi mục đích phân tích cụ thể, lý do cần free-text thay vì đặc trưng đã giảm nhạy cảm, loại PII có thể xuất hiện, nguồn thông báo/điều kiện xử lý, khả năng chia sẻ, retention, owner và consumer. Gắn **pending_privacy_review** và deny mặc định cho đến khi phê duyệt, thiết kế minimization/redaction rồi kiểm thử.

**Câu 6.** Test gợi ý: phát hiện trường PII mới khi schema drift; kiểm tra mart tổng hợp không chứa email/phone/address; thử danh tính BI truy cập bảng gốc và xác nhận bị chặn; thử mục đích **marketing_opt_in** đã thu hồi và xác nhận không được gửi; kiểm tra sự kiện thu hồi đến muộn; xác nhận retention job tìm được bản sao cần xử lý.

## 11. Những sai lầm thường gặp

1. **Chỉ dò PII bằng regex:** bỏ sót định danh gián tiếp, free-text, suy luận và tổ hợp trường. Kết hợp schema, profiling có kiểm soát, lineage và xác nhận nghiệp vụ.
2. **Xem token/hash là dữ liệu không còn tính cá nhân:** vẫn có thể nối dữ liệu hoặc khôi phục danh tính. Đánh giá khả năng tái nhận diện theo ngữ cảnh.
3. **Đặt mục đích quá chung:** “analytics” hoặc “internal use” không giúp phân quyền hay xác minh phạm vi. Chia mục đích đủ cụ thể để kiểm soát.
4. **Cho rằng đã thu thập hợp lệ thì tái sử dụng thế nào cũng được:** consumer mới và mục đích mới cần được xét riêng theo chính sách.
5. **Nhầm consent với mọi căn cứ xử lý:** thiết kế lựa chọn phải theo điều kiện đã được duyệt cho từng hoạt động; không dựng một cột consent tổng quát rồi áp cho mọi purpose.
6. **Gắn nhãn nhưng bỏ quên enforcement:** người dùng vẫn tải được bảng nguồn qua SQL, notebook hoặc object storage. Kiểm thử toàn bộ đường truy cập.
7. **Chỉ xóa dữ liệu ở bảng chính:** bản sao trong snapshot, cache, export, ML và backup vẫn tồn tại. Cần lineage và workflow xử lý theo quy định.
8. **Giữ dữ liệu vô thời hạn:** thêm trường “just in case” và không có retention trigger làm tăng rủi ro mà không phục vụ mục đích đã xác định.
9. **Không xử lý event thu hồi đến muộn:** audience cũ có thể được dùng sau khi điều kiện đã thay đổi. Kiểm tra lại gần thời điểm hành động và theo dõi độ trễ.
10. **Ghi payload nhạy cảm vào hệ thống quan sát:** log/debug/incident report thành một bản sao không kiểm soát. Lưu metadata/bằng chứng đã giảm nhạy cảm và giới hạn truy cập.

## 12. Câu hỏi ôn tập

1. Bảng chỉ chứa customer_id và lịch sử giao dịch có thể là dữ liệu cá nhân không? Vì sao?
2. Tại sao classification **Confidential** chưa trả lời được câu hỏi “marketing-platform có được gửi email cho người này không”?
3. Có thể dùng cùng email cho giao dịch và tiếp thị với một cờ “được phép” duy nhất không? Thông tin nào cần tách ra?
4. Khi một nhóm đề nghị tạo tính năng ML dùng dữ liệu hỗ trợ khách hàng, data engineer cần truy vết và xác nhận những gì?
5. Việc loại tên và email khỏi mart doanh thu có bảo đảm mart đó hoàn toàn vô danh không? Nêu một trường hợp rủi ro.
6. Vì sao kiểm thử truy vấn trái quyền trên **bảng gốc** quan trọng ngay cả khi view BI đã che cột nhạy cảm?
7. Một người thu hồi lựa chọn nhận tin nhưng vẫn còn đơn hàng đang xử lý. Quy trình cần phân biệt những mục đích và tài sản nào?
8. Những metadata nào cần lưu để có thể giải thích tại sao một service được phép dùng một trường dữ liệu tại một thời điểm trong quá khứ?

**Ghi nhớ:** Phân loại dữ liệu cá nhân trả lời **dữ liệu liên quan đến ai và có thể gây rủi ro gì**; xác định mục đích sử dụng trả lời **dùng dữ liệu để làm gì và trong những điều kiện nào**. Kết hợp hai công việc này với metadata có quản trị, tối thiểu hóa trường, kiểm soát tại điểm truy cập, lineage, retention và kiểm thử DataOps giúp quyền riêng tư trở thành thuộc tính vận hành của toàn bộ pipeline.

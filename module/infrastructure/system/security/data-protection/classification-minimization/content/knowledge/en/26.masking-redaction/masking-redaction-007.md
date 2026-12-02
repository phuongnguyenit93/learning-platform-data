# Static masking – Che và biến đổi dữ liệu tĩnh trước khi tạo bản sao sử dụng

**Static data masking (SDM)** là quá trình **biến đổi dữ liệu trong một tập dữ liệu hoặc bản sao được tạo ra để sử dụng về sau**, nhằm giảm khả năng người nhận nhận biết giá trị nhạy cảm gốc trong khi vẫn giữ những đặc điểm cần thiết cho mục đích đã được phê duyệt. Khác với một lớp che trên giao diện, **kết quả static masking được ghi thành một dataset đã biến đổi**; người dùng hoặc hệ thống nhận bản sao đó không cần đọc trực tiếp giá trị nguồn để thấy phiên bản đã mask.

Ví dụ, đội phát triển cần kiểm thử luồng đặt hàng có quan hệ khách hàng–đơn hàng–ticket hỗ trợ. Họ không cần địa chỉ thật, số điện thoại đang hoạt động, email khách hàng, token xác thực hay nội dung khiếu nại nhạy cảm. Một quy trình static masking có thể tạo bản sao dùng **định danh giả nhất quán**, địa chỉ giả, domain email dành cho ví dụ và dữ liệu thời gian được xử lý theo chính sách, trong khi **khóa ngoại và logic trạng thái đơn** vẫn đủ để chạy bài test.

Trong module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, bài thuộc chương **Masking và redaction** và kết nối static masking với **kiểm kê, phân loại độ nhạy cảm, xác định mục đích, giới hạn thu thập/xử lý/lưu trữ/chia sẻ, retention, xóa dữ liệu, bảo vệ log, bản sao, backup và dữ liệu kiểm thử**. Câu hỏi không phải “đã thay tên khách hàng bằng XXX chưa?”, mà là **bản sao mới có cần tồn tại không, còn làm lộ ai không, có duy trì logic cần thiết không và vòng đời của nó do ai quản lý**.

> **Nguyên tắc trung tâm:** static masking phải được thực hiện **trước khi dữ liệu rời ranh giới xử lý có quyền**, theo chính sách từng field và quan hệ dữ liệu; đồng thời phải kiểm chứng cả **khả năng sử dụng** lẫn **nguy cơ tái nhận diện**. Bản đã mask **không mặc nhiên là dữ liệu ẩn danh**, không tự được phân loại PUBLIC và không được giữ vô thời hạn.

## 1. Static masking là gì?

Static masking tạo một biểu diễn đã biến đổi, thường sử dụng cho môi trường development/test, analytics snapshot, đào tạo, kiểm thử tích hợp hoặc trao đổi dữ liệu có phạm vi. Giá trị gốc tại **System of Record (SoR)** không nhất thiết bị sửa. Kết quả có thể lưu thành một database khác, file export, data product hoặc bộ fixture.

| Thành phần | Bản nguồn | Bản sau static masking |
| --- | --- | --- |
| Khách hàng | customerRef, tên, email, số điện thoại, địa chỉ thật | customerRef được thay theo mapping, tên/email/phone giả phù hợp mục tiêu. |
| Đơn hàng | orderRef liên kết customerRef và trạng thái | Định danh khách/đơn đã biến đổi nhưng quan hệ chính–phụ còn đúng. |
| Ticket | free text có dữ liệu nhận diện, attachment | Nội dung được thay/sanitize theo rule, attachment nguy cơ cao được loại hoặc xử lý riêng. |
| Timestamps | Ngày/giờ nghiệp vụ có thể nhận diện | Mốc được tổng quát hóa hoặc dịch chuyển nhất quán nếu cần. |
| Credentials | API keys, session tokens hoặc password hash của production | Không sao chép; thay bằng test secrets độc lập hoặc vô hiệu hóa khả năng sử dụng. |
| Metadata vận hành | IP, user-agent, file path, object key | Chỉ giữ metadata cần test và xử lý phần có thể liên kết người. |

**Static không có nghĩa là dữ liệu đã ẩn danh vĩnh viễn.** Từ một bản static đã mask vẫn có thể suy ra người thật nếu còn định danh gián tiếp, dữ liệu hiếm, chuỗi quan hệ đặc trưng hoặc bảng ánh xạ bị lộ.

### Tính chất cần đạt

- **Bản nguồn không bị thay đổi ngoài dự kiến:** job không chạy UPDATE trên SoR chỉ để có test data.
- **Bản nhận không chứa trường nhạy cảm ngoài nhu cầu:** kết quả được chọn và transform có chủ đích.
- **Quan hệ dữ liệu còn đủ dùng:** các khóa ngoại, ràng buộc và trạng thái nghiệp vụ cần test vẫn hợp lệ.
- **Không có đường hoàn nguyên tùy tiện:** mapping/secret nếu tồn tại phải ở vùng quyền riêng, không đi cùng output.
- **Có bằng chứng kiểm chứng:** kiểm tra nội dung, schema, quan hệ, re-identification risk và retention.

## 2. Vì sao cần static masking thay vì copy production nguyên bản?

Sao chép production thẳng sang môi trường có quyền lỏng hơn thường làm tăng dữ liệu cá nhân ở những nơi không cần. Bản backup, developer laptop, CI artifacts, screenshot test, exception log và tài khoản vendor có thể giữ lại dữ liệu rất lâu sau khi tác vụ kết thúc.

| Nhu cầu | Cách làm rủi ro cao | Thiết kế ưu tiên |
| --- | --- | --- |
| Kiểm thử chức năng đặt hàng | Clone toàn bộ production database | **Synthetic trước tiên**; nếu buộc lấy dữ liệu thật, extract đúng scope và static mask trong vùng tin cậy. |
| Demo cho khách hàng | Chiếu ticket và profile thật rồi che tên trên UI | Dataset demo được tạo riêng, đã mask và test không lộ field ngoài policy. |
| Kiểm thử hiệu năng | Trích xuất toàn bộ thông tin cá nhân chỉ để có đủ số hàng | Dữ liệu tổng hợp có cấu trúc/phân phối phù hợp; synthetic tải lớn khi khả thi. |
| Báo cáo nghiệp vụ | Export raw CSV và nhờ người nhận tự ẩn danh | Aggregate từ nguồn, hoặc bản đã biến đổi trước egress nếu thật sự cần row-level data. |
| Test đối tác | Gửi full customer profile | Payload thử nghiệm giả và schema/contract được kiểm chứng. |
| Phân tích lỗi | Gửi dữ liệu thật vào issue tracker | Minimal reproduction, log metadata và case được phép dùng. |

**Synthetic data** thường là lựa chọn đầu tiên khi đủ tái hiện bài test; static masking phù hợp hơn khi cần **mẫu tương quan/phân phối hoặc trạng thái nghiệp vụ** mà dữ liệu tự sinh chưa đáp ứng. Lựa chọn phải được chứng minh theo mục đích, không lấy sự tiện lợi làm lý do mở rộng dữ liệu.

## 3. Static masking khác dynamic masking, redaction và anonymization

| Kỹ thuật | Dữ liệu nguồn có đổi? | Đầu ra và thời điểm | Rủi ro cần lưu ý |
| --- | --- | --- | --- |
| **Static masking** | Thường không sửa SoR; ghi một bản copy đã biến đổi | Kết quả được lưu và tái sử dụng | Lộ định danh gián tiếp, mapping, free text hoặc dữ liệu phụ. |
| **Dynamic masking** | Thường không; kiểm soát cách hiển thị khi truy vấn | Áp dụng tại response/query time | API khác, export, cache hoặc admin role có thể xem plaintext. |
| **Redaction** | Có thể loại bỏ/che nội dung ở một bản đầu ra | Xóa đoạn nhạy cảm trong text, hình ảnh, file | Redaction bằng lớp phủ hình ảnh có thể để lại dữ liệu nền. |
| **Tokenization/pseudonymization** | Thay giá trị bằng token, có thể có mapping | Có thể dùng trong bản static hoặc runtime | Token ổn định vẫn có thể liên kết; vault/mapping là bí mật cần bảo vệ. |
| **Encryption** | Lưu ciphertext có thể giải mã bằng khóa | Bảo vệ bí mật khi lưu/truyền theo thiết kế | Người có quyền decrypt vẫn đọc giá trị gốc; không giảm số trường được thu. |
| **Aggregation** | Tạo kết quả theo nhóm | Đầu ra là metric/cohort thay row-level | Nhóm nhỏ/differencing có thể làm lộ thông tin. |
| **Anonymization** | Mục tiêu giảm khả năng liên kết tới cá nhân theo tiêu chí áp dụng | Đòi hỏi đánh giá rủi ro và bối cảnh sử dụng | Masking đơn thuần không chứng minh đã ẩn danh. |

Ví dụ **email được thay thành user-123@example.test** trong một dataset là static masking nếu giá trị được lưu ở bản copy. Còn hiển thị **a***@example.test** cho nhân viên ở mỗi request là dynamic masking. Khi có bản gốc nằm trong PDF đính kèm hoặc trace, **cả hai cách trên đều có thể chưa đủ**.

### Static masking không phải xóa dữ liệu nguồn

Một doanh nghiệp cần bảo toàn transaction records theo nghĩa vụ có thể giữ SoR hợp lệ nhưng tạo test copy đã biến đổi để giới hạn quyền đọc ở môi trường phát triển. Không vì có bản copy đã mask mà bỏ qua deletion/correction/retention của **nguồn hoặc các bản copy khác**.

## 4. Threat model của một dataset sau masking

Mức độ an toàn phụ thuộc việc người nhận có thể làm gì với dataset và có những thông tin bên ngoài nào.

| Threat scenario | Điều có thể lộ | Kiểm soát cần xét |
| --- | --- | --- |
| Developer xem file test | Email, phone, địa chỉ, ticket free text còn thật | Field allowlist, static transforms, kiểm thử đầu ra. |
| Người nhận ghép với dữ liệu công khai | Ngày giờ, khu vực, nghề nghiệp hoặc giao dịch hiếm | Giảm precision, suppression, sampling và review tái nhận diện. |
| Leak bảng mapping | Mã giả nối về customerRef thật | Mapping giữ ở vùng tin cậy, quyền và TTL riêng. |
| HMAC salt/secret bị lộ | Có thể tính lại pseudonyms trên miền giá trị nhỏ | Quản lý key riêng, đánh giá entropy và scope token. |
| Vendor tải bản copy | Dataset bị nhân bản sang storage/log/backup khác | Recipient scope, hợp đồng, retention, giới hạn export. |
| Dataset được dùng chéo nhiều dự án | Cùng pseudonym tạo hồ sơ xuyên bối cảnh | Domain separation theo mục đích/dataset, chính sách liên kết. |
| Test gửi email/SMS thật | Synthetic identifier vẫn trỏ tới kênh có thể hoạt động | Domain/test endpoints không gửi ra ngoài, sandbox safe-send. |
| Bản copy chứa secret production | Credential có thể dùng để truy cập môi trường thật | Loại bỏ/rotate secret, không chỉ mask vài ký tự. |
| Ảnh PDF che bằng hình chữ nhật | Dữ liệu gốc vẫn có thể extract từ lớp text/metadata | Redaction thật trên tài liệu và verify cả text/OCR/layers. |

**Harm** không chỉ là công khai tên: người có thể bị nhận diện qua lịch sử giao dịch hiếm, một số liên hệ cũ có thể nhận tin sai hoặc token còn dùng được có thể dẫn tới truy cập trái phép.

Không tuyên bố “đã ẩn danh” chỉ vì grep email không ra kết quả; phải xem **khả năng liên kết, bối cảnh chia sẻ và thuộc tính gián tiếp**.

## 5. Đặt yêu cầu từ mục đích và data inventory

Trước khi viết script masking, cần trả lời: “Bài test hoặc báo cáo thật sự cần mô phỏng điều gì?”.

### Ví dụ ma trận necessity

| Data asset/field | Test đặt hàng | Demo giao hàng | Phân tích SLA theo tuần |
| --- | --- | --- | --- |
| Order status | Cần | Cần | Cần dưới dạng metric. |
| Quan hệ customer–order | Cần | Có thể cần | Thường không cần raw customerRef. |
| Tên người nhận thật | Không | Không | Không. |
| Email/phone thật | Không | Không | Không. |
| Địa chỉ đầy đủ | Có thể cần **địa chỉ giả hợp lệ** | Cần **địa chỉ giả** | Không. |
| Giá trị đơn và loại sản phẩm | Cần nếu test tính giá/khuyến mại | Có thể chỉ cần khối lượng/khu vực | Tổng hợp theo nhóm được duyệt. |
| Ticket free text | Không cần với test đặt hàng | Không hoặc synthetic | Không; dùng category/count. |
| Credentials/payment secrets | Không | Không | Không. |
| Ngày giờ chi tiết | Cần thứ tự/sự kiện test, không cần ngày thật | Cần độ trễ minh họa | Chỉ kỳ báo cáo phù hợp. |

Mục đích quyết định **giữ cột nào, giữ số hàng nào, cần tính chất thống kê nào**, và không nhất thiết mọi use case đều nên dùng chung một masked dataset rộng.

### Metadata nên có cho mỗi asset

- **assetRef, recordClass, sourceOfRecordRef:** nguồn đáng tin và loại dữ liệu.
- **fieldName, category, sensitivity label, labelVersion:** mức rủi ro theo nội dung.
- **businessPurposeRef và recipient/environment:** ai sử dụng, cần kết quả gì.
- **transformRuleRef và policyVersion:** cách xử lý đã được duyệt.
- **relationship/dependency:** foreign keys, joins, thứ tự sự kiện, derived fields.
- **sourceVersion/snapshotRef:** dataset lấy từ mốc nào, giúp giải thích tính đúng.
- **retention/dispositionRef và owner:** khi nào bản copy hết nhu cầu, ai chịu trách nhiệm.
- **verificationEvidenceRef:** đã kiểm tra những gì trước khi chia sẻ.

**Các field mới chưa có policy không được xuất theo chế độ mặc định “giữ nguyên”.** Unknown field phải được phân loại hoặc chặn/quarantine trước khi tạo bản nhận.

## 6. Các chiều chính của một static masking policy

| Chiều chính sách | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Target scope** | Mask cho dataset, tenant, thời kỳ và bản ghi nào? | Chỉ đơn thuộc test scenario đã phê duyệt. |
| **Recipient** | Ai được sử dụng bản đầu ra? | QA team, vendor integration sandbox. |
| **Purpose** | Bài test/phân tích nào cần dữ liệu? | ORDER_FLOW_REGRESSION. |
| **Field action** | Giữ, loại, thay giả, giảm chi tiết hay tổng hợp? | DROP paymentToken; REPLACE email; GENERALIZE location. |
| **Relationship** | Trường nào phải consistent để JOIN? | customerRef trong customers/orders/tickets. |
| **Format constraints** | Giá trị có phải giữ định dạng/chủng loại? | Email test hợp lệ, mã vùng cho shipping logic. |
| **Temporal behavior** | Thứ tự, khoảng thời gian hoặc timezone cần giữ? | Giữ time interval nhưng shift ngày của từng nhóm. |
| **Risk controls** | Có cần k-anonymity/cohort/suppression review? | Chặn nhóm quá nhỏ trong output vendor. |
| **Storage/control** | Dataset sau mask ở đâu, label nào, ai có quyền? | Isolated QA storage, no prod decrypt grants. |
| **Lifecycle** | Trigger hết hạn và xử lý bản sao ra sao? | TEST_CYCLE_FINISHED + approved retention. |

**Masking policy phải áp dụng ở cổng tạo bản sao**, không chỉ là tài liệu hướng dẫn nhân viên sửa CSV thủ công sau khi tải raw vào laptop.

## 7. Chọn kỹ thuật biến đổi theo loại field

| Kỹ thuật | Cách hoạt động | Khi thích hợp | Hạn chế |
| --- | --- | --- | --- |
| **Deletion/drop** | Không đưa field/bản ghi vào output | Không cần dữ liệu, secrets, attachments ngoài scope | App test có thể phụ thuộc schema; cần thiết kế fixtures thay thế. |
| **Nulling** | Đặt NULL hoặc placeholder hợp lệ | Trường optional không cần nội dung | Nếu app yêu cầu NOT NULL, cần giá trị giả phù hợp. |
| **Substitution** | Thay bằng tên/email/address giả | UI, integration tests | Tránh giá trị giả vô tình là contact người thật. |
| **Deterministic mapping** | Cùng source ID thành cùng pseudonym trong scope | Giữ quan hệ customer/order | Mapping có thể liên kết hoặc bị đảo nếu lộ bí mật. |
| **Randomization** | Tạo giá trị giả bằng CSPRNG theo chính sách | Dữ liệu không cần tương quan gốc | Có thể phá thống kê, logic, uniqueness hoặc consistency. |
| **Shuffling/permutation** | Hoán đổi giá trị giữa các bản ghi | Giữ phân phối biên của một field khi phù hợp | Có thể giữ giá trị thật và làm lộ khi kết hợp thuộc tính khác; không đủ với dữ liệu đặc biệt. |
| **Generalization** | Giảm độ chính xác (tháng thay ngày, vùng thay địa chỉ) | Chỉ cần phân phối thời gian/địa lý tổng quan | Nhóm hiếm vẫn có thể bị suy ra. |
| **Bucketing** | Chuyển tuổi/doanh thu thành khoảng | Analytics/test theo nhóm | Khoảng nhỏ hoặc kết hợp nhiều biến có thể tái nhận diện. |
| **Date shifting** | Dịch thời gian nhất quán theo subject/cohort | Giữ khoảng thời gian giữa sự kiện | Calendar boundaries và sự kiện hiếm có thể lộ hoặc làm test sai. |
| **Noise/synthesis** | Thêm nhiễu hoặc sinh dữ liệu dựa mô hình | Test phân phối không cần hàng gốc | Nhiễu tùy tiện không bảo đảm differential privacy; có thể biến dạng nghiệp vụ. |
| **True redaction** | Loại bỏ vĩnh viễn vùng/đoạn nhạy cảm khỏi bản đầu ra | PDF, ảnh, text, attachment | Cần kiểm tra nhiều lớp nội dung/metadata/OCR. |

**Thay tất cả giá trị thành XXX có thể giảm lộ thông tin nhưng phá mất khả năng test** (unique constraint, regex, số lượng khách, phân nhóm). Ngược lại, chỉ thay 3 ký tự cuối của số điện thoại có thể để lại quá nhiều dữ liệu thật. Kỹ thuật được chọn phải khớp **mục đích và threat model**.

## 8. Referential integrity: giữ quan hệ mà không giữ ID thật

Một masked dataset thường cần giữ được các quan hệ:

~~~text
PRODUCTION:
  customers(customerRef=42, ...)
  orders(orderRef=900, customerRef=42, ...)
  tickets(ticketRef=77, orderRef=900, customerRef=42, ...)

MASKED COPY:
  customers(customerRef=C-opaque-A, ...)
  orders(orderRef=O-opaque-B, customerRef=C-opaque-A, ...)
  tickets(ticketRef=T-opaque-C, orderRef=O-opaque-B,
          customerRef=C-opaque-A, ...)
~~~

Nếu thay customerRef **độc lập ngẫu nhiên ở từng bảng**, JOIN sẽ hỏng. Nếu giữ nguyên customerRef thật, người nhận có thể liên kết với production, logs hoặc data leak khác. Vì vậy cần **mapping nhất quán trong phạm vi dataset**.

### Cách thiết kế mapping

1. Định nghĩa primary key/foreign key, composite key và các quan hệ gián tiếp.
2. Tạo mapping **sourceRef → syntheticRef** trong vùng tin cậy của masking job.
3. Áp cùng mapping cho mọi table/event/file nằm trong scope đã duyệt.
4. Đảm bảo uniqueness và foreign-key validity.
5. Không xuất **bảng sourceRef ↔ syntheticRef** cùng dataset cho recipient.
6. Xử lý mapping lifecycle riêng; xóa hoặc cô lập khi hết mục đích.
7. Nếu nhiều bản snapshot cần join, đánh giá riêng có được phép **liên kết xuyên snapshot** không.

**Tính nhất quán và tính riêng tư có thể xung đột:** cùng pseudonym dùng lại qua nhiều dự án tạo khả năng liên kết chéo. Không ưu tiên tính tiện lợi của JOIN vượt quá phạm vi mục đích được duyệt.

## 9. Deterministic pseudonymization: nhất quán nhưng không tự ẩn danh

Một số hệ thống dùng phép ánh xạ có khóa, ví dụ HMAC, để một giá trị nguồn tạo pseudonym ổn định trong một domain được kiểm soát.

### Mã giả minh họa

~~~text
function scopedPseudonym(sourceRef, datasetPurpose, tenantRef):
    secret = trustedMaskingVault.getScopedSecret(datasetPurpose, tenantRef)
    context = canonicalize("mask-v2", datasetPurpose, tenantRef, sourceRef)
    digest = HMAC_SHA256(secret, context)
    return "C-" + encodeApprovedTruncatedDigest(digest)
~~~

Đây là **mô hình ý tưởng**, không phải bảo đảm ẩn danh hoặc định dạng ID chuẩn. Truncation phải được đánh giá khả năng collision, uniqueness và tính an toàn trong quy mô tập dữ liệu; sourceRef có thể chứa định danh nhạy cảm nên không để raw argument xuất hiện trong logs. Bảng mapping/scope có thể cần thiết để xử lý collision và quan hệ đặc biệt.

### Những giới hạn đáng chú ý

- **Domain separation:** thêm purpose/tenant/snapshot scope có thể giảm join không được phép giữa các dataset; đồng thời khiến test liên kết xuyên dataset cần thiết kế khác.
- **Low-entropy inputs:** băm SHA-256 không khóa trên phone/email/ID dễ bị thử đoán; HMAC giúp chống thử offline khi key được bảo vệ, nhưng không loại bỏ mọi nguy cơ.
- **Reversibility qua mapping:** nếu hệ thống giữ bảng ánh xạ hoặc key với đường lookup, dữ liệu vẫn có khả năng liên kết ngược.
- **Rare combinations:** pseudonym ổn định vẫn có thể bị nhận diện qua giao dịch, ngày giờ, khu vực và sản phẩm hiếm.
- **Key custody:** không đưa secret mapping sang CI pipeline, test database hoặc notebook của vendor.
- **Changes:** khi source ID bị correction/merge hoặc tenant split, mapping và các bản copy cần xử lý theo policy.

**Không tự gọi một HMAC của customerRef là anonymization**. Quyền truy cập và classification của đầu ra phải được đánh giá theo khả năng liên kết còn lại.

## 10. Field masking phải bảo toàn ràng buộc nghiệp vụ cần test

Masking không chỉ là thao tác REPLACE string. Một dataset sai constraint có thể khiến đội kỹ thuật bỏ masking và quay về copy raw.

| Constraint | Ví dụ cần giữ | Cách thiết kế |
| --- | --- | --- |
| **Unique email** | UI/test đăng ký không chấp nhận email trùng | Tạo email giả duy nhất trên domain reserved dùng cho ví dụ. |
| **Valid data type** | Timestamp, decimal, enum | Sinh đúng kiểu, không thay bằng chuỗi XXX. |
| **Foreign key** | Orders.customerRef trỏ tới customers | Cùng mapping source→synthetic cho mọi consumer. |
| **Cardinality** | Một khách có nhiều đơn | Giữ quan hệ cần test nhưng đánh giá tái nhận diện. |
| **Ordering** | CREATED trước PAID trước SHIPPED | Date shift có kiểm soát, không đảo thứ tự event. |
| **Null distribution** | Một số field optional bị null | Giữ logic null nếu không tăng nguy cơ và mục đích cần. |
| **Status transitions** | CANCELLED không đồng thời SHIPPED | Validator nghiệp vụ kiểm tra sau mask. |
| **Referential business codes** | Product category, shipping zone giả hợp lệ | Dùng danh mục test và mapping được duyệt. |
| **Schema evolution** | Column mới ở nguồn | Bỏ hoặc block until classified; không auto-copy plaintext. |

### Tránh giá trị giả nhưng có thể liên lạc thật

Với email, dùng domain dành cho tài liệu/ví dụ như **example.test** hoặc một domain sandbox do tổ chức kiểm soát, kết hợp outbound mail sink. Với số điện thoại, chỉ dùng **test numbers đã được nhà cung cấp kênh tương ứng xác nhận** hoặc giữ contactRef không thể gửi ra ngoài; không tự phát minh số trông hợp lệ rồi gửi SMS ra mạng công cộng.

Với thanh toán, dùng **sandbox test tokens** của nhà cung cấp hoặc dữ liệu giả theo hợp đồng thử nghiệm; không đem payment credential production vào bản test dù đã che vài ký tự.

## 11. Dữ liệu bán cấu trúc: JSON, arrays, event payload

PII không chỉ nằm trong các cột được đặt tên phone/email. Nó có thể xuất hiện trong nested JSON, arrays, custom attributes, webhook payload, key/value store và user-defined fields.

### Ví dụ payload trước/sau

~~~json
{
  "orderRef": "ORD-204",
  "customer": {
    "customerRef": "CUS-88",
    "name": "Real Example",
    "email": "source-user@example.invalid",
    "contact": "+00-raw-example"
  },
  "shipping": {
    "address": "<production-address>",
    "zone": "ZONE-07"
  },
  "metadata": {
    "ticketText": "<free-text-with-identifiers>",
    "debug": "<raw-request-body>"
  }
}
~~~

Ví dụ đầu ra đã được **chọn trường rồi biến đổi**:

~~~json
{
  "orderRef": "O-opaque-B",
  "customer": {
    "customerRef": "C-opaque-A",
    "name": "Test Customer 17",
    "email": "case-17@example.test"
  },
  "shipping": {
    "zone": "TEST-ZONE-02"
  },
  "metadata": {
    "scenarioCode": "ORDER_FLOW_REGRESSION"
  }
}
~~~

Đây là ví dụ cấu trúc, **không phải đầu ra thực của một công cụ masking**. Các trường raw đã bị loại và các ID dùng mapping thống nhất. Nếu mục đích yêu cầu kiểm thử địa chỉ, nên thay bằng địa chỉ giả hợp lệ theo schema sandbox thay vì giữ địa chỉ nguồn.

### Rủi ro của unknown JSON keys

Một trường mới như deviceSerial, emergencyContact hoặc uploadedIdentityDocument có thể xuất hiện mà chưa có quy tắc. Dùng **schema allowlist có version**, kiểm tra field paths và áp hành động BLOCK/REVIEW cho key lạ thay vì copy nguyên unknown fields.

## 12. Unstructured data: free text, PDF, ảnh và audio

**Static masking structured columns không tự làm sạch unstructured data**. Một support ticket có thể chứa tên/địa chỉ trong customerMessage, ảnh chụp màn hình lộ số tài khoản, PDF có text layer, metadata file hoặc audio ghi âm tên người dùng.

| Tài sản | Vùng chứa dữ liệu nhạy cảm | Yêu cầu xử lý |
| --- | --- | --- |
| **Free text** | Email/phone/địa chỉ/giấy tờ, nội dung sức khỏe, secret dán vào mô tả | Phát hiện context và redaction hoặc thay text synthetic. |
| **PDF** | Visible text, embedded text, annotations, XMP metadata, attachments, revisions | Redact thật, loại metadata/embedded objects, xuất bản PDF mới và verify. |
| **Ảnh/screenshot** | Pixel có thông tin nhận diện, QR/barcode, EXIF/GPS | Làm mờ/che xóa vùng đúng cách, xử lý metadata, verify visual. |
| **OCR output** | Text được trích riêng từ ảnh/PDF | Mask/delete theo policy cả raw OCR lẫn document. |
| **Audio/video** | Giọng nói, tên, khuôn mặt, địa điểm, phụ đề/transcript | Xem có thể thay bằng synthetic sample hoặc loại bỏ hẳn không. |
| **Log/call trace** | Headers, URL query, request body, stack trace | Không export raw; structured fake events và scrub. |
| **Zip/office documents** | Embedded files, slide notes, comments, hidden sheets | Kiểm kê và xử lý cả nội dung ẩn và metadata. |

**Regex hữu ích để bắt pattern nhưng không đủ khẳng định không còn PII**: các con số không chuẩn, tên địa phương, lời kể tự do, dữ liệu trong ảnh và thuật ngữ miền nghiệp vụ có thể bị bỏ sót. Với dữ liệu không cấu trúc nhạy cảm, ưu tiên **loại khỏi bản copy** hoặc thay bằng mẫu synthetic khi chức năng cho phép; nếu cần giữ phải có pipeline xử lý và review phù hợp.

### Redaction không chỉ là “vẽ ô đen”

Với PDF, phủ hình chữ nhật lên đoạn chữ **có thể chỉ che hiển thị**, còn text gốc vẫn trích xuất được. Cần dùng quy trình redaction loại bỏ thực sự nội dung/layer/annotation liên quan, sau đó kiểm tra text extraction, rendering, attachments và metadata của bản đầu ra. Với ảnh, xử lý pixel và metadata; không tự tin vào thumbnail hiển thị nhỏ.

**Không đưa tài liệu nguồn nhạy cảm vào công cụ OCR/redaction bên ngoài chưa được phê duyệt** chỉ để thực hiện masking. Bước xử lý tạm vẫn là một luồng chia sẻ và cần data inventory, quyền, retention riêng.

## 13. Thời gian, vị trí và dữ liệu hiếm: nguy cơ tái nhận diện

Một dataset không có tên/email vẫn có thể liên kết tới cá nhân qua tổ hợp **thời gian chính xác, địa chỉ, vùng địa lý, nghề nghiệp, số lần giao dịch, loại sản phẩm hoặc một sự kiện hiếm**.

### Ví dụ

~~~text
Masked row:
  customerRef = C-opaque-A
  deliveryTime = 2026-11-27T23:58:41+07:00
  area = street-level location
  productCategory = very-rare-item
  orderCount = 1

Không có tên hay email, nhưng giao dịch hiếm + thời điểm + địa điểm
có thể đủ để đối chiếu nguồn bên ngoài trong một số bối cảnh.
~~~

### Kỹ thuật giảm chi tiết

- **Time generalization:** tháng/tuần thay timestamp chính xác nếu không cần test latency chi tiết.
- **Coherent date shift:** dịch cùng một khoảng cho chuỗi sự kiện để giữ khoảng thời gian và thứ tự.
- **Location generalization:** vùng/khu vực thay tọa độ hoặc địa chỉ tới từng nhà.
- **Bucketing:** chuyển tuổi/giá trị đơn sang khoảng có ý nghĩa cho use case.
- **Rare-value suppression:** loại/gộp nhóm có quá ít cá nhân theo tiêu chí được duyệt.
- **Sampling/synthetic replacement:** chọn mẫu hoặc thay dữ liệu hiếm bằng tình huống giả phù hợp khi có thể.

**Không có một ngưỡng nhóm hay số ngày dịch chung bảo đảm an toàn cho mọi dataset.** Phải xét khả năng liên kết với nguồn khác và bối cảnh người nhận.

### Giữ tính đúng của bài test

Nếu cần test điều kiện “đơn được giao sau khi thanh toán”, date shift phải giữ thứ tự. Nếu cần thử tính thuế/ngày làm việc, dịch ngày có thể thay day-of-week, holiday hoặc boundary month; nên tạo **synthetic edge cases** riêng thay vì giữ timestamp sản xuất thật.

## 14. Kiến trúc static masking từ nguồn tới dataset được duyệt

~~~mermaid
flowchart TD
    A["Business purpose + data owner + recipient"] --> B["Approved extraction scope"]
    C["Inventory, labels, categories, relationships"] --> B
    B --> D["Authorized source-of-record access"]
    D --> E["Isolated trusted masking boundary"]
    F["Versioned masking rules + secret vault"] --> E
    E --> G["Select rows and fields, build mapping"]
    G --> H["Static transform: drop, replace, generalize, redact"]
    H --> I["Validate schema, FK, utility, privacy risks"]
    I --> J{"Checks PASS?"}
    J -->|Không| K["Quarantine / destroy unsafe output + review"]
    J -->|Có| L["Approve dataset manifest + classification"]
    L --> M["Publish masked copy to scoped environment"]
    M --> N["Access controls, egress restrictions, TTL/retention"]
    N --> O["Audit + reconciliation + disposition"]
    E --> P["Raw staging cleanup + evidence"]
    I --> Q["Metadata-only verification report"]
~~~

**Ranh giới quan trọng nằm trước bước publish.** Không được copy raw database sang môi trường test, rồi hi vọng một job chạy sau đó sẽ che hết giá trị. Nếu job crash hoặc có người đọc giữa chừng, dữ liệu đã thoát ra môi trường ít tin cậy.

### Ba ranh giới cần bảo vệ

1. **Extract boundary:** chỉ đọc source rows/fields đã được phê duyệt; không xuất toàn bảng để xử lý ở laptop.
2. **Transform boundary:** nơi masking job có thể nhìn plaintext phải có IAM, storage, audit và thời hạn phù hợp với độ nhạy cao nhất của nguồn.
3. **Publish boundary:** chỉ output đã được kiểm tra, với nhãn/phạm vi/recipient và policy version rõ ràng, mới được đưa vào nơi tiêu thụ.

Job xử lý phải **fail closed** nếu thiếu classification hoặc một field mới chưa có rule. Không tạo file tạm rồi cho tải trước khi privacy/quality validation hoàn tất.

## 15. Policy-as-data cho static masking

YAML sau là **mẫu chính sách minh họa**, không phải schema tự chạy của một công cụ nào. Mọi trạng thái APPROVED hoặc input nguồn đều cần đối chiếu hệ thống quản trị thực, không coi string trong file là phê duyệt.

~~~yaml
staticMaskingPolicy:
  policyId: SUPPORT_ORDER_TEST_SNAPSHOT
  version: "3.0"
  ownerRole: qa_data_owner
  privacyReviewerRole: privacy_governance
  securityReviewerRole: data_security
  approvalState: APPROVED
  labelVocabularyRef: DATA_LABELS@2.0
  allowedPurposeRef: ORDER_FLOW_REGRESSION

  source:
    sourceOfRecordRefs: [customer-service, order-service, support-service]
    authorizedExtractionRef: QA_SCOPED_EXTRACT
    snapshotConsistencyRef: APPROVED_SNAPSHOT_BOUNDARY
    maxInputSensitivityRef: RESTRICTED
    unknownColumnAction: BLOCK_AND_REVIEW

  destination:
    recipientRef: internal-qa-team
    environmentRef: isolated-qa-sandbox
    targetClassificationRef: REVIEW_AFTER_MASKING
    prohibitPublicSharing: true
    prohibitOutboundRealNotifications: true
    allowRawSourceMappingsInOutput: false

  transforms:
    - fieldPath: customers.customerRef
      action: MAP_OPAQUE_PER_DATASET
      mappingScopeRef: QA_CUSTOMER_RELATION_MAP
    - fieldPath: customers.displayName
      action: REPLACE_SYNTHETIC
      generatorRef: NON_REALISTIC_TEST_NAMES
    - fieldPath: customers.email
      action: REPLACE_SYNTHETIC
      generatorRef: UNIQUE_RESERVED_TEST_EMAILS
    - fieldPath: customers.phone
      action: DROP
    - fieldPath: orders.customerRef
      action: REFERENCE_MAPPING
      mappingScopeRef: QA_CUSTOMER_RELATION_MAP
    - fieldPath: orders.orderRef
      action: MAP_OPAQUE_PER_DATASET
      mappingScopeRef: QA_ORDER_RELATION_MAP
    - fieldPath: orders.createdAt
      action: COHERENT_DATE_SHIFT
      datePolicyRef: QA_TEMPORAL_CONSTRAINTS
    - fieldPath: support.customerMessage
      action: REPLACE_WITH_APPROVED_SYNTHETIC_TEXT
    - fieldPath: support.attachmentRefs
      action: OMIT_UNLESS_SEPARATELY_APPROVED
    - fieldPath: security.apiToken
      action: DROP

  controls:
    transformWithinTrustedBoundary: true
    ephemeralRawStagingPolicyRef: QA_TRANSFORM_STAGING
    secretVaultRef: MASKING_KEY_VAULT
    enforceFieldAllowlist: true
    preserveApprovedRelationships: true
    restrictEgressUntilVerified: true
    noRawPayloadLogging: true

  verification:
    structuralSchemaTestsRef: QA_SNAPSHOT_SCHEMA_TESTS
    referentialIntegrityTestsRef: QA_RELATIONSHIP_CHECKS
    sensitiveContentScanRef: QA_PII_AND_SECRET_SCANNER
    reidentificationReviewRef: QA_REIDENTIFICATION_ASSESSMENT
    utilityTestsRef: ORDER_FLOW_REGRESSION_TESTS
    manualReviewRequiredOnUnknownUnstructuredData: true

  lifecycle:
    retentionPolicyRef: QA_MASKED_SNAPSHOT_RETENTION
    expirationTriggerRef: QA_TEST_CYCLE_COMPLETED
    outputCopyLineageRef: QA_MASKED_SNAPSHOT_COPIES
    rawStagingDispositionRef: TRANSFORM_STAGING_DISPOSITION
    downstreamDeleteVerificationRef: QA_SNAPSHOT_CLEANUP

  reapprovalTriggers:
    - new_sensitive_field_or_nested_path
    - new_source_table_or_attachment
    - new_recipient_or_environment
    - change_in_purpose_or_join_scope
    - masking_rule_or_secret_scope_changed
    - reidentification_risk_increased
    - retention_or_copy_lifecycle_changed
~~~

Một rule **DROP** phải được hiểu là “không xuất field đó” tại publish boundary, không phải chỉ gán placeholder trong UI. Một rule **REPLACE_SYNTHETIC_TEXT** phải có nguồn mẫu synthetic, kiểm tra trường hợp multilingual/unicode và tránh lấy nguyên câu của người dùng làm template.

### Field và record scope phải đi cùng nhau

Không cần export mọi ticket rồi mask text nếu bài test chỉ cần vài trường hợp edge-case. Hãy **giảm số hàng trước**, sau đó **chọn cột**, rồi thực hiện transform. Càng ít dữ liệu phải giải mã/đọc, càng ít bề mặt rủi ro của chính job masking.

## 16. Mã giả workflow masking có bước phê duyệt

~~~text
function createMaskedSnapshot(request, caller):
    assertAuthorizedMaskingOperator(caller)
    policy = trustedPolicyRegistry.getApprovedActivePolicy(request.policyRef)
    if policy is null:
        return BLOCKED("UNKNOWN_POLICY")

    assertRecipientPurposeAndEnvironmentAllowed(
        caller, request.recipient, request.purpose, request.target, policy
    )
    assets = trustedCatalog.resolveAuthorizedSources(policy.source)
    if assets.haveUnknownColumnsOrLabels():
        return BLOCKED("SOURCE_SCHEMA_NEEDS_REVIEW")

    isolatedWorkspace = trustedMaskingWorkspace.create(
        highestSourceSensitivity = assets.highestSensitivity,
        strictlyScopedReader = caller,
        noUnapprovedEgress = true
    )

    try:
        scopedRows = trustedSoR.extractOnlyApprovedRowsAndFields(
            policy.source.authorizedExtractionRef
        )
        mapping = isolatedWorkspace.createEphemeralRelationshipMapping(
            policy.transforms, trustedSecretVault
        )

        output = staticMaskingEngine.transform(
            scopedRows,
            mapping,
            rules = policy.transforms,
            onUnknownField = "BLOCK"
        )
        report = verifiedMaskingChecks.run(
            output,
            checks = policy.verification,
            includeSensitiveSamplesInReport = false
        )
        if not report.allRequiredChecksPass():
            isolatedWorkspace.quarantineAndDestroyUnsafeOutput()
            auditMetadataOnly("MASKING_VALIDATION_FAILED", report.reasonCodes)
            return BLOCKED("VALIDATION_FAILED")

        publication = trustedPublisher.publishAtomically(
            output,
            destination = policy.destination,
            manifestRef = report.manifestRef,
            enforceDestinationControls = true
        )
        safeAudit("MASKED_SNAPSHOT_PUBLISHED", publication.reference)
        registerCopyLineageAndRetention(publication, policy.lifecycle)
        return publication.reference
    finally:
        isolatedWorkspace.disposeRawAndMappingMaterialAsApproved()
        verifyStagingCleanupOrRaiseIncident()
~~~

**Đây là mã giả kiến trúc**, không phải chương trình chạy thật. Production phải xử lý việc policy thay đổi giữa job, transaction/snapshot consistency, crash recovery, partial publish, rate limits, quyền đọc source, secret memory, thời hạn cleanup và công việc không thể rollback. **Không ghi raw sourceRef, email, số điện thoại hay mapping đầy đủ trong validation report**.

### Hai kiểu thất bại cần tách

- **Transform/validation failure:** không publish output, quarantine trong vùng tin cậy và xử lý dữ liệu tạm theo quy trình.
- **Publication/lifecycle registration failure:** không để một dataset “mồ côi” được sử dụng khi chưa có owner, retention và access policy. Cần cơ chế staging/publish atomic hoặc compensation có thể kiểm chứng.

## 17. Ví dụ SQL: tạo bản copy tĩnh giữ quan hệ bằng mapping

Đoạn PostgreSQL dưới đây minh họa cách **thay customerRef/orderRef bằng mã giả nhất quán ngay trong một lần export**, không xuất email thật và không sửa bảng nguồn. Các view giả định approved_extract.* là nguồn **đã giới hạn rows/fields bằng quyền và purpose**; schema isolated_masking_stage là vùng đích bị cô lập, **chưa được publish cho môi trường test** cho tới khi kiểm chứng.

~~~sql
-- Chạy dưới một workload đã được phê duyệt,
-- kết nối và database role riêng trong vùng masking tin cậy.
-- gen_random_uuid() cần được hỗ trợ theo phiên bản PostgreSQL đang dùng.
BEGIN;

-- Mapping chỉ sống trong giao dịch/vùng tin cậy.
CREATE TEMP TABLE customer_id_map ON COMMIT DROP AS
SELECT
    scoped.customer_ref AS source_customer_ref,
    gen_random_uuid()::text AS fake_customer_ref
FROM (
    SELECT DISTINCT customer_ref
    FROM approved_extract.customers
) AS scoped;

CREATE UNIQUE INDEX ON customer_id_map(source_customer_ref);
CREATE UNIQUE INDEX ON customer_id_map(fake_customer_ref);

CREATE TEMP TABLE order_id_map ON COMMIT DROP AS
SELECT
    scoped.order_ref AS source_order_ref,
    gen_random_uuid()::text AS fake_order_ref
FROM (
    SELECT DISTINCT order_ref
    FROM approved_extract.orders
) AS scoped;

CREATE UNIQUE INDEX ON order_id_map(source_order_ref);
CREATE UNIQUE INDEX ON order_id_map(fake_order_ref);

-- Chỉ cột được duyệt. Email giả duy nhất thuộc
-- domain reserved dành cho ví dụ.
CREATE TABLE isolated_masking_stage.customers AS
SELECT
    cm.fake_customer_ref AS customer_ref,
    'Synthetic Customer' AS display_name,
    'case-' || replace(cm.fake_customer_ref, '-', '') ||
        '@example.test' AS email,
    c.account_state
FROM approved_extract.customers AS c
JOIN customer_id_map AS cm
  ON cm.source_customer_ref = c.customer_ref;

-- Cùng mapping cho FK customer_ref ở bảng đơn hàng.
-- Ngày/giá trị vẫn phải review rủi ro liên kết và mục đích.
CREATE TABLE isolated_masking_stage.orders AS
SELECT
    om.fake_order_ref AS order_ref,
    cm.fake_customer_ref AS customer_ref,
    o.delivery_status,
    date_trunc('month', o.created_at) AS created_month,
    o.order_total_band
FROM approved_extract.orders AS o
JOIN order_id_map AS om
  ON om.source_order_ref = o.order_ref
JOIN customer_id_map AS cm
  ON cm.source_customer_ref = o.customer_ref;

-- Đặt constraint/verification trước khi publish dữ liệu.
-- COMMIT chỉ kết thúc transaction trong vùng isolated staging;
-- bước approval/publish vẫn phải chạy riêng.
COMMIT;
~~~

### Điều ví dụ làm được và chưa làm được

**Làm được:** thay ID ở hai bảng bằng mapping chung, không giữ phone/email gốc, giảm độ chi tiết thời gian, giữ relationship để test JOIN. **ON COMMIT DROP** khiến temp mapping hết vòng đời khi transaction kết thúc nếu cơ chế hoạt động đúng theo DB; **không tự chứng minh mọi bản temp/WAL/backup được xóa an toàn**.

**Chưa bảo đảm:** source subset được duyệt thật; mọi giá trị account_state, delivery_status hay order_total_band an toàn khi kết hợp; foreign keys, uniqueness và schema đang khớp; dữ liệu unstructured được xử lý; bản đích không bị đọc trước khi QA; mọi staging/backup đã được dọn. Cần bổ sung validation, access control, error handling và publish gating.

Không tái sử dụng một cặp UUID nguồn–giả ở mọi dự án nếu điều đó cho phép correlation ngoài purpose. Ở ví dụ này mapping có hiệu lực **trong một snapshot**; khi tạo snapshot khác, ID có thể khác và không thể JOIN chéo nếu không có quyết định quản trị riêng.

### Truy vấn xác minh quan hệ sau masking

~~~sql
-- Kết quả kỳ vọng: 0 orphan orders trong phạm vi test được duyệt.
SELECT count(*) AS orphan_order_count
FROM isolated_masking_stage.orders AS o
LEFT JOIN isolated_masking_stage.customers AS c
  ON c.customer_ref = o.customer_ref
WHERE c.customer_ref IS NULL;

-- Kiểm tra email không nằm ngoài domain giả.
SELECT count(*) AS unexpected_email_count
FROM isolated_masking_stage.customers
WHERE email NOT LIKE '%@example.test';

-- Kiểm tra trùng mã khách sau transform.
SELECT customer_ref, count(*) AS duplicate_count
FROM isolated_masking_stage.customers
GROUP BY customer_ref
HAVING count(*) > 1;
~~~

Các truy vấn chỉ kiểm tra một số **tính chất cấu trúc**. Chúng không chứng minh dữ liệu đã được ẩn danh, không phát hiện PII trong field khác và không thay được đánh giá nguy cơ tái nhận diện.

## 18. Phân quyền cho nguồn, masking worker và đích sử dụng

Một lỗi kiến trúc phổ biến là cấp **production read role** cho tất cả người dùng QA vì “dataset sau cùng sẽ được mask”. Quyền đọc nguồn phải nằm ở workload riêng, không lan sang người sử dụng đích.

| Chủ thể | Quyền nên cân nhắc | Không nên mặc định có |
| --- | --- | --- |
| **Masking worker** | Đọc đúng source rows/fields, gọi secret vault theo policy, ghi isolated staging | Quyền đọc toàn bộ SoR, gọi export tới Internet bất kỳ. |
| **Privacy/data owner** | Phê duyệt purpose, source scope, transform rules, recipient | Truy cập raw mọi trường chỉ vì là reviewer. |
| **QA engineer** | Đọc bản đã mask/được phê duyệt, chạy test | Production SELECT hoặc mapping vault. |
| **CI pipeline** | Nhận fixture có scope, chạy test, dọn artifact | Production KMS grants, token hoặc quyền tải snapshot nguồn. |
| **External vendor** | Bản subset đã mask theo hợp đồng và purpose | Raw source, mapping, khả năng giải mã hoặc onward share tự do. |
| **Security auditor** | Evidence: policy version, job status, kiểm thử, scope | Log raw dataset hoặc bảng source→masked đầy đủ. |
| **Operations** | Thu hồi/dọn bản sao theo retention, xử lý sự cố | Query plaintext chỉ để dọn dữ liệu. |

**Isolated masking workspace** nên bảo vệ ở mức phân loại cao nhất của đầu vào đến khi xác minh thành công. Không hạ quyền bucket ngay khi job chạy được 50%, vì vẫn có thể còn file raw, temp hoặc output chưa được kiểm chứng.

### Tách service identity và môi trường

- Production SoR reader có quyền **read-only trong approved extract view**, không cấp quyền sửa nguồn.
- Secret mapping và key vault có quyền encrypt/derive riêng theo purpose; test runtime không có quyền đó.
- Target staging/private output có policy **deny direct download until approved**.
- Chỉ publisher tin cậy mới chuyển bản hoàn tất sang môi trường nhận đã duyệt.
- Không cho build logs, screenshots và test failure artifacts tự chứa raw data từ trước masking.

## 19. Bảo vệ raw staging và giới hạn thời gian tồn tại

Static masking thường phải nhìn thấy dữ liệu gốc trong một vùng được kiểm soát. **Chính vùng này là điểm rủi ro cao**, ngay cả khi sản phẩm đầu ra được mask tốt.

### Quy trình staging an toàn

1. **Giảm dữ liệu trước extract:** dùng source query/view đã được duyệt, chỉ tập hàng/cột cần.
2. **Ưu tiên stream/transform trong vùng tin cậy:** tránh đổ raw file ra laptop hoặc thư mục dùng chung.
3. **Nếu cần temporary storage:** mã hóa, phân quyền, hạn lưu, inventory và cơ chế cleanup rõ.
4. **Tách raw staging khỏi masked candidate:** mọi output trước validation có trạng thái chưa được chia sẻ.
5. **Không ghi raw vào logs, traces, error monitoring, dead-letter payloads hoặc crash dumps** ngoài scope xử lý đã được phê duyệt.
6. **Dọn artifacts khi thành công và thất bại:** bao gồm temp files, object versions, queue/retries, data preview.
7. **Kiểm tra dọn thực tế:** có evidence, xử lý trường hợp cleanup failed và dữ liệu sao lưu/bản chụp.

**Không chỉ dùng tên file mask-output.csv để tin rằng dữ liệu đã an toàn**. Pipeline có thể lỗi ở cột mới hoặc rò rỉ trong file trung gian. Trạng thái output phải dựa vào verification result gắn với đúng snapshot/schema/policy version.

### Crash và retry

Nếu worker chết sau khi ghi một nửa bản copy, retry không được publish trùng, không lộ file thiếu masking và không phát tán bảng mapping. Có thể dùng **jobId, isolated workspace, staging manifest, atomic publish và idempotent cleanup**. Khi metadata/policy thay đổi giữa quá trình, cần đánh giá lại hoặc abort theo logic được phê duyệt.

## 20. Kiểm chứng utility: dataset vẫn kiểm thử được không?

Một bản đã giảm nguy cơ lộ nhưng không thể chạy ứng dụng **không đạt mục đích**; tuy nhiên việc giữ nguyên dữ liệu thật để qua bài test cũng không chấp nhận được. Cần thiết kế quality gates theo **năng lực cần test**.

| Nhóm kiểm chứng | Ví dụ |
| --- | --- |
| **Schema/type** | Đúng số cột cho contract, kiểu dữ liệu, enum, NOT NULL. |
| **Unique constraints** | Email giả và PK không trùng; collision xử lý đúng. |
| **Referential integrity** | Orders.customerRef tham chiếu customers; ticketRef/orderRef hợp lệ. |
| **Business invariants** | PAYMENT_CONFIRMED trước FULFILLED, trạng thái không trái workflow. |
| **Date semantics** | createdAt không sau completedAt, SLA intervals hợp lý, timezone an toàn. |
| **Distribution** | Nếu test hiệu năng cần số lượng/order size theo vùng, biến đổi không bóp méo ngoài giới hạn. |
| **Null/missing patterns** | Các nhánh bắt buộc/optional của form vẫn có coverage. |
| **Edge cases** | Unicode, tên dài, địa chỉ quốc tế, nhiều item, return/refund, split order. |
| **Search/filters** | Các truy vấn được duyệt hoạt động với synthetic/index đã mask. |
| **Integration contracts** | API/webhook/test email/payment sandbox không truy cập production recipients. |
| **Reproducibility** | Có test manifest/seed khi cần, không sử dụng global secret để mọi project dễ JOIN. |

### Những tính chất không nên “giữ nguyên”

Không cần bảo toàn **chính xác lịch mua của từng người**, **địa chỉ thật**, **thời điểm vào viện hiếm**, hay **chuỗi free text riêng tư** để kiểm thử login UI. Chỉ giữ **đặc điểm thống kê hoặc quan hệ cần cho nhiệm vụ**, không giữ thông tin nhận diện vì “tính thực tế”.

### Ví dụ acceptance criteria

~~~text
QA snapshot acceptance:
  - 100% required schema checks PASS
  - orphan foreign-key rows = 0
  - production outbound credentials = 0
  - non-allowlisted fields in output = 0
  - required synthetic email domain invariant PASS
  - sensitive content scan + manual exceptions reviewed
  - reidentification risk review APPROVED_FOR_TARGET_SCOPE
  - lineage, owner, TTL/retention and access controls registered

Không diễn giải "100% scan PASS" như bảo đảm PII đã mất tuyệt đối.
~~~

Mục tiêu về coverage và ngưỡng riêng tư phải được xây theo policy thật và khả năng scanner. Trường hợp UNKNOWN hoặc scanner không hỗ trợ một định dạng file không được coi là PASS ngầm.

## 21. Kiểm chứng privacy: không chỉ tìm regex của email/phone

**Privacy verification** nên kết hợp automated checks và đánh giá bối cảnh:

| Phép kiểm | Phát hiện được gì? | Giới hạn |
| --- | --- | --- |
| **Allowlist diff** | Field/nested path nào không được xuất theo policy | Nếu classification của field bị sai từ đầu, chỉ check tên không đủ. |
| **Pattern scanning** | Email, số điện thoại, ID theo một số mẫu, keys/secrets có dạng nhận diện | Format lạ, đoạn free text và ảnh có thể lọt. |
| **Sampled/manual review** | Dữ liệu ngữ cảnh, văn bản, file có trường hợp đặc biệt | Người review phải có quyền, không tạo thêm bản copy của mẫu. |
| **Uniqueness analysis** | Hàng có tổ hợp thuộc tính duy nhất hoặc hiếm | Không chứng minh được cá nhân thật đã bị nhận diện. |
| **Linkability evaluation** | Cùng mã/biến có thể nối qua datasets và nguồn ngoài | Khó biết mọi nguồn bên nhận có thể có. |
| **Join/relationship tests** | Giữ các quan hệ nghiệp vụ được cho phép | Quan hệ quá chi tiết cũng có thể lộ profile. |
| **Out-of-band egress test** | Dữ liệu thật có đi qua email, SMS, HTTP, telemetry? | Cần kiểm thử đường runtime thực tế, không chỉ scan file. |
| **Recipient risk review** | Ai nhận, có kiến thức phụ trợ nào, chia sẻ tiếp được không | Thay người nhận có thể đổi kết luận. |

### Tại sao khử trực tiếp identifier chưa đủ?

Giả sử dataset giữ ngày/giờ giao hàng chính xác, mã bưu chính rất hẹp và loại sản phẩm hiếm. Không có name/phone nhưng người có một nguồn dữ liệu phụ có thể liên kết giao dịch đó với khách hàng. Tương tự, giữ customer graph độc đáo có thể đủ liên kết dù các ID đã được thay UUID.

**Không có một tiêu chí đơn lẻ như k-anonymity tự chứng minh anonymization**, đặc biệt khi dữ liệu nhạy cảm vẫn suy luận được trong nhóm hoặc nhiều bản extract có thể so sánh. Tùy mục đích phải xem xét uniqueness, linkability, inference, khả năng người nhận truy cập nguồn phụ và tác động nếu bị nhận diện.

### Khi kết quả có rủi ro cao

Có thể **giảm số hàng, gộp vùng/thời gian, loại trường hiếm, thay các hàng đặc thù bằng synthetic scenarios, giảm khả năng JOIN xuyên dự án hoặc không phát hành dataset**. Nếu người nhận chỉ cần KPI, dùng **aggregate** thay row-level masked data.

## 22. Static masking và xử lý dữ liệu không thể mask đáng tin cậy

Không phải mọi cột/file đều có thể “mask đại” mà giữ đủ ý nghĩa:

| Tình huống | Hướng xử lý an toàn |
| --- | --- |
| File đính kèm PDF có text layer/annotations | True redaction với kiểm chứng đầy đủ, hoặc loại khỏi dataset nếu không cần. |
| Ảnh tài liệu nhận dạng | Dùng synthetic document images; tránh copy ảnh thật chỉ để test file upload. |
| Ticket chứa mô tả sức khỏe/free text đa ngôn ngữ | Prefer synthetic text theo scenario; không dựa một regex để khẳng định sạch. |
| Audio/video có giọng nói/khuôn mặt | Synthetic media hoặc loại asset; yêu cầu review chuyên biệt nếu giữ. |
| Payload protobuf/binary/custom format chưa có parser | Block xuất, cung cấp decoder được duyệt hoặc thay fixture giả. |
| Credential trong file cấu hình | Loại, revoke/rotate nếu có khả năng đã lộ, không giữ bản mask vài ký tự. |
| Unknown field được thêm trong nested JSON | Fail closed đến khi phân loại và bổ sung rule. |
| Dataset hiếm/nhỏ gồm vài khách đặc biệt | Không cung cấp raw row-level copy chỉ vì thay ID; gộp hoặc synthetic. |

**Scanner bỏ qua một định dạng vì không đọc được** là trạng thái **INCOMPLETE/UNKNOWN**, không phải NOT_FOUND. Phải lưu coverage theo file type và có biện pháp với tài sản chưa được xử lý.

## 23. Versioning, schema drift và masking drift

Masking pipeline có thể an toàn hôm nay nhưng lộ dữ liệu sau khi schema, nguồn, rule hoặc môi trường đích thay đổi.

| Thay đổi | Ví dụ | Cách quản trị |
| --- | --- | --- |
| **Field mới** | Orders thêm recipientIdentityNumber | Unknown field BLOCK, classification & necessity review. |
| **Field đổi nghĩa** | contactRef chuyển từ token tới plaintext phone | Re-evaluate transform và API contract. |
| **Source relationship đổi** | Customer split/merge, order chuyển owner | Update mapping logic, FK and lineage tests. |
| **Nested JSON mới** | support.extra.deviceId | Path scanner/allowlist và review. |
| **Model/ETL mới** | AI summary lưu nội dung gốc | Reassess derived data và log copy. |
| **Purpose/recipient mới** | QA copy đưa sang external vendor | Review re-identification, third-party scope và retention. |
| **Masking key/domain đổi** | Dùng secret khác hoặc join chéo datasets | Versioned mapping, collision và access review. |
| **Test framework update** | Bật snapshot-on-failure/debug dumps | Egress/retention tests, chống lưu sensitive payload. |
| **Source label được nâng** | INTERNAL thành RESTRICTED | Reassess source/destination classification, grants và existing copies. |
| **New compliance restriction** | Thay đổi nghĩa vụ cho loại dữ liệu | Review bản hiện có và release gate cho bản mới. |

### Masking manifest cần ghi

~~~json
{
  "snapshotRef": "qa-snapshot-2026-11",
  "purposeRef": "ORDER_FLOW_REGRESSION",
  "sourceManifestRef": "approved-extract-21",
  "sourceSchemaVersion": "7",
  "labelVocabularyRef": "DATA_LABELS@2.0",
  "maskingPolicyRef": "SUPPORT_ORDER_TEST_SNAPSHOT@3.0",
  "mappingDomainRef": "QA_RUN_DOMAIN_21",
  "validationEvidenceRef": "mask-validation-21",
  "privacyReviewRef": "qa-risk-review-21",
  "recipientRef": "internal-qa-team",
  "classificationState": "APPROVED_FOR_SCOPED_QA",
  "retentionPolicyRef": "QA_MASKED_SNAPSHOT_RETENTION",
  "copyLineageRef": "QA_SNAPSHOT_COPIES"
}
~~~

Manifest **không chứa source customerRef, raw field values, secrets hoặc bảng mapping**. ID tham chiếu có thể vẫn nhạy cảm nếu cho phép liên kết, nên chính manifest cũng cần scope quyền và retention.

### Rollback và tái chạy

Nếu rollback pipeline về phiên bản trước không biết field mới, **không được tự cho xuất dữ liệu chưa biết**. Re-run với policy mới phải gắn snapshotRef mới và đối soát bản cũ; không tự để nhiều phiên bản dataset lộ ra nơi nhận.

## 24. Retention, xóa và quyền của chủ thể dữ liệu

**Masked snapshot có vòng đời riêng**, không phải mặc định giữ mãi vì “đã không còn PII”. Trong nhiều tình huống bản sao vẫn có thể liên kết đến cá nhân, do đó vẫn cần purpose, owner, access và retention phù hợp.

| Dữ liệu/bản sao | Trigger và disposition cần xét |
| --- | --- |
| **Raw SoR** | Retention của record class và mục đích nghiệp vụ tại nguồn. |
| **Raw extraction workspace** | Kết thúc masking job, job failed/aborted, hoặc rule tạm được duyệt. |
| **Mapping table/secret** | Hết mục đích JOIN/reproducibility và điều kiện kiểm chứng; tách vòng đời với masked output. |
| **Masked QA snapshot** | Kết thúc chu kỳ test/project hoặc thời điểm theo policy đã duyệt. |
| **CI artifacts/logs** | Hết job, giới hạn thời gian và cleanup artifacts. |
| **QA database backups** | Lịch snapshot/rotation riêng, restore restrictions. |
| **Vendor copy** | Thỏa thuận recipient scope, mục đích, thời điểm kết thúc và evidence. |
| **Analytics/feature dataset** | Purpose, version và dữ liệu dẫn xuất còn liên kết được hay không. |

Một **yêu cầu correction/deletion hợp lệ** có thể ảnh hưởng bản nguồn và các bản đã mask còn liên kết được. Cần có data lineage và đánh giá theo quy định/khả năng kỹ thuật, không tự tuyên bố rằng bản masked đã ra ngoài phạm vi mọi nghĩa vụ.

### Khi nào cần giữ mapping?

Một số bài test cần cùng pseudonym giữa nhiều bảng hoặc qua những bản cập nhật nhỏ. Nếu giữ mapping, nó là **dữ liệu có tính liên kết cao**, cần secret vault/ACL, TTL và mục đích giới hạn. Nếu không còn cần nối ngược, loại mapping theo quy trình sẽ giảm rủi ro; nhưng việc loại mapping **không tự biến phần còn lại thành ẩn danh** nếu tổ hợp thuộc tính vẫn nhận diện được.

### Retention không chỉ dựa nhãn

Nhãn sensitivity giúp chọn mức bảo vệ; **retention trigger** và thời hạn đến từ purpose, record class, nghĩa vụ và sự kiện nghiệp vụ. Masking không được tự reset thời gian lưu của hồ sơ nguồn, cũng không tự cộng thêm một thời hạn dài mỗi lần job refresh bản QA.

## 25. Chia sẻ bản đã mask cho bên thứ ba

Nếu người nhận là vendor, đối tác triển khai, nhà cung cấp AI hoặc bên kiểm thử bên ngoài, cần xem **third-party scope** cho chính dataset sau masking.

### Những câu hỏi trước khi chuyển

1. Bên nhận có thật sự cần **row-level masked data**, hay aggregate/synthetic contract là đủ?
2. Những trường và quan hệ nào phục vụ tác vụ được phê duyệt?
3. Có **free text, ảnh, PDF, tokens hoặc metadata** mà quy trình mask chưa xử lý?
4. Bên nhận có thể liên kết dataset với **nguồn công khai hay dataset khác** để tái nhận diện không?
5. Có dùng cùng pseudonym ở nhiều đợt giao, làm phát sinh tracking ngoài purpose?
6. Hệ thống gửi file/API có chứng minh đã chạy **đúng mask policy version** không?
7. Có điều kiện về onward sharing, subprocessors, vùng lưu, retention và delete/return không?
8. Có bản copy trong email, portal, object storage, logs, downloads hay backup của vendor?
9. Nếu xuất hiện field mới hoặc incident, có đường thu hồi bản đã gửi và thông báo thay đổi?

**NDA hoặc TLS không thay thế masking và necessity test.** Ngược lại, bản đã mask cũng không thay thế contract, recipient authentication hoặc quyền export. Với những dataset vẫn có nguy cơ liên kết người, phải quản lý như dữ liệu còn cần bảo vệ.

### Ví dụ egress gate

~~~text
if not dataset.hasVerifiedMaskManifest:
    DENY_EXPORT
if dataset.policyVersion != approvedRecipientContract.policyVersion:
    REQUIRE_REVIEW
if dataset.includesUnapprovedColumnsOrUnstructuredFiles:
    DENY_EXPORT
if recipient.purpose != approvedDatasetPurpose:
    DENY_EXPORT
if not dataset.retentionAndCopyLineageRegistered:
    DENY_EXPORT

else:
    publishViaApprovedChannelWithRecipientBinding()
    recordDeliveryEvidenceWithoutRawPayload()
~~~

Không coi thông tin do client gửi như datasetMaskVerified=true là bằng chứng; egress gate phải dựa manifest được ký/kiểm chứng trong hệ thống tin cậy hoặc cơ chế tương đương.

## 26. Backup, restore, archive và các bản sao phụ

Một snapshot QA đã mask vẫn có thể bị nhân bản tới backup, filesystem cache, artifact store, dev laptop, screenshot, support ticket và object versions. **Điều khó nhất có thể không phải mask một lần, mà là biết dataset được tạo thêm bao nhiêu bản**.

| Bản sao | Nguy cơ còn lại | Kiểm soát |
| --- | --- | --- |
| **Masked database snapshot** | Dữ liệu liên kết hoặc hiếm vẫn nhận diện | Classification, ACL và retention theo đích. |
| **Backup/replica** | Bản cũ còn sau khi test dataset bị xóa | Lifecycle, key policy, restore review và đối soát. |
| **CI build artifacts** | Job fail đính kèm dump DB hoặc screenshot dữ liệu | Artifact allowlist, masking, TTL và không log raw. |
| **Developer laptop** | File CSV tồn tại ngoài inventory | Không cho download tùy tiện; controlled test environments. |
| **Notebook/BI extract** | Một analyst tái xuất row-level data | Approval, output controls, share scope, retention. |
| **Support/issue tracker** | Ảnh chụp chứa text chưa được mask | Review attachments và dữ liệu đính kèm lỗi. |
| **Vendor storage** | Partner sao chép tiếp hoặc dùng lại | Recipient register, attestations, deletion evidence và exceptions. |
| **Old raw staging** | Bản chưa mask lưu khi job crash | Workspace cleanup, object versioning checks, incident escalation. |

### Restore một snapshot cũ

Restore không được xem là “an toàn vì đây là bản masked” nếu bản đó:

- được tạo bằng policy cũ bỏ sót field đã phát hiện nhạy cảm;
- chứa pseudonym còn liên kết được và đã hết purpose/retention;
- khôi phục quyền, credentials hoặc outbound endpoints nguy hiểm;
- làm sống lại dataset đã được xử lý theo quyết định hợp lệ;
- thiếu manifest để biết schema/label/masking policy.

Vì vậy cần **revalidate hoặc quarantine sau restore** trước khi cho developer/vendor dùng, và áp lại chính sách dữ liệu hiện hành theo quyết định có thẩm quyền.

## 27. Metrics và vận hành static masking

| Metric | Ý nghĩa | Tình huống cần điều tra |
| --- | --- | --- |
| **Masking coverage** | Tỷ lệ columns/paths/assets trong approved scope có quyết định mask/drop/keep | Unknown fields chưa phân loại. |
| **Unmasked sensitive findings** | Số trường/mẫu nhạy cảm phát hiện trong output | PII scanner hoặc manual review còn finding chưa xử lý. |
| **Unstructured coverage** | Tỷ lệ files/formats/OCR layers thực sự được kiểm tra | Unsupported PDF hoặc binary file bị bỏ qua. |
| **Referential integrity pass rate** | Quan hệ cần test vẫn hợp lệ | Orphan FKs và mapping collision. |
| **Business utility test pass rate** | Các test nghiệp vụ đủ chạy trên dataset | Developer xin dùng raw vì fixture chưa tốt. |
| **Re-identification risk findings** | Rủi ro uniqueness/linkability/inference theo review | Nhóm hiếm hoặc Join chéo dataset. |
| **Raw staging age** | Thời gian raw source tồn tại trong vùng transform | Workspace sống lâu sau job. |
| **Unauthorized egress attempts** | Dataset chưa verify bị export | Bypass publish gate hoặc quyền quá rộng. |
| **Schema/masking drift** | Cột/JSON path/label thay đổi chưa có rule | Release mới lộ dữ liệu thừa. |
| **Cross-purpose linking** | Pseudonym được tái sử dụng ngoài scope | Mở rộng tracking và cơ hội tái nhận diện. |
| **Recipient copy coverage** | Số bản đã mask được kiểm kê theo người nhận | Bản download/backup chưa có owner. |
| **Overdue masked snapshots** | Bản copy đã hết retention nhưng chưa xử lý | Dữ liệu QA giữ quá lâu. |
| **Masking job failures** | Lỗi transform, validation, staging cleanup | Có raw files hoặc outputs dở dang. |
| **Sensitive outbound events in test** | Email/SMS/webhook ngoài môi trường sandbox | Test data giả vẫn kích hoạt liên lạc thật. |

**Đếm số cột bị thay không đủ:** một cột free text chứa nhiều giá trị cá nhân có thể nguy hiểm hơn mười cột đã được thay tên. Đánh giá phải xét **mức độ nhạy cảm, giá trị thông tin, recipient và khả năng liên kết**.

### Ví dụ audit metadata

~~~json
{
  "event": "static_masking_validation",
  "jobRef": "mask-run-21",
  "sourceManifestRef": "approved-extract-21",
  "maskingPolicyRef": "SUPPORT_ORDER_TEST_SNAPSHOT@3.0",
  "recipientRef": "internal-qa-team",
  "schemaVersion": "7",
  "fieldCoverageDecision": "PASS",
  "privacyReviewState": "APPROVED_FOR_SCOPE",
  "referentialIntegrity": "PASS",
  "rawStagingCleanup": "VERIFIED",
  "publicationState": "PUBLISHED",
  "retentionPolicyRef": "QA_MASKED_SNAPSHOT_RETENTION"
}
~~~

Chỉ ghi các trạng thái như VERIFIED khi có **bằng chứng phù hợp**; không tự sinh một object JSON với state PASS và xem đó là việc kiểm thử đã hoàn tất. Audit reference vẫn có thể liên kết đến dự án/người dùng nên cần quyền và retention.

## 28. Bộ kiểm thử static masking từ unit đến end-to-end

| Test scenario | Kết quả mong đợi |
| --- | --- |
| Schema nguồn thêm cột PII mới | Pipeline BLOCK/REVIEW thay vì auto-keep. |
| Nested JSON xuất hiện key contact | Field-path allowlist bắt được hoặc chặn unknown. |
| Một customer xuất hiện ở nhiều bảng | Pseudonym nhất quán đúng phạm vi, FK hợp lệ. |
| Hai customer khác nhau tạo mapping collision | Detector xử lý theo rule, không nhập nhằng danh tính. |
| Một email giả bị trùng | Unique constraint test thất bại, job không publish. |
| Placeholder email có thể nhận thư thật | Policy không cho dùng; thay domain/test sink an toàn. |
| Contact phone bị giữ trong một free-text field | Privacy scanner/review phát hiện hoặc chặn nguồn chưa rõ. |
| PDF chứa text layer sau khi vẽ hộp đen | Text extraction hoặc review phát hiện dữ liệu chưa xóa thật. |
| Ảnh có EXIF GPS | Metadata review xử lý hoặc loại file. |
| File upload không OCR đọc được | Trạng thái UNKNOWN, không phát hành như đã sạch. |
| Customer có giao dịch hiếm theo thời điểm/vùng | Re-identification review đánh giá và giảm chi tiết. |
| Cùng pseudonym xuất hiện ở hai dự án | Có quyết định domain separation hoặc scope linking được duyệt. |
| Mapping table bị copy sang QA output | Publish gate từ chối, xử lý sự cố nếu đã lộ. |
| Một số hàng bị loại theo row scope | Không còn hàng ngoài phạm vi recipient/purpose. |
| Date shifting đảo thứ tự sự kiện | Utility test chặn hoặc tạo synthetic edge case. |
| Job thất bại giữa extract và mask | Raw staging bị giới hạn, không publish và được dọn có kiểm chứng. |
| Job thành công nhưng cleanup raw thất bại | Báo trạng thái lỗi/incident, không tự đánh hoàn thành toàn diện. |
| Policy thay đổi trong lúc job chạy | Snapshot được ràng buộc version và review trước publish. |
| CI bật logging request/response | Không tạo raw payload trong logs/artifacts. |
| Test gửi email/SMS/webhook | Chỉ tới endpoint/sink sandbox, không tới người thật. |
| Vendor nhận dataset thêm field mới | Recipient contract/egress gate chặn ngoài phạm vi. |
| Restore masked backup cũ | Revalidate phiên bản, nhãn, quyền và retention trước sử dụng. |
| Hết thời hạn test | Dọn masked copy, derived copies và ghi status theo thực tế. |
| Source subject được correction/deletion hợp lệ | Data governance đánh giá sự phụ thuộc của bản masked còn liên kết. |
| Dataset không còn nhu cầu raw row-level | Chọn aggregate/synthetic thay vì mở rộng static masking. |

### Kiểm thử đặc biệt: negative cases

Không chỉ kiểm thử mask với một bảng chuẩn. Hãy tạo dữ liệu giả có **email nằm trong ghi chú, phone trong nested JSON, secret trong URL, file PDF có hidden text, ảnh có EXIF, ngày giờ hiếm và quan hệ FK chồng lấn**. Mục tiêu là chứng minh engine **chặn/đánh dấu review** khi không thể bảo đảm quy tắc, chứ không phải chỉ hiển thị những hàng “trông đã sạch”.

## 29. Bài tập tình huống: tạo dataset QA từ hệ thống thương mại điện tử

Một nền tảng thương mại điện tử cần kiểm thử tính năng đổi địa chỉ giao hàng và tự động phân luồng ticket. Kiến trúc hiện tại:

~~~text
customer-service:
  customerRef, fullName, email, phone, postalAddress,
  accountCreatedAt, loyaltyTier, accountStatus

order-service:
  orderRef, customerRef, deliveryAddress, createdAt,
  orderTotal, orderItems, status

support-service:
  ticketRef, customerRef, orderRef, customerMessage,
  attachmentRefs, issueType, priorityScore

document-service:
  uploaded PDFs, OCR text, thumbnails, file metadata

analytics:
  weekly ticket report, raw CSV extracts

qa-sandbox:
  15 developers, two CI runners, a contracted test vendor
  snapshots are downloaded to laptops for debugging

current-plan:
  clone production database to QA
  set name = 'Test' and phone = '000'
  keep real customerRef, exact order timestamp and orderItems
  blur images in the browser
  keep QA database indefinitely to avoid repeated exports

constraints:
  QA needs order->customer->ticket relations
  tests need timeline and distinct delivery states
  vendor only tests a documented API contract
  no need to send email or SMS to real recipients
  raw ticket messages and document images are not required for most cases
~~~

Nhóm phát triển cho rằng cách thay name và phone là đủ vì QA chạy trong mạng nội bộ. Data owner yêu cầu đưa ra thiết kế **static masking có thể kiểm chứng**, không tạo bản production clone có quyền rộng.

### Nhiệm vụ

1. Lập **purpose/recipient/data matrix** cho QA developers, CI và vendor.
2. Xác định những trường/rows có thể **bỏ hẳn**, thay bằng synthetic, generalize hoặc giữ sau review.
3. Thiết kế **mapping customerRef/orderRef/ticketRef** nhất quán trong scope, không đưa bảng ánh xạ cho QA/vendor.
4. Xử lý **email, phone, địa chỉ, ngày giờ và rare order combinations** mà vẫn test được workflow.
5. Đề xuất xử lý **free text, PDF, OCR text, thumbnails, EXIF** và các trường ngoài schema.
6. Vẽ pipeline **extract → transform → verify → publish → dispose**, nêu ranh giới của raw staging.
7. Thiết kế **SQL/pseudocode và validation** cho FK, uniqueness, schema drift, privacy, utility.
8. Đề xuất **test sandbox controls** để không gửi email/SMS thật hoặc mở quyền production.
9. Gắn **snapshot version, owner, retention trigger và copy lineage** cho QA/vendor/laptops/CI.
10. Nêu khi nào lựa chọn tốt hơn là **synthetic dataset hoặc aggregate** thay cho bản masked row-level.

## 30. Hướng giải tham khảo cho bài tập

### Bước 1 – Giảm phạm vi trước khi mask

Developers chỉ cần một tập case có đủ trạng thái order/ticket; CI có thể dùng fixtures hoàn toàn synthetic. Vendor chủ yếu cần API contract và các response giả định: **không cần clone toàn bộ production hay xem customerMessage/attachments**.

### Bước 2 – Chọn transforms

| Trường | Phương án gợi ý | Vì sao |
| --- | --- | --- |
| customerRef/orderRef/ticketRef | Opaque mapping nhất quán trong snapshot | Giữ joins mà tránh ID gốc. |
| fullName | Synthetic names | UI và workflow không cần tên thật. |
| email | Unique case-id@example.test + mail sink | Giữ regex/uniqueness, tránh gửi ra người thật. |
| phone | DROP hoặc approved test-contact reference | Hầu hết use case không cần khả năng gọi số thật. |
| postalAddress/deliveryAddress | Synthetic addresses hoặc region-level data | Test đổi địa chỉ mà không dùng địa chỉ người dùng. |
| accountCreatedAt, order dates | Coherent date shifts/generation theo test scenario | Giữ intervals/state transitions, tránh thời điểm hiếm. |
| orderTotal | Bucket hoặc synthetic amount đúng quy tắc tính | Giữ edge cases nhưng giảm tính nhận diện. |
| orderItems | Generic/synthetic catalog | Tránh tổ hợp sản phẩm hiếm liên kết cá nhân. |
| customerMessage | Synthetic cases theo issueType | Không cần giữ lời kể thật. |
| attachmentRefs/PDF/OCR | Bỏ và dùng synthetic document fixtures khi có test riêng | Tránh raw text, hidden layers và EXIF. |
| priorityScore | Recompute từ synthetic input hoặc thay distribution theo mục đích | Không giữ suy luận cũ có thể gắn người thật. |

### Bước 3 – Mapping và validation

Tạo mapping trong isolated workspace, áp xuyên customers/orders/tickets, kiểm tra orphan FK=0, unique IDs, enum và nghiệp vụ timeline. Không chuyển mapping hoặc production sourceRef sang QA; dùng domain theo từng đợt để tránh liên kết chéo ngoài mục đích.

### Bước 4 – Publication controls

Chỉ publish sau khi scanner và review privacy/utility đủ theo policy. QA có quyền đọc bản đã mask trong sandbox; không được truy cập SoR, production KMS, credentials hoặc raw staging. Vendor nhận dữ liệu nhỏ theo API mock/contract, không tải toàn bộ DB.

### Bước 5 – Vòng đời

Gắn test-cycle owner, retention rule và cleanup trigger có thẩm quyền; quản lý CI artifacts, backups, notebooks và downloads. Loại khả năng export tự do xuống laptop; nếu có ngoại lệ được duyệt thì cần scope, expiry, access và xóa có bằng chứng. Khi policy thay đổi hoặc phát hiện dữ liệu sót, phải cô lập bản cũ và xử lý bên nhận.

### Bước 6 – Bằng chứng thành công

Chứng minh: đủ ca test nghiệp vụ; không có raw contact/secret/unsupported attachment trong output; FK hợp lệ; không có outbound SMS/email tới người thật; mọi snapshot có policy/manifest/owner; quyền source/mapping bị tách; bản sao hết hạn được dọn. **Không tuyên bố anonymized chỉ từ việc đổi tên và ID**.

## 31. Sai lầm phổ biến và anti-pattern

| Sai lầm | Vì sao chưa đủ hoặc nguy hiểm | Cách cải thiện |
| --- | --- | --- |
| Copy production sang QA rồi mới mask | Raw data đã ở vùng có quyền rộng trước khi transform | Mask ở vùng tin cậy trước publish. |
| Mask mỗi cột name/phone | Còn email, địa chỉ, free text, metadata, attachment | Inventory field/path và unstructured assets. |
| Giữ nguyên customerRef/orderRef thật | Có thể join với production/logs/dataset khác | Mapping opaque theo phạm vi. |
| Random FK độc lập từng bảng | Mất referential integrity | Shared mapping trong job. |
| Dùng SHA256(phone) không khóa | Miền đầu vào dễ đoán | Không xuất định danh nếu không cần; keyed scheme được duyệt khi thực sự cần. |
| Dùng cùng pseudonym cho mọi partner | Tạo tracking xuyên mục đích | Domain separation theo recipient/purpose. |
| Xem HMAC/token là ẩn danh tuyệt đối | Mapping/secret và kết hợp dữ liệu vẫn có rủi ro | Re-identification review và classification phù hợp. |
| Email giả là địa chỉ người thật ngẫu nhiên | Test có thể gửi thư tới người lạ | Reserved domains/mail sinks. |
| Mask số payment credential bằng vài dấu sao | Có thể còn token/cấu hình production dùng được | Drop và dùng sandbox credentials riêng. |
| Date shift mỗi field độc lập | Workflow thời gian bị đảo | Coherent shift/edge-case synthetic. |
| Giữ exact location và rare event | Tái nhận diện qua tổ hợp quasi-identifiers | Generalize/suppress hoặc synthetic. |
| Shuffle giá trị giữa các bản ghi là đủ | Vẫn còn giá trị thật, tương quan có thể lộ | Risk review và chọn kỹ thuật thích hợp. |
| Regex scan không thấy email là sạch | Bỏ sót free text lạ, ảnh, nested files | Coverage theo định dạng và review. |
| PDF có ô đen là redacted | Hidden text/metadata còn đọc được | True redaction + extract/render verification. |
| Unknown column được auto-keep | Schema mới có PII lọt thẳng ra ngoài | Fail closed khi schema drift. |
| File staging có mã hóa nên giữ mãi | Raw vẫn có thể dùng khi có quyền decrypt | Purpose, TTL, cleanup và audit. |
| Masked data luôn PUBLIC | Có thể liên kết/tái nhận diện | Phân loại riêng theo context/recipient. |
| Có TLS/NDA nên gửi cả masked DB cho vendor | Recipient có thể nhận quá nhiều dữ liệu | Third-party field/row/purpose scope. |
| Để mapping table cạnh output | Người nhận có thể nối ngược | Vault và quyền tách biệt, không export mapping. |
| Chỉ test FK/regex, không test usability | Dataset hỏng nghiệp vụ khiến đội quay về raw | Privacy + utility gates đồng thời. |
| CI failure dump tất cả rows | Tạo bản sao trong artifact/log | Structured metadata và giả lập dữ liệu lỗi. |
| QA snapshot tồn tại mãi | Vượt purpose/retention, nhiều bản sao khó thu hồi | Owner, trigger, TTL/retention và cleanup evidence. |
| Backup masked data luôn vô hại | Bản cũ có thể lộ/missing policy hoặc quay lại sau restore | Restore review và lifecycle controls. |
| Masking thay thế quyền xóa | Source/copies vẫn có dữ liệu thật | Retention/deletion theo data map và nghĩa vụ. |

## 32. Checklist tự đánh giá

- Tôi giải thích được **static masking là biến đổi và lưu bản copy**, khác dynamic masking khi query time?
- Tôi biết vì sao masked copy **không mặc nhiên anonymous/PUBLIC** và vẫn cần review theo recipient?
- Tôi đã xác định **purpose, target scope, data owner, recipient và môi trường** trước khi đọc nguồn?
- Tôi đã xem **synthetic hoặc aggregate** có đáp ứng mục tiêu tốt hơn raw masked copy?
- Data inventory bao gồm **structured fields, nested JSON, free text, PDF, ảnh, OCR, log, export và backup**?
- Unknown field/file type có **BLOCK/REVIEW**, không tự auto-keep?
- Có **field/row allowlist**, giảm dữ liệu ngay tại nguồn trước khi transform?
- Tôi chọn đúng **drop, null, substitution, pseudonymization, date shift, generalization, suppression** theo nhu cầu?
- Primary keys và foreign keys có **mapping nhất quán** nhưng không giữ ID thật?
- Mapping table và secrets nằm trong **trusted workspace/vault**, không đi vào dataset nhận?
- Tôi có đánh giá **cross-dataset linkability**, collision, miền đầu vào thấp entropy và rare values?
- Emails/phones/test credentials có **cơ chế không liên lạc được với người thật**?
- Dữ liệu thời gian/địa lý còn vừa đủ cho test nhưng không giữ precision không cần?
- Với PDF/ảnh, có **true redaction, metadata cleanup và kiểm tra hidden text**?
- Text/attachment không được parser xử lý có bị **quarantine hoặc loại khỏi output**?
- Raw staging có mã hóa, quyền hẹp, **cleanup cả khi job crash**, và không xuất ngoài boundary?
- Không publish bản copy cho QA/vendor trước khi **privacy + utility validation PASS**?
- Tôi có kiểm tra **schema, uniqueness, FK, business invariants, null patterns và edge cases**?
- Có đánh giá **uniqueness/linkability/inference**, không chỉ regex email/phone?
- API/search/export/CI/logs không tạo bản raw hoặc lộ mapping ngoài scope?
- QA/vendor không có **production credentials, KMS grants hoặc quyền đọc source**?
- Snapshot có **policy version, source manifest, verification evidence, owner, classification và retention**?
- Các bản phụ **CI artifact, laptop, notebook, backup, vendor export** đều được kiểm kê/giới hạn?
- Hết test cycle, có **disposition và reconciliation** chứ không để snapshot giữ vô hạn?
- Khi source correction/deletion hoặc schema thay đổi, có cơ chế review masked copies liên quan?
- Metrics có phản ánh **số trường nhạy cảm còn lộ, quan hệ hợp lệ, raw staging age và re-identification risk**?
- Tôi có thể chứng minh **static masking + phân quyền + minimization + retention** thực sự cùng bảo vệ dữ liệu theo vòng đời?

**Kết quả học tập mong đợi:** người học có thể lựa chọn static masking thay vì raw production cloning khi phù hợp, thiết kế chính sách theo mục đích và người nhận, giảm dữ liệu trước khi trích xuất, áp dụng substitution/generalization/redaction/pseudonymization có kiểm soát, giữ quan hệ bảng bằng mapping nhất quán, xử lý nested/unstructured data, kiểm chứng privacy risk và business utility trước khi publish, bảo vệ raw staging/mapping secrets, đồng thời quản lý version, quyền truy cập, bản sao, retention và xóa để **môi trường test, phân tích và tích hợp không trở thành kho lưu dữ liệu cá nhân ngoài nhu cầu**.

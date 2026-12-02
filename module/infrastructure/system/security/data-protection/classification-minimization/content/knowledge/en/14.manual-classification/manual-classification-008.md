# Label review: rà soát và phê duyệt nhãn dữ liệu trong phân loại thủ công

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích **label review** là gì, vì sao bước rà soát có ý nghĩa riêng so với tự động phát hiện, gắn nhãn và phê duyệt thay đổi chính sách.
2. Nhận biết những tình huống cần review: nhãn được suy luận, nội dung khó phân loại, nhãn thiếu hoặc xung đột, dữ liệu dẫn xuất, thay đổi mục đích, bên nhận và đề xuất hạ mức bảo vệ.
3. Xây dựng quy trình review có **reviewer, data owner, tiêu chí quyết định, bằng chứng, trạng thái và lịch sử phiên bản**.
4. Phân biệt kết quả **APPROVED, REJECTED, NEEDS_MORE_EVIDENCE, ESCALATED** và xử lý dữ liệu an toàn khi chưa có kết luận.
5. Áp dụng rà soát theo rủi ro và lấy mẫu âm tính nhằm giảm **false positive (FP)** lẫn **false negative (FN)** trong phân loại.
6. Liên kết nhãn được duyệt với **data minimization, masking, truy cập, chia sẻ, retention, xóa và bảo vệ log/backup/test**.
7. Thiết kế metadata review, policy gate, kiểm thử và chỉ số vận hành chứng minh việc rà soát tác động đúng đến hệ thống thật.

> **Thông điệp chính:** Một nhãn dữ liệu không trở nên đúng chỉ vì đã được nhập vào catalog hoặc được máy dự đoán với confidence cao. **Label review** phải trả lời: **Đối tượng được gắn nhãn là gì, bằng chứng nào chứng minh nhãn phù hợp, ai đủ thẩm quyền quyết định và hệ thống thay đổi cách xử lý dữ liệu ra sao sau quyết định đó?**

Bài thuộc chương **Phân loại thủ công** của module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**. Phạm vi module là thiết kế chính sách phân loại và tối thiểu hóa dữ liệu từ kiểm kê, nhãn nhạy cảm, mục đích xử lý và phạm vi chia sẻ tới masking, retention, xóa, log, bản sao và dữ liệu kiểm thử trong toàn bộ vòng đời.

## 1. Label review là gì?

**Label review** là hoạt động **kiểm tra, xác minh, chỉnh sửa và đưa ra quyết định có trách nhiệm về nhãn của tài sản dữ liệu**. Nhãn có thể được đề xuất bởi:

- Công cụ phát hiện tự động, DLP hoặc mô hình học máy.
- Một kỹ sư thiết kế schema.
- Data steward hoặc người quản trị dữ liệu.
- Data owner, nhóm nghiệp vụ, nhóm vận hành hệ thống.
- Quy tắc kế thừa từ dataset/cột nguồn.
- Một quyết định phân loại cũ cần đánh giá lại.

**Review** không đồng nhất với thao tác bấm **Approve**. Người review phải hiểu **nội dung, mục đích, phạm vi sử dụng, tác động và độ tin cậy của bằng chứng** trước khi quyết định.

### 1.1. Ví dụ

Trong dịch vụ xử lý đơn hàng có field **customer_contact**:

- Scanner nhận ra kiểu số điện thoại và đề xuất **data_category=PERSONAL_CONTACT**.
- Catalog đang ghi **sensitivity=INTERNAL** từ một phiên bản cũ.
- Order Service muốn dùng trường này để liên hệ khách về giao hàng.
- Analytics Service muốn nhận trường đó để thống kê doanh số.

Reviewer cần tách nhiều câu hỏi:

1. **Category** là gì? Nội dung có thực sự là thông tin liên hệ hay chỉ là dữ liệu giả?
2. **Sensitivity** nên ở mức nào theo policy và bối cảnh?
3. **Purpose** nào cần sử dụng field? Mục đích đó đã được xét điều kiện xử lý thích hợp chưa?
4. **Necessity:** bên báo cáo có cần số liên hệ bản rõ không?
5. **Handling:** quyền đọc, masking, sharing, retention, log và test phải áp thế nào?

Kết quả có thể là: duyệt category **PERSONAL_CONTACT** và mức bảo vệ phù hợp, cho phép dịch vụ giao đơn dùng theo nhiệm vụ, **không** cho báo cáo nhận bản rõ. Đây là các quyết định **liên quan nhưng khác nhau**.

### 1.2. Phân biệt các hoạt động

| Hoạt động | Đầu vào | Đầu ra chính |
|---|---|---|
| **Data discovery** | Các hệ thống và tài sản | Danh mục asset/field đã phát hiện |
| **Automated classification** | Nội dung, schema và rule/model | Nhãn dự đoán, confidence, dấu hiệu |
| **Manual classification** | Bằng chứng và hiểu biết nghiệp vụ | Nhãn do người có trách nhiệm xác lập |
| **Label review** | Nhãn hiện tại/đề xuất, chính sách, bằng chứng | Quyết định duyệt, bác bỏ, yêu cầu bổ sung hoặc chuyển cấp |
| **Policy enforcement** | Nhãn đã duyệt cùng purpose, actor, context | Cho phép, chặn, masking, giảm dữ liệu, lưu/xóa |
| **Content QA** | Nội dung học thuật hoặc tài liệu đào tạo | Kiểm tra chất lượng nội dung, khác với data-label review |

Một kết luận review **không tự động chứng minh việc chặn truy cập đã hoạt động**. Cần triển khai và kiểm thử policy ở những điểm thực sự xử lý dữ liệu.

## 2. Label review rà soát những thuộc tính nào?

Không nên tạo một biểu mẫu chỉ có câu **“Sensitive: Yes/No”**. Rủi ro và điều kiện xử lý có nhiều chiều.

| Nhóm thuộc tính | Câu hỏi reviewer cần trả lời | Ví dụ |
|---|---|---|
| **Data category** | Nội dung thuộc loại nào? | PERSONAL_LOCATION, AUTHENTICATION_SECRET |
| **Sensitivity/classification** | Tác động nếu tiết lộ, sửa hoặc dùng sai là gì? | CONFIDENTIAL, HIGHLY_SENSITIVE |
| **Purpose** | Vì sao dữ liệu được thu và sử dụng? | PHYSICAL_DELIVERY |
| **Necessity** | Có cần trường này cho mục đích và bên nhận không? | REQUIRED, CONDITIONAL, NOT_NECESSARY |
| **Data source/lineage** | Dữ liệu đến từ nguồn nào, được ghép/biến đổi thế nào? | shipping_address → delivery_zone |
| **Recipient** | Ai cần đọc, xem, xuất hoặc lưu? | Đối tác giao đúng đơn |
| **Handling** | Bản rõ có cần không, phải masking hoặc omit? | MASK_BY_DEFAULT |
| **Retention/deletion** | Dữ liệu còn cần giữ trong điều kiện nào? | RET_ORDER_ADDRESS_V1 |
| **Legal/contractual context** | Có nghĩa vụ hoặc điều kiện xử lý bổ sung? | LEGAL_REVIEW_REQUIRED |
| **Review evidence** | Bằng chứng nào và phiên bản bao nhiêu? | sample_ref, schema_version |
| **Decision provenance** | Ai đề xuất, ai duyệt và khi nào có hiệu lực? | reviewer_id, approved_at |

Mọi nhãn phải có **định nghĩa trong taxonomy**, không tự bịa một tên category trông hợp lý rồi mặc nhiên sử dụng nó trong toàn hệ thống.

### 2.1. Category khác sensitivity

Một field **shipping_address** có category **PERSONAL_LOCATION**, còn mức phân loại cần đánh giá theo ngữ cảnh và hậu quả. Một địa chỉ của kho hàng đã công bố không có cùng tác động với địa chỉ của người cần được bảo vệ.

Tương tự, **AUTHENTICATION_SECRET** là loại dữ liệu, còn HIGHLY_SENSITIVE là mức bảo vệ minh họa; điều cần làm có thể là **không lưu raw secret trong code hoặc log**, chứ không chỉ nâng nhãn.

### 2.2. Sensitivity khác lawful basis

Một reviewer dữ liệu có thể xác định mức độ nhạy cảm, nhưng điều đó **không tự chứng minh được cơ sở pháp lý** để thu, sử dụng hoặc chia sẻ dữ liệu. Khi gặp yêu cầu pháp lý chưa rõ, trạng thái phù hợp là **ESCALATE_TO_PRIVACY_LEGAL** hoặc tương tự, không tự phê duyệt vì nhãn đã đúng.

### 2.3. Necessity là quyết định theo mục đích

Một field có thể cần cho giao hàng nhưng không cần cho báo cáo. Nhãn **CONFIDENTIAL** không có nghĩa mọi mục đích đều được dùng dữ liệu nếu hệ thống đã xác thực.

Cần review theo quan hệ:

**field + purpose + operation + recipient + context + retention**.

## 3. Các đối tượng có thể được review

Review không chỉ ở cấp bảng. Các mức thông dụng:

| Đối tượng | Ví dụ | Rủi ro khi chỉ review ở cấp cao |
|---|---|---|
| **Database/dataset** | orders database | Không nhận ra cột nhạy cảm mới |
| **Table/collection** | orders, support_tickets | Các field khác nhau được đối xử giống nhau |
| **Column/field** | customer_email, shipping_address | Trường FREE_TEXT chứa nội dung ngoài dự kiến |
| **Record** | Một ticket có ghi chú đặc thù | Nhãn cấp field không phản ánh giá trị từng bản ghi |
| **JSON nested path** | recipient.address.street | Bỏ sót thành phần của object hoặc array |
| **Event payload** | OrderCreated.v2 | Schema mới có thể đưa thêm PII sang consumer |
| **File/object** | PDF, ảnh, CSV, bản xuất | Scanner có thể không đọc hết nội dung |
| **Source code/config** | .yml, fixture, notebook output | Secret và dữ liệu thật có thể ẩn trong lịch sử |
| **Derived dataset** | doanh số theo khu vực | Rủi ro sau JOIN/aggregation khác nguồn |
| **Backup/log/test** | snapshot, trace, staging | Bản sao có nhãn hoặc quyền khác nguồn |

Cần ghi rõ **đơn vị quyết định**. Duyệt category cho field không đồng nghĩa đã rà soát mọi giá trị trong hàng triệu bản ghi. Duyệt một mẫu file cũng không có nghĩa tất cả file của folder đều giống nhau.

### 3.1. Nhãn trên trường văn bản tự do

Trường **support_note** có thể chứa:

- Câu vô hại: “Giao sau 18 giờ”.
- Số điện thoại hoặc địa chỉ bổ sung.
- Thông tin về hoàn cảnh cá nhân.
- Credential bị gửi nhầm.
- Nội dung do người dùng tự nhập có ngữ cảnh khó đoán.

Một reviewer chỉ thấy một vài mẫu vô hại **không nên kết luận toàn bộ field luôn không nhạy cảm**. Có thể cần nhãn **FREE_TEXT/POTENTIALLY_SENSITIVE**, giới hạn thu thập, kiểm tra nội dung, masking và hạn chế chuyển tiếp độc lập.

### 3.2. Nhãn cho bản dẫn xuất

Địa chỉ chi tiết được biến đổi thành mã vùng, sau đó tổng hợp thành số đơn theo vùng/tuần. Review cần kiểm tra:

1. Độ chi tiết không gian và thời gian.
2. Có còn order_id hoặc user_id để liên kết không?
3. Nhóm có quá nhỏ hoặc hiếm không?
4. Bên nhận có dữ liệu phụ trợ để tái nhận diện không?
5. Có quyền lấy lại địa chỉ nguồn qua API/SQL không?
6. Mục đích phân tích có được đánh giá riêng không?

Không hạ nhãn tự động chỉ vì field đã đổi tên thành **region_code**.

## 4. Khi nào phải kích hoạt label review?

Một quy trình review nên hỗ trợ nhiều trigger, không chỉ rà soát định kỳ.

| Trigger | Tình huống | Mục đích review |
|---|---|---|
| **NEW_ASSET** | Tạo bảng hoặc file mới | Xác định owner, category, sensitivity, purpose |
| **NEW_FIELD** | Thêm phone vào event | Ngăn field mới tự được chia sẻ |
| **AUTOMATED_FINDING** | Scanner phát hiện PII/secret | Xác minh kết quả và hướng xử lý |
| **LOW_CONFIDENCE** | Classifier không đủ bằng chứng | Tránh phê duyệt dựa trên dự đoán yếu |
| **CONFLICTING_LABELS** | Catalog A ghi PUBLIC, B ghi CONFIDENTIAL | Giải quyết xung đột có truy vết |
| **DOWNCLASSIFICATION** | Đề nghị hạ RESTRICTED xuống INTERNAL | Đánh giá rủi ro hạ mức và đường xuất |
| **NEW_PURPOSE** | Dùng data giao hàng cho AI analytics | Đánh giá necessity và điều kiện xử lý mới |
| **NEW_RECIPIENT** | Thêm nhà thầu hoặc đối tác | Rà soát phạm vi dữ liệu được chia sẻ |
| **SCHEMA_OR_LINEAGE_CHANGE** | JOIN thêm bảng, thêm cột vào view | Đánh giá tập dẫn xuất và nhãn |
| **FALSE_NEGATIVE_FOUND** | Dữ liệu nhạy cảm bị bỏ sót | Sửa nhãn, xét phạm vi ảnh hưởng |
| **INCIDENT** | Lộ file export, token hoặc log chứa PII | Ưu tiên hạn chế tác động và review dữ liệu liên quan |
| **RETENTION_CHANGE** | Kéo dài hạn lưu hoặc kết thúc mục đích | Đánh giá lại vòng đời và bản sao |
| **OWNER/POLICY_CHANGE** | Chuyển nhóm quản lý, đổi taxonomy | Kiểm tra tính còn hiệu lực |
| **PERIODIC_REVIEW** | Đến mốc review theo rủi ro | Phát hiện nhãn lỗi thời |

Một trigger có thể dẫn đến **review hẹp hoặc rộng**. Ví dụ đổi tên một field mà không đổi ý nghĩa có thể cần cập nhật mapping; thêm thuộc tính location history vào cùng object thường cần đánh giá tác động sâu hơn.

## 5. Quy trình Label review từ đề xuất tới thực thi

~~~mermaid
flowchart TD
    A["Label được đề xuất hoặc phát hiện"] --> B["Xác định asset, field, schema và owner"]
    B --> C["Kiểm tra completeness: category, nguồn, purpose, evidence"]
    C --> D{"Đủ bằng chứng?"}
    D -- "Không" --> E["NEEDS_MORE_EVIDENCE; áp giới hạn an toàn"]
    E --> C
    D -- "Có" --> F["Reviewer phân tích ngữ cảnh, risk và necessity"]
    F --> G{"Nhãn/đề xuất phù hợp?"}
    G -- "Không" --> H["REJECTED/CHANGE_REQUESTED + lý do"]
    H --> B
    G -- "Chưa rõ/cao rủi ro" --> I["ESCALATED: owner, security, privacy/legal"]
    I --> F
    G -- "Có" --> J["APPROVED theo phạm vi và phiên bản"]
    J --> K["Cập nhật catalog, policy và đường dữ liệu"]
    K --> L["Test access, projection, masking, sharing, retention"]
    L --> M{"Enforcement đạt?"}
    M -- "Không" --> N["BLOCK_RELEASE / REMEDIATE"]
    N --> K
    M -- "Có" --> O["ACTIVE + monitor + review trigger"]
    O --> P{"Có thay đổi/rủi ro mới?"}
    P -- "Có" --> B
    P -- "Không" --> O
~~~

### Bước 1 — Tiếp nhận đề xuất

Hồ sơ phải có:

- Asset ID, field path, hệ thống và version.
- Nhãn hiện tại và nhãn đề xuất.
- Loại trigger và người/ứng dụng tạo yêu cầu.
- Phạm vi: field, table, file, event, derived dataset.
- Mục đích và bên nhận liên quan.
- Evidence references và kết quả scanner nếu có.
- Mức ưu tiên sơ bộ, hệ thống đang xử lý và tác động của thay đổi.

Không nên gửi raw credential, thông tin cá nhân thật hoặc nguyên bộ hồ sơ vào ticket review.

### Bước 2 — Kiểm tra độ đầy đủ

Nếu thiếu owner hoặc bằng chứng quan trọng, chuyển **NEEDS_MORE_EVIDENCE**. Đây không phải là **APPROVED_NEGATIVE**.

Đối với asset chưa có nhãn hoặc format chưa được công cụ hỗ trợ, nên có **default handling an toàn**: giới hạn các luồng mới hoặc bắt buộc review trước khi chia sẻ rộng, theo chính sách và tính quan trọng dịch vụ.

### Bước 3 — Xác minh nhãn theo taxonomy

Reviewer dựa vào định nghĩa category, tiêu chí mức nhạy cảm và ví dụ đối chứng. Nếu một field có khả năng chứa nhiều loại dữ liệu, không chỉ chọn một nhãn thuận tiện nhất mà bỏ qua các nhãn còn lại.

### Bước 4 — Đánh giá mục đích và luồng

Phân loại **dữ liệu là gì** chưa đủ; phải hiểu:

- Nguồn dữ liệu thu từ đâu?
- Phục vụ kết quả nghiệp vụ nào?
- Ai có thể đọc, cập nhật, export?
- Có dữ liệu dẫn xuất hoặc kết hợp khác không?
- Field cần ở độ chi tiết và thời hạn nào?
- Tác động tới người liên quan hoặc hệ thống khi lộ/sửa/dùng sai?

### Bước 5 — Quyết định có thẩm quyền

Những kết luận có thể gồm:

- **APPROVED_AS_PROPOSED:** chấp nhận đúng nhãn và phạm vi.
- **APPROVED_WITH_CORRECTION:** chỉnh category/mức hoặc giới hạn trước khi duyệt.
- **REJECTED:** đề xuất không phù hợp, ghi lý do.
- **NEEDS_MORE_EVIDENCE:** chưa đủ căn cứ.
- **ESCALATED:** chuyển người có thẩm quyền chuyên biệt.
- **RETIRED/SUPERSEDED:** nhãn hoặc field cũ không còn dùng, vẫn cần kiểm tra bản sao.

Chỉ sử dụng tên trạng thái nhất quán trong workflow của tổ chức; các nhãn trên là ví dụ.

### Bước 6 — Thực thi và kiểm chứng

Nếu nhãn được đổi sang CONFIDENTIAL, các lớp sau có thể cần đồng bộ:

- Data catalog và schema mappings.
- API DTO, field projection và serializer.
- Quyền SQL/BI/service account.
- Event contract, topic/subscription và ETL.
- Log redaction và observability.
- Bên nhận/đối tác và quyền export.
- Retention, xóa và backup policy.
- Dữ liệu thử và các bản dẫn xuất.

Kết thúc review **không đồng nghĩa đóng toàn bộ hành động triển khai**. Nên quản lý riêng trạng thái quyết định nhãn và trạng thái control verification.

## 6. Review theo rủi ro: không đối xử mọi yêu cầu như nhau

Không phải mọi field cần họp nhiều bộ phận; nhưng một số thay đổi phải được ưu tiên và kiểm soát chặt.

### 6.1. Tiêu chí xếp hàng review

| Yếu tố | Câu hỏi | Khi nào ưu tiên |
|---|---|---|
| **Impact** | Hậu quả nếu nhãn sai? | Secret, dữ liệu cá nhân rất nhạy cảm, hệ thống trọng yếu |
| **Exposure** | Bao nhiêu người/consumer có thể nhận? | Public export, external sharing, bulk access |
| **Change direction** | Đề nghị nâng hay hạ mức? | Hạ mức hoặc mở rộng quyền cần kiểm tra kỹ |
| **Confidence/evidence** | Bằng chứng đủ tin cậy không? | Rule mới, scanner thấp confidence, source chưa quét |
| **Scale** | Bao nhiêu bản ghi và bản sao? | Tập lớn, dữ liệu nhiều năm |
| **Data subject context** | Có người dễ bị tổn thương? | Vị trí hoặc hồ sơ cần bảo vệ đặc thù |
| **Reversibility** | Có thể khắc phục nếu chia sẻ sai? | Công bố ra công chúng, secret đã lộ |
| **Dependency** | Có release hoặc đối tác đang chờ? | Cần phân loại sớm nhưng không bỏ kiểm soát |
| **Drift/history** | Đã có FN hoặc nhãn lỗi thời? | Phải review lại cả tập liên quan |

Nên đặt mục tiêu xử lý theo **risk tier**, tránh SLA tùy tiện như “mọi nhãn đều được duyệt trong một ngày” nếu điều đó ép reviewer phê duyệt thiếu bằng chứng.

### 6.2. Mẫu ma trận mức ưu tiên

| Tier | Ví dụ | Cách xử lý |
|---|---|---|
| **CRITICAL** | Credential có hiệu lực trong log hoặc đề nghị public hóa dữ liệu định danh rất nhạy cảm | Hạn chế nguy cơ ngay, escalation/incident khi cần |
| **HIGH** | Hạ mức sensitivity, thêm bên nhận ngoài với dữ liệu cá nhân, data lineage phức tạp | Review owner + vai trò chuyên môn phù hợp trước khi mở quyền |
| **MEDIUM** | Field mới dùng nội bộ, category có bằng chứng nhưng cần xác minh | Reviewer theo domain, kiểm thử trước khi xuất |
| **LOW** | Đổi tên metadata không đổi ý nghĩa hoặc asset thử tổng hợp đã xác minh | Quy trình đơn giản hơn, có kiểm tra và audit |

Tier là **ví dụ quản trị**, không phải tiêu chí pháp lý hoặc ngưỡng bắt buộc. Một đề xuất có ảnh hưởng nhỏ về số lượng nhưng hậu quả rất lớn vẫn cần ưu tiên cao.

## 7. Vai trò trong Label review và phân tách trách nhiệm

| Vai trò | Trách nhiệm chính |
|---|---|
| **Requester** | Mô tả lý do đổi nhãn, mục đích, bằng chứng |
| **Data steward** | Kiểm tra taxonomy, ID, lineage, tính đầy đủ metadata |
| **Domain reviewer** | Hiểu nội dung/ý nghĩa nghiệp vụ của field hoặc file |
| **Data owner** | Chịu trách nhiệm quyết định về dữ liệu trong phạm vi quản lý |
| **Security reviewer** | Xem tác động bảo mật, secret, quyền và kiểm soát |
| **Privacy/Legal/Compliance** | Xem nghĩa vụ, căn cứ xử lý và tác động quyền riêng tư khi cần |
| **System owner/Engineering** | Thực thi schema, masking, access, ETL và test |
| **Audit/Assurance** | Kiểm tra độc lập các quyết định và bằng chứng theo vai trò |

**Quyền xem nhãn không đồng nghĩa quyền thay nhãn hoặc cấp quyền đọc dữ liệu.** Cần tách:

- **Đề xuất** thay đổi.
- **Duyệt** quyết định nhãn.
- **Thực thi** thay đổi kỹ thuật.
- **Kiểm chứng** hiệu quả.

### 7.1. Tránh tự duyệt đề xuất rủi ro cao

Nếu người muốn hạ mức nhãn để xuất dữ liệu cũng là người có toàn quyền phê duyệt và sửa policy, nguy cơ xung đột lợi ích tăng lên. Có thể áp **separation of duties**, phê duyệt nhiều bên hoặc kiểm tra độc lập theo mức rủi ro.

Không bắt buộc mọi thay đổi nhỏ đều cần bốn chữ ký; số tầng phê duyệt phải **tương xứng với tác động và thực tế tổ chức**.

### 7.2. Quyền truy cập bằng chứng

Reviewer có thể cần kiểm tra nội dung, nhưng không có nghĩa họ được tải toàn bộ dataset nhạy cảm. Nên:

1. Dùng data dictionary, schema, lineage trước.
2. Xem mẫu synthetic/redacted nếu đủ.
3. Chỉ cho xem bản rõ khi cần thiết, có quyền riêng và log.
4. Tránh lưu bản rõ trong comment, issue, email hoặc dashboard review.
5. Xóa hoặc giới hạn mẫu theo purpose và retention.

Quy trình review không được biến thành **một kho dữ liệu cá nhân mới**.

## 8. Bằng chứng cần có để phê duyệt nhãn

Một reviewer cần trả lời **tại sao** chọn nhãn, không chỉ nhắc lại dự đoán của scanner.

### 8.1. Các loại bằng chứng

| Bằng chứng | Giá trị sử dụng | Lưu ý |
|---|---|---|
| **Schema/data dictionary** | Hiểu định nghĩa và nguồn field | Có thể lỗi thời |
| **Data owner statement** | Hiểu nghiệp vụ và mục đích | Cần kiểm tra thực tế khi có xung đột |
| **Scanner finding** | Phát hiện cấu trúc/chuỗi nghi vấn | Có false positive/negative |
| **Sample có kiểm soát** | Xem dạng dữ liệu thực | Giảm bản rõ và quyền xem |
| **API/event contract** | Biết dữ liệu đang được chia sẻ thế nào | Contract có thể khác payload thực tế |
| **Lineage** | Biết nguồn và biến đổi | Không tự chứng minh ẩn danh |
| **Risk/impact assessment** | Ước lượng tác động nếu xử lý sai | Phụ thuộc giả định và phạm vi |
| **Policy/decision history** | Biết lý do nhãn cũ | Có thể đã hết hiệu lực |
| **Test evidence** | Chứng minh kiểm soát đã hoạt động | Cần cập nhật khi code/policy đổi |

Reviewer phải đánh dấu **confidence/uncertainty** của bằng chứng khi có ích, nhưng không biến confidence thành một tiêu chuẩn thay thế cho quyết định dựa trên tác động.

### 8.2. Nguyên tắc “vừa đủ bằng chứng”

Đối với field **customer_email**, schema và mẫu đã redacted có thể đủ xác định category. Không cần tải bảng chứa mọi email người dùng.

Đối với trường **notes**, reviewer có thể cần kiểm tra bằng chứng ngữ cảnh và đặc điểm dữ liệu. Không thể khẳng định field không nhạy cảm dựa trên một ví dụ ngắn không có thông tin cá nhân.

### 8.3. Khi bằng chứng mâu thuẫn

Ví dụ:

- Catalog cũ: **INTERNAL**.
- Scanner: **PERSONAL_LOCATION**.
- Data owner: “Chỉ là mã vùng”.
- Mẫu kiểm soát: một phần giá trị có địa chỉ chi tiết.

Cần ghi **CONFLICT**, xác minh vì sao hai dạng dữ liệu cùng tồn tại và xem có cần tách field/schema, đánh lại nhãn hoặc chuyển dữ liệu nhạy cảm ra khỏi đường chia sẻ hiện tại.

Không cho phép một người đổi nhãn thành PUBLIC chỉ để loại cảnh báo.

## 9. False positive, false negative và manual review

### 9.1. False positive

**FP** xảy ra khi detector báo có category nhạy cảm, nhưng ground truth theo tiêu chí đã xác lập **không có**.

Ví dụ scanner nhận diện **TEST_TOKEN_PLACEHOLDER** trong tài liệu mẫu như một secret đang có hiệu lực. Reviewer xác minh rằng chuỗi đó là giá trị giả và không có quyền truy cập thực tế.

Hướng xử lý:

- Ghi quyết định và lý do **FALSE_POSITIVE_VERIFIED**.
- Không lưu secret thật nếu kiểm tra credential.
- Đánh giá ngoại lệ hẹp theo rule, path và thời hạn.
- Tránh tắt phát hiện cho cả repository hay toàn bộ category.
- Giữ regression test để rule không báo nhầm quá mức.

### 9.2. False negative

**FN** xảy ra khi dữ liệu thực sự thuộc category nhạy cảm nhưng hệ thống tự động dự đoán negative. Reviewer có thể phát hiện FN qua:

- Kiểm tra mẫu âm tính.
- Review schema/lineage.
- Phản hồi từ owner.
- Review thay đổi mục đích/consumer.
- Tình huống lộ dữ liệu hoặc kiểm thử.

Một mối nguy thường gặp: nhóm review chỉ xem **các cảnh báo positive**. Khi đó có thể giảm FP, nhưng **không đo được FN trong dữ liệu scanner bỏ sót**.

### 9.3. Phân biệt FN với nguồn chưa được quét

Nếu scanner không hỗ trợ ảnh/PDF hoặc một connector chưa chạy, hệ thống **chưa có dự đoán hợp lệ**. Trạng thái nên là **UNSCANNED/UNSUPPORTED/NEEDS_REVIEW**, không tính như true negative.

### 9.4. Confusion matrix cho một category

| Thực tế / Dự đoán | Predicted sensitive | Predicted not-sensitive |
|---|---:|---:|
| Actual sensitive | TP | **FN** |
| Actual not-sensitive | **FP** | TN |

Với ground truth phù hợp:

\[
\text{Recall} = \frac{TP}{TP + FN}
\qquad
\text{FNR} = \frac{FN}{TP + FN}
\]

Khi **TP + FN = 0**, các tỷ lệ này không xác định cho mẫu đó. **Không báo FNR=0** chỉ vì mẫu không có positive.

Review thủ công có thể góp phần tạo ground truth, nhưng nếu reviewer không nhất quán thì metric cũng thiếu tin cậy. Cần tiêu chí, adjudication và kiểm tra chất lượng review.

## 10. Thiết kế hàng đợi review và phân loại theo ưu tiên

### 10.1. Một item review nên có gì?

~~~yaml
review_id: LREV_EXAMPLE_008
asset_id: commerce.orders
field_path: recipient.address.street
schema_version: "v3"
trigger: CONFLICTING_LABELS
current_label:
  data_category: UNKNOWN
  sensitivity: INTERNAL
proposed_label:
  data_category: PERSONAL_LOCATION
  sensitivity: CONFIDENTIAL
evidence_references:
  - SCAN_FINDING_EXAMPLE_21
  - DATA_DICTIONARY_EXAMPLE_07
purpose_ids:
  - PHYSICAL_DELIVERY
recipient_scope:
  - assigned_delivery_partner
risk_tier: HIGH
decision_state: NEEDS_REVIEW
owner: order_data_owner
reviewer_group: privacy_data_stewards
policy_version: "1.0"
raw_personal_value_in_ticket: false
~~~

Đây là metadata **minh họa**, không phải schema bắt buộc. Các tham chiếu chỉ có ý nghĩa khi nối tới bằng chứng thực và được giới hạn quyền.

### 10.2. Chống backlog làm suy yếu an toàn

Một quy trình chỉ tập trung vào số lượng ticket đã đóng có thể khiến reviewer phê duyệt máy móc. Nên:

- Ưu tiên item theo mức tác động và đường chia sẻ.
- Gộp các item thực sự giống nhau theo policy có bằng chứng.
- Duy trì nguồn quyết định chuẩn, không review lặp vô ích.
- Tự động kiểm tra tính đầy đủ metadata trước khi đưa vào hàng chờ.
- Giữ trạng thái an toàn với item chưa duyệt.
- Có escalation cho item bị tồn đọng hoặc không có owner.
- Kiểm tra chất lượng mẫu quyết định đã duyệt.

**Không nên** tự chuyển nhãn chưa review thành APPROVED chỉ vì quá thời hạn xử lý.

## 11. Quy tắc review khi đề nghị hạ mức phân loại

**Downclassification** là thay đổi từ mức bảo vệ chặt sang mức thấp hơn, hoặc thay đổi nhãn làm tăng phạm vi người có thể nhận.

### 11.1. Tại sao rủi ro đặc biệt?

Giả sử địa chỉ giao hàng được gắn **CONFIDENTIAL**. Một nhóm muốn đổi sang **INTERNAL** để hệ thống BI đọc tiện hơn.

Ngay cả khi đổi nhãn không sửa dữ liệu, policy engine có thể:

- Cho nhiều vai trò đọc bản rõ.
- Ngừng masking ở dashboard.
- Cho phép xuất nhiều bản ghi.
- Gửi field sang consumer mới.
- Không áp hạn chế retention hoặc review cần thiết.

**Mức phân loại không nên bị hạ chỉ để tránh sửa kiến trúc báo cáo.** Nếu BI chỉ cần quận, giải pháp có thể là tạo **delivery_zone** hoặc tập số liệu tổng hợp, giữ địa chỉ nguồn được bảo vệ.

### 11.2. Checklist cho downclassification

1. Nội dung và loại dữ liệu **thực sự** thay đổi hay chỉ đổi tên?
2. Có phép biến đổi đã được kiểm chứng làm giảm khả năng nhận diện không?
3. Nhãn nguồn và đường lineage có đáng tin cậy không?
4. Có dataset kết hợp/bản sao nào giữ thông tin nhạy cảm?
5. Mức thấp hơn có phù hợp tiêu chí taxonomy và tác động không?
6. Ai nhận thêm quyền sau thay đổi?
7. Có điều kiện xử lý/hợp đồng nào hạn chế không?
8. Có owner và reviewer phù hợp đã phê duyệt?
9. API, SQL, BI, log, export và retention có test lại không?
10. Nếu sai, có thể thu hồi quyền và xử lý bản sao như thế nào?

### 11.3. Trường hợp có thể giảm mức sau review

Ví dụ field **daily_order_count** là tổng số đơn theo một nhóm đủ lớn, không giữ order_id, customer_id hay địa chỉ bản rõ. Sau khi xem khả năng kết hợp, nhóm nhỏ và dữ liệu kinh doanh, owner có thể phê duyệt mức phù hợp với tập dẫn xuất.

Đây là **quyết định cho dataset dẫn xuất**; không tự hạ nhãn **shipping_address** ở nguồn.

## 12. Review nhãn xung đột và thiếu nhãn

### 12.1. Những dạng xung đột phổ biến

| Xung đột | Ví dụ | Hướng review |
|---|---|---|
| **Giữa hệ thống** | Data catalog ghi CONFIDENTIAL, OpenAPI extension ghi PUBLIC | Xác định nguồn sự thật và sửa mapping |
| **Giữa scanner và owner** | Scanner tìm địa chỉ, owner nói chỉ có mã vùng | Kiểm tra mẫu/nguồn và khả năng dữ liệu hỗn hợp |
| **Giữa schema và nội dung** | Field “comment” xuất hiện thông tin sức khỏe | Nâng biện pháp bảo vệ/giảm đầu vào nếu cần |
| **Giữa nguồn và dẫn xuất** | Dataset sau JOIN mang nhãn INTERNAL nhưng nguồn có PII | Đánh giá rủi ro và lineage của kết quả |
| **Giữa nhãn và policy** | Label CONFIDENTIAL nhưng export open-to-all | Sửa enforcement, không chỉ metadata |
| **Giữa quyết định cũ và mới** | Một nhãn APPROVED cũ, nhu cầu chia sẻ thay đổi | Đánh giá lại với version mới |
| **Không có nhãn** | Field mới trong event | NEEDS_REVIEW, không mặc định PUBLIC |

### 12.2. Giải quyết xung đột có thể kiểm toán

- Khoanh rõ **asset/field/version**.
- Chụp lại trạng thái metadata **không kèm bản rõ**.
- Xác định các nguồn tham chiếu và người sở hữu.
- Tạm áp mức xử lý an toàn theo policy.
- Đánh giá ngữ nghĩa thực của field và các mục đích.
- Ghi kết luận, quyết định thay đổi, người phê duyệt.
- Đồng bộ các catalog/contract và kiểm tra đường dữ liệu.
- Theo dõi những bản sao/consumer bị ảnh hưởng trước khi đổi.

**Không sử dụng “last write wins”** làm tiêu chí chọn nhãn cho dữ liệu nhạy cảm. Một pipeline cập nhật metadata sau cùng không nhất thiết hiểu bối cảnh tốt hơn.

## 13. Review theo lineage và lan truyền nhãn

Giả sử luồng:

~~~mermaid
flowchart LR
    A["Checkout: shipping_address"] --> B[("Orders DB")]
    B --> C["Geocoding/zone derivation"]
    C --> D[("analytics.delivery_zone")]
    D --> E["Weekly aggregation"]
    E --> F[("BI report")]
    B --> G["Order event projection"]
    G --> H["Assigned delivery partner"]
    B --> I["Redacted log / trace"]
    B --> J[("Backup + restore controls")]
~~~

Các vị trí reviewer cần xác nhận:

1. Nhãn **shipping_address** ở nguồn dựa trên nội dung và purpose giao hàng.
2. **delivery_zone** còn liên kết order_id hay đã tách/giảm nhận diện?
3. Báo cáo nhóm nhỏ có thể tiết lộ giao dịch cá nhân không?
4. Đối tác chỉ nhận địa chỉ của đơn được giao hay toàn bộ lịch sử?
5. Log có thật sự không chứa địa chỉ?
6. Backup áp bảo vệ nguồn và có cách xử lý quyết định xóa sau restore?

### 13.1. Không lan truyền nhãn một cách cơ học

| Phép biến đổi | Cách review hợp lý |
|---|---|
| **Rename/copy raw** | Giữ yêu cầu bảo vệ nguồn, xem mục đích/recipient mới |
| **JOIN** | Đánh giá khả năng liên kết tăng |
| **Masking một phần** | Xem thông tin còn lộ và quyền đọc bản rõ ở đâu |
| **Hash/tokenization** | Xem khả năng đối chiếu/bảng ánh xạ |
| **Aggregation** | Đánh giá nhóm nhỏ và dữ liệu phụ trợ |
| **Anonymization claim** | Cần bằng chứng về khả năng nhận diện phù hợp ngữ cảnh |
| **AI feature/embedding** | Xem suy luận/tái nhận diện và cách dùng mới |
| **Omit field** | Kiểm tra còn dữ liệu thay thế để suy ra thông tin không |

Một dữ liệu dẫn xuất có thể được phân loại khác nguồn sau review, nhưng reviewer không nên tuyên bố “đã ẩn danh” chỉ từ tên thuật toán hoặc việc bỏ một identifier.

## 14. Từ quyết định label review tới chính sách thực thi

Nhãn đã phê duyệt là **một đầu vào** cho policy engine. Để bảo vệ đúng còn cần purpose, actor, record scope và operation.

### 14.1. Ma trận sử dụng sau review

| Consumer | Field | Purpose | Kết luận minh họa |
|---|---|---|---|
| Order Notification | customer_email | ORDER_NOTIFICATION | Chỉ dùng khi kênh thông báo yêu cầu |
| Delivery Partner được phân công | shipping_address | PHYSICAL_DELIVERY | Bản rõ của đơn được giao khi cần |
| Operations BI | shipping_address | OPERATIONS_REPORT | Không xuất bản rõ; dùng vùng dẫn xuất đã review |
| Support Agent | support_note | ASSIGNED_SUPPORT_CASE | Quyền theo ticket, kiểm soát nội dung tự do |
| Log pipeline | request_body | DIAGNOSTICS | Mặc định không log bản rõ |
| External vendor không được duyệt | customer_contact | UNSPECIFIED | Từ chối |
| Test Environment | customer_contact | TEST_AUTOMATION | Synthetic data theo chính sách |

Reviewer phải xác định **nghĩa vụ xử lý/decision**, không chỉ ghi “CONFIDENTIAL” rồi mặc định mọi service được phép đọc.

### 14.2. Pseudocode gating việc chia sẻ

~~~text
function authorizeExport(asset, field, actor, recipient, purpose, context):
    label = catalog.resolveReviewedLabel(asset, field, context.schemaVersion)
    decision = purposeRegistry.lookup(purpose)

    if label is missing or label.reviewState != APPROVED:
        return DENY_AND_REVIEW

    if decision is missing or decision.state != APPROVED:
        return DENY_AND_REVIEW

    if not actor.isAuthenticated:
        return DENY

    if not actor.canUse(field, purpose, context.recordScope):
        return DENY

    if not recipient.isApprovedFor(field, purpose, context):
        return DENY

    if not policy.permitsExport(label, recipient, context):
        return DENY

    return ALLOW_WITH_APPROVED_FIELD_PROJECTION_AND_AUDIT
~~~

Đây là pseudocode, không phải thư viện có thể dùng nguyên văn. Những giá trị purpose, assignment, review status và recipient phải đến từ **nguồn đã xác thực/phê duyệt**, không tin chuỗi do client tự gửi.

### 14.3. Policy có thể cần triển khai ở nhiều điểm

- Form/API: **không yêu cầu hoặc không nhận field thừa**.
- Service DTO: chỉ trả trường cần.
- Database: view/column/row privilege khi công nghệ cho phép.
- Event: contract và allowlist theo consumer.
- BI/ETL: chỉ xử lý dữ liệu dẫn xuất phù hợp.
- Log: allowlist và redaction.
- Test: synthetic data và kiểm soát ngoại lệ.
- Backup: bảo vệ nguồn, quyền restore, retention và xóa phù hợp.

**Data owner phê duyệt nhãn không có nghĩa các lớp kỹ thuật này tự động đồng bộ.** Workflow nên có trạng thái **ENFORCEMENT_PENDING/VERIFIED** riêng.

## 15. Metadata quyết định Label review

Một hồ sơ review cần đủ chi tiết để sau nhiều tháng vẫn có thể hiểu **tại sao nhãn được chọn**.

~~~yaml
review_id: LABEL_REVIEW_DEMO_2026_008
asset_id: support.ticket
field_path: message
schema_version: "v4"
trigger: AUTOMATED_FINDING
requested_change:
  previous:
    data_category: FREE_TEXT
    sensitivity: INTERNAL
  proposed:
    data_category:
      - FREE_TEXT
      - POTENTIALLY_PERSONAL
    sensitivity: CONFIDENTIAL
evidence:
  - type: SCANNER_RESULT
    reference_id: SCAN_DEMO_010
  - type: OWNER_CONTEXT
    reference_id: OWNER_CONTEXT_DEMO_002
  - type: CONTROLLED_REVIEW
    reference_id: EVIDENCE_DEMO_003
decision:
  state: APPROVED_WITH_CORRECTION
  approved_data_category:
    - FREE_TEXT
    - POTENTIALLY_PERSONAL
  approved_sensitivity: CONFIDENTIAL
  reviewer_id: authorized_data_reviewer
  decision_owner_id: support_data_owner
  rationale_code: UNPREDICTABLE_FREE_TEXT_CONTENT
  policy_version: "1.0"
controls:
  purpose_scope:
    - ASSIGNED_SUPPORT_CASE
  default_visibility: RESTRICTED_VIEW
  external_export: DENY_UNLESS_SEPARATELY_REVIEWED
  log_raw_value: false
  retention_policy_id: RET_SUPPORT_MESSAGE_V1
enforcement:
  status: PENDING_VALIDATION
  test_evidence_reference: null
review_triggers:
  - NEW_RECIPIENT
  - NEW_PURPOSE
  - SCHEMA_CHANGE
  - FALSE_NEGATIVE_FOUND
  - RETENTION_CHANGE
raw_personal_data_in_review_ticket: false
~~~

Đây là **hồ sơ giả định**, không phải quyết định được phê duyệt trong một hệ thống thật. Các mã evidence phải dẫn tới tài liệu kiểm chứng, không phải nơi chứa credential hoặc dữ liệu cá nhân được mở rộng quyền.

### 15.1. Phân biệt hai trạng thái

- **Label decision state:** reviewer đã xác nhận category/sensitivity/rule hay chưa.
- **Control implementation state:** kiểm soát kỹ thuật đã cập nhật và kiểm thử đạt chưa.

Không đánh đồng **APPROVED** của metadata với **DEPLOYED_AND_VERIFIED**.

### 15.2. Audit trail nên lưu gì?

- Review ID, asset/field/schema version.
- Người tạo yêu cầu và người duyệt.
- Giá trị nhãn cũ và mới.
- Lý do, evidence references và điều kiện.
- Phạm vi/recipient bị ảnh hưởng.
- Ngày hiệu lực, quyết định bị supersede.
- Kết quả triển khai và kiểm thử.
- Các ngoại lệ, thời hạn và người chịu trách nhiệm.

Audit trail **không cần giữ bản rõ dữ liệu nguồn** nếu chỉ để ghi lại quyết định review.

## 16. Chất lượng reviewer và sự bất đồng

Con người hiểu nghiệp vụ nhưng vẫn có thể nhầm lẫn, thiếu thông tin hoặc chịu áp lực về tiến độ.

### 16.1. Các nguồn sai sót thủ công

- Taxonomy có định nghĩa chồng chéo.
- Người duyệt không biết dữ liệu đang được dùng ở đâu.
- Mẫu quá ít hoặc chỉ chọn những bản ghi dễ.
- Reviewer không hiểu dữ liệu kết hợp hoặc suy luận.
- Áp lực chấp thuận release làm việc review qua loa.
- Quyền hạn không rõ: ai có thể phê duyệt hạ mức?
- Không có policy version hoặc reviewer xem quyết định lỗi thời.
- Hệ thống chỉ cho phép chọn một nhãn trong khi field đa category.
- Reviewer bị hiển thị kết quả model quá sớm và bị **automation bias**.

### 16.2. Adjudication

Khi hai reviewer bất đồng:

1. Ghi cả hai nhận định và lý do, không sửa âm thầm.
2. Kiểm tra category definition và ví dụ phản chứng.
3. Xem thêm bằng chứng đã giảm dữ liệu khi cần.
4. Chuyển tới data owner hoặc reviewer độc lập.
5. Nếu vấn đề thuộc điều kiện pháp lý, chuyển đúng chuyên môn.
6. Cập nhật guideline hoặc taxonomy để tình huống sau nhất quán.
7. Lưu quyết định cuối, phạm vi áp dụng và ngày hiệu lực.

Không nên lấy **biểu quyết đa số** làm quy tắc duy nhất cho mọi trường hợp rủi ro cao nếu người tham gia thiếu thẩm quyền hoặc dữ liệu cần thiết.

### 16.3. Đo sự nhất quán

Các cách có thể dùng:

- Tỷ lệ đồng thuận của reviewer trên tập mẫu.
- Tỷ lệ item cần adjudication.
- Kiểm tra mẫu các quyết định đã duyệt.
- Tỷ lệ quyết định bị đảo sau review chất lượng.
- Tỷ lệ FN phát hiện khi kiểm tra nhãn negative.
- Số lần taxonomy phải sửa để giảm nhập nhằng.

**Agreement cao không đảm bảo nhãn đúng** nếu mọi reviewer đều hiểu sai tiêu chí. Cần ground truth đáng tin cậy, đánh giá rủi ro và kiểm tra thực tế.

## 17. Sampling, re-review và audit chất lượng

### 17.1. Không chỉ review các cảnh báo scanner

Nếu chỉ review những trường được hệ thống gắn cờ positive, nhóm có thể giảm false positive nhưng **không biết có bao nhiêu dữ liệu nhạy cảm nằm trong nhóm predicted negative**.

Nên có chương trình **negative sampling** phù hợp:

- Chọn mẫu từ các field/file được dự đoán không nhạy cảm.
- Phân tầng theo nguồn, loại file, môi trường, độ nhạy tiềm năng.
- Tăng mẫu ở văn bản tự do, log, dữ liệu mới và định dạng scanner chưa tốt.
- Reviewer kiểm tra theo cùng taxonomy và lưu ground truth.
- Tổng hợp chỉ số cùng giới hạn sampling và coverage.

Không dùng tỷ lệ FN tìm thấy trong mẫu ưu tiên nguy cơ cao để khẳng định trực tiếp FNR toàn doanh nghiệp nếu cách chọn mẫu không đại diện.

### 17.2. Re-review theo thời điểm và thay đổi

Một nhãn có thể đúng hôm nay nhưng sai khi:

- Thêm trường mới vào JSON.
- Ticket bắt đầu chứa thông tin khác.
- Dữ liệu được JOIN với hệ thống khác.
- Có thêm đối tác hoặc API consumer.
- Field được dùng cho AI training.
- Data owner thay đổi hoặc policy cập nhật.
- Dữ liệu source bị thay đổi cấp độ chi tiết.
- Thêm bản sao/warehouse mới.
- Có sự cố hoặc báo cáo về FN.

Không tự chọn một chu kỳ cố định cho mọi asset. Chu kỳ và trigger cần dựa trên **rủi ro, tần suất thay đổi, phạm vi bên nhận và yêu cầu áp dụng**.

### 17.3. Tiêu chí đóng một kỳ review

Một đợt review nên chỉ được báo là đủ điều kiện khi có:

- Danh sách asset và tỷ lệ bao phủ rõ.
- Các item chưa duyệt hoặc không thể đọc được **được nêu riêng**.
- Ground truth/tiêu chí ổn định ở phạm vi đánh giá.
- Các quyết định có owner và bằng chứng.
- Các thay đổi policy quan trọng đã được kiểm thử.
- Các vấn đề tồn đọng và residual risk có người chịu trách nhiệm.

Số lượng item có trạng thái APPROVED không đủ để kết luận hệ thống đã được bảo vệ.

## 18. Ảnh hưởng của Label review tới data minimization

### 18.1. Gắn nhãn đúng không hợp thức hóa việc thu thập thừa

Giả sử trường **date_of_birth** được phân loại chính xác là dữ liệu cá nhân. Nếu chức năng chỉ cần kiểm tra người dùng đủ tuổi, reviewer vẫn phải hỏi liệu có thể sử dụng **cờ đạt ngưỡng tuổi** thay vì lưu cả ngày sinh.

Kết quả review có thể gồm:

- Xác nhận loại dữ liệu và mức nhạy cảm.
- Đánh dấu ngày sinh **NOT_NECESSARY** cho luồng cụ thể.
- Đề xuất sửa API/form để không thu.
- Đề xuất retention/xóa cho dữ liệu đã thu không còn cần.

**Minimization là quyết định về nhu cầu xử lý**, không chỉ là kỹ thuật che dữ liệu sau khi đã giữ.

### 18.2. Review theo người nhận

| Recipient | Mục đích | Dữ liệu có thể cần | Hướng xử lý |
|---|---|---|---|
| Order Service | Xử lý đơn | Mã đơn, trạng thái, dữ liệu liên quan | Giới hạn theo nghiệp vụ |
| Delivery Partner | Giao đúng đơn | Địa chỉ và kênh liên hệ có điều kiện | Chỉ đơn được phân công |
| Payment Adapter | Đối chiếu thanh toán | Tham chiếu giao dịch phù hợp | Không cần ghi chú hỗ trợ |
| BI Reporting | Tổng hợp vận hành | Chỉ số, nhóm/địa bàn | Không xuất dữ liệu liên hệ bản rõ |
| Support Service | Giải quyết ticket | Trường liên quan tới ticket | Quyền theo case, masking |
| Observability | Chẩn đoán lỗi | Metadata kỹ thuật | Không log request body không cần |
| Testing | Kiểm tra chức năng | Dữ liệu giả với trường hợp biên | Synthetic trước, ngoại lệ có review |

Reviewer có thể xác định **một field cần cho recipient A nhưng không cần cho recipient B**, bất kể sensitivity giống nhau.

### 18.3. Masking có đủ không?

Nếu BI không cần email, nên **omit email** khỏi pipeline. Masking có ích khi người nhận cần một phần giá trị để xác nhận hoặc đối chiếu, nhưng không nên dùng để biện minh chuyển trường không cần qua nhiều kho dữ liệu.

## 19. Retention, deletion, backup và dữ liệu thử trong Label review

### 19.1. Retention theo mục đích

Một field có thể còn cần cho giao dịch hiện hành nhưng không cần sau khi mục đích kết thúc. Review nên ghi:

- Mục đích còn hiệu lực.
- Mốc bắt đầu tính retention.
- Chính sách giữ/hạn chế/xóa tương ứng.
- Ngoại lệ có căn cứ (nếu có), owner và thời hạn.
- Hệ thống và bản sao chịu ảnh hưởng.
- Bằng chứng job xóa hoặc trạng thái không còn xử lý.

**Không tự đặt mọi field một số ngày lưu giống nhau**. Thời hạn phụ thuộc mục đích, loại dữ liệu và nghĩa vụ áp dụng.

### 19.2. Khi review đổi nhãn từ ít nhạy cảm sang nhạy cảm

Ví dụ một dataset được xem INTERNAL nhưng phát hiện chứa địa chỉ chính xác:

1. Sửa nhãn và policy.
2. Kiểm tra những ai đã đọc/xuất trong giai đoạn nhãn cũ.
3. Xem các bản sao ở BI, log, export, cache và đối tác.
4. Xem retention và quyền mới cần áp dụng.
5. Nếu có dữ liệu dùng sai mục đích hoặc rò rỉ, chuyển quy trình xử lý sự cố và nghĩa vụ liên quan.
6. Kiểm tra dữ liệu test/backup.
7. Ghi residual risk và bằng chứng đã xử lý.

Không chỉ sửa catalog rồi coi những bản sao cũ đã tự thay đổi nhãn.

### 19.3. Backup và restore

Một nhãn cấp field có thể không được lưu trực tiếp trong mọi snapshot. Cần:

- Bảo vệ bản sao theo độ nhạy thực tế của nội dung nguồn.
- Kiểm soát quyền restore và nơi phục hồi.
- Áp lại policy hiện hành khi hệ thống phục hồi.
- Reconcile các quyết định xóa/hạn chế đã có trong thời gian snapshot được tạo.
- Không mặc định xóa trong DB chính đồng nghĩa xóa tức thời mọi backup.

### 19.4. Non-production và test data

Review nên ưu tiên **synthetic data** cho test. Nếu phát hiện test fixture chứa dữ liệu thật, điều cần làm có thể là **thay dữ liệu, xử lý bản sao, kiểm tra commit history** chứ không chỉ nâng nhãn fixture thành CONFIDENTIAL.

## 20. Ví dụ xuyên suốt: review nhãn của Order Service

Giả sử một nền tảng thương mại điện tử có các field:

| Field | Nhãn hiện tại | Đề xuất mới | Vấn đề reviewer cần giải quyết |
|---|---|---|---|
| order_id | INTERNAL | INTERNAL | Có thể dùng để mở hồ sơ không? |
| customer_email | INTERNAL | PERSONAL_CONTACT/CONFIDENTIAL | Mục đích, quyền, masking |
| shipping_address | CONFIDENTIAL | CONFIDENTIAL | Bên nhận nào và retention? |
| payment_reference | INTERNAL | FINANCIAL_TRANSACTION | Có thể dùng để truy xuất hoặc thao tác giao dịch? |
| support_note | INTERNAL | FREE_TEXT/POTENTIALLY_SENSITIVE | Nội dung không đoán được |
| delivery_zone | CONFIDENTIAL kế thừa | INTERNAL sau review | Có nhận diện lại khi kết hợp không? |
| auth_token_in_log | INTERNAL | AUTHENTICATION_SECRET/HIGHLY_SENSITIVE | Cần loại khỏi log và thu hồi nếu có hiệu lực |
| weekly_order_count | CONFIDENTIAL kế thừa | Đánh giá mức mới | Nhóm nhỏ, bí mật kinh doanh |

### 20.1. Trường customer_email

- **Review:** xác minh category PERSONAL_CONTACT.
- **Necessity:** chỉ những mục đích cần kênh email.
- **Enforcement:** dịch vụ thông báo có quyền theo nhiệm vụ, BI không được nhận raw email.
- **Test:** API báo cáo và event không chứa email.
- **Retention:** theo purpose/điều kiện áp dụng, không chỉ theo mức CONFIDENTIAL.

### 20.2. Trường support_note

- **Review:** đánh dấu văn bản tự do có khả năng chứa thông tin nhạy cảm.
- **Design:** giới hạn đầu vào, hỗ trợ redaction, tách nội dung khỏi sự kiện và log.
- **Access:** chỉ nhân viên xử lý ticket được phân công.
- **Sampling:** review các mẫu âm tính để phát hiện địa chỉ hoặc thông tin ngoài dự kiến.
- **Retention:** có policy cho ticket và các bản dẫn xuất liên quan.

### 20.3. Tập delivery_zone

- **Review:** đã được biến đổi từ địa chỉ chi tiết.
- **Questions:** còn order_id không; vùng có quá nhỏ không; BI có dữ liệu phụ trợ không?
- **Decision:** chỉ hạ mức khi đã có bằng chứng cho tập dẫn xuất và phạm vi bên nhận.
- **Enforcement:** vẫn tách BI khỏi bảng chứa địa chỉ gốc.

### 20.4. Token trong log

- **Review:** không chỉ đánh dấu HIGHLY_SENSITIVE.
- **Immediate response:** xem có credential có hiệu lực không và xử lý thu hồi/luân chuyển phù hợp; chặn ghi bản rõ tiếp.
- **Scope:** kiểm tra nơi log được sao chép, ai có quyền và thời hạn lưu.
- **Closure:** có bằng chứng không còn tạo bản sao secret, quyền và retention được xử lý.

Đây là tình huống giả định, không phải chỉ dẫn rằng mọi hệ thống luôn sử dụng đúng các mức minh họa trên.

## 21. Kiểm thử Label review và kiểm soát theo quyết định

### 21.1. Kiểm thử không tự duyệt nhãn chưa xác minh

~~~text
GIVEN a newly discovered field has review_state = NEEDS_REVIEW
WHEN an external consumer requests it
THEN export is denied or routed through approved review workflow
AND the field is not automatically classified PUBLIC
~~~

### 21.2. Kiểm thử người đề xuất không thể tự hạ mức

~~~text
GIVEN actor A proposes to downgrade shipping_address
AND policy requires independent approval for this risk tier
WHEN actor A attempts to approve the same change
THEN approval is blocked
AND an auditable decision event is recorded
~~~

### 21.3. Kiểm thử nhãn mới được thực thi

~~~text
GIVEN customer_email is reviewed as PERSONAL_CONTACT / CONFIDENTIAL
WHEN reporting_service requests an order report
THEN raw customer_email is omitted
AND the response contains only fields approved for OPERATIONS_REPORTING
~~~

### 21.4. Kiểm thử quyền theo bản ghi

~~~text
GIVEN delivery_partner is assigned to order_A only
WHEN it reads shipping_address of order_B
THEN access is denied
AND a safe audit event records the attempt
~~~

### 21.5. Kiểm thử log và nguồn chưa được quét

~~~text
GIVEN controlled fake sensitive markers are included in a test request
WHEN normal and exception paths execute
THEN no raw marker appears in approved log sinks

GIVEN an image file cannot be inspected by the current detector
WHEN catalog state is resolved
THEN coverage_state = UNSCANNED_OR_UNSUPPORTED
AND review_state is not APPROVED_PUBLIC
~~~

### 21.6. Kiểm thử thay đổi lineage và retention

~~~text
GIVEN analytics introduces a new JOIN with personal data
WHEN the derived dataset is prepared for sharing
THEN classification and recipient review must run
AND external export remains blocked until the applicable decision is approved

GIVEN a reviewed field's purpose has ended
WHEN lifecycle processing runs
THEN cleanup follows the effective retention policy
AND copy and restore handling are checked against the deletion decision
~~~

Các kiểm thử trên diễn đạt **yêu cầu**, không chứng minh hệ thống thật đã đáp ứng. Cần chạy test và lưu evidence từ cấu hình/đường dữ liệu thực, sử dụng dữ liệu giả thay vì secret hoặc thông tin khách thật.

## 22. Chỉ số giám sát chất lượng Label review

| Chỉ số | Cách diễn giải |
|---|---|
| **Review coverage** | Tỷ lệ asset/field trong phạm vi có trạng thái và owner rõ |
| **Pending high-risk reviews** | Item nguy cơ cao chưa có kết luận |
| **Time to decision theo tier** | Khả năng xử lý không để tồn đọng rủi ro |
| **Reversal rate** | Tỷ lệ quyết định bị thay do phát hiện sai sót |
| **Reviewer disagreement** | Mức rõ ràng của taxonomy và guideline |
| **FN found in negative sampling** | Dữ liệu nhạy cảm bị bỏ sót trong tập được kiểm tra |
| **FP exception rate** | Lượng cảnh báo nhầm/ngoại lệ, xem nguy cơ exception quá rộng |
| **Downclassification count** | Các quyết định hạ mức, đặc biệt khi mở rộng chia sẻ |
| **Policy deployment lag** | Khoảng cách giữa duyệt nhãn và thực thi |
| **Enforcement test pass rate** | Tỷ lệ control được kiểm thử đạt theo mẫu đã xác định |
| **Unknown/unsupported asset count** | Vùng chưa đủ bằng chứng để phê duyệt |
| **Missing lineage/recipient** | Asset thiếu thông tin đường đi hoặc bên nhận |
| **Retention/deletion exceptions** | Dữ liệu quá hạn hoặc bản sao chưa xử lý |
| **Re-review trigger response** | Mức độ đáp ứng khi schema/purpose/recipient thay đổi |

Chỉ số nên có **tử số, mẫu số, cách chọn mẫu và phạm vi**. Số lượng quyết định APPROVED cao không đảm bảo ít FN nếu nhóm review chỉ xem cảnh báo dương tính và bỏ qua tài sản chưa được quét.

### 22.1. Không tối ưu một metric đơn lẻ

Ví dụ giảm thời gian xử lý review bằng việc tự động APPROVED mọi item dưới ngưỡng confidence nào đó có thể làm **tốc độ tăng nhưng chất lượng giảm**. Cần theo dõi song song chất lượng nhãn, số lượng item tồn, bằng chứng triển khai và rủi ro còn lại.

### 22.2. Review hiệu quả là giảm rủi ro thực tế

Những dấu hiệu tích cực:

- Ít raw PII/secret lọt vào log, test và event.
- Field mới không tự xuất sang consumer không được duyệt.
- Dataset dẫn xuất có lineage và quyết định phù hợp.
- Tồn đọng review rủi ro cao được xử lý có trách nhiệm.
- Quyết định hạ mức được kiểm chứng bằng tác động và khả năng nhận diện.
- Retention/xóa và bản sao được xử lý theo policy.

## 23. Sai lầm thường gặp

| Sai lầm | Hậu quả | Cách xử lý |
|---|---|---|
| “Label review = bấm Approve” | Thiếu chứng cứ, sai category hoặc purpose | Review theo taxonomy, rủi ro và ngữ cảnh |
| Chỉ rà soát nhãn nhạy cảm do scanner phát hiện | Không tìm được false negative | Negative sampling và coverage review |
| Coi không thấy dữ liệu nhạy cảm là PUBLIC | Nguồn chưa quét được xuất rộng | NEEDS_REVIEW/UNSCANNED và mặc định an toàn |
| Chỉ dựa tên field | Bỏ sót dữ liệu hỗn hợp trong FREE_TEXT | Xem mẫu, schema, owner và lineage |
| Gộp category, classification và purpose | Không biết bảo vệ và sử dụng theo mục đích | Thuộc tính và rule riêng |
| Người đề xuất tự duyệt hạ mức | Xung đột lợi ích | Independent approval theo rủi ro |
| Nhãn cấp bảng làm cho mọi field giống nhau | Over-sharing/over-restriction | Field-level review và projection |
| Gán nhãn thấp sau hashing/masking | Vẫn có khả năng liên kết hoặc giải mã | Review dữ liệu dẫn xuất |
| Chọn nhãn mới nhất khi xung đột | Cập nhật sau cùng có thể sai | Conflict workflow, source of truth |
| Phê duyệt metadata nhưng không sửa policy | Dữ liệu vẫn xuất hoặc được log sai | Enforce và test sau review |
| Lưu raw PII trong review ticket | Tạo bản sao nhạy cảm mới | Evidence ref, redaction, quyền xem |
| Nâng nhãn secret nhưng vẫn để ở code/log | Credential vẫn có thể bị dùng | Loại secret, revoke/rotate và rà soát bản sao |
| Review không có version | Không biết quyết định nào có hiệu lực | Policy/version và audit trail |
| Không re-review khi thêm consumer | Nhãn đúng nhưng đường chia sẻ sai | Trigger purpose/recipient/schema |
| Chỉ nhìn dashboard số ticket đã đóng | Che giấu FN và enforcement gap | Theo dõi coverage, review quality và test |
| Gắn retention ID rồi coi như đã xóa | Dữ liệu vẫn ở cache, BI, backup | Lifecycle job, evidence, restore controls |
| Cho reviewer tải cả kho khách hàng | Tăng nguy cơ rò dữ liệu trong quá trình review | Mẫu tối thiểu, quyền, redaction |
| Hạ mức để giải quyết khó khăn của BI | Mở rộng truy cập bản rõ | Dùng derived aggregate hoặc view |
| Không phân biệt quyết định và triển khai | APPROVED nhưng control chưa chạy | Hai trạng thái và nghiệm thu kỹ thuật |

## 24. Bài tập thực hành: review nhãn trước khi chia sẻ dữ liệu

**Tình huống:** nhóm phát triển dịch vụ đơn hàng thêm hai field **recipient_phone** và **delivery_comment** vào JSON OrderCreated. Scanner phát hiện phone, nhưng không gắn cờ comment. Data catalog cũ ghi event là INTERNAL và một đối tác vận chuyển muốn nhận toàn bộ event. Nhóm báo cáo muốn dùng event để phân tích số lượng giao hàng theo vùng.

Một số dữ kiện giả định:

- **recipient_phone** có thể cần khi đối tác giao đúng đơn cần liên hệ.
- **delivery_comment** là văn bản tự do, có thể chứa hướng dẫn địa chỉ và dữ liệu ngoài dự kiến.
- Nhóm BI cần số đơn theo vùng/tuần.
- Có môi trường test và log dùng dữ liệu event.
- Đội dự án muốn phê duyệt nhanh để phát hành.

### 24.1. Yêu cầu

1. Xác định data category và mức nhạy cảm cần review cho hai field.
2. Phân biệt **đã phát hiện nhạy cảm** với **chưa phát hiện** và **chưa được quét**.
3. Viết danh sách bằng chứng cần có trước khi owner quyết định.
4. Lập ma trận purpose/necessity cho đối tác vận chuyển và BI.
5. Đề xuất workflow review có trạng thái, người đề xuất, reviewer và người phê duyệt.
6. Nêu lý do không thể tự coi **delivery_comment** là INTERNAL chỉ vì scanner không cảnh báo.
7. Thiết kế payload theo consumer với field allowlist.
8. Đề xuất cách test quyền theo đơn và log không chứa dữ liệu không cần.
9. Nếu comment đã được gửi cho nhiều consumer, nêu cách xử lý bản sao/lineage và retention.
10. Xác định tiêu chí để release được phép tiếp tục.

### 24.2. Hướng giải tham khảo

| Field | Category có thể cần | Review |
|---|---|---|
| recipient_phone | PERSONAL_CONTACT | Xác minh tính cần thiết cho giao đúng đơn, quyền theo assignment, retention |
| delivery_comment | FREE_TEXT/POTENTIALLY_SENSITIVE | Hạn chế thu thập, xem nội dung/điều kiện, không tự tin vào negative |
| delivery_zone (nếu tạo) | DERIVED_LOCATION | Đánh giá khả năng liên kết, nhóm nhỏ và chia sẻ |
| weekly_delivery_count | AGGREGATED_METRIC | Review dataset đầu ra, không dùng bản rõ ngoài nhu cầu |

**Đối tác giao:** chỉ nhận **đơn được phân công**, mã đơn, nơi giao và kênh liên hệ khi cần. Không tự gửi toàn bộ event hoặc lịch sử dữ liệu.

**BI:** nhận **vùng, tuần và chỉ số** được tổng hợp, không cần số điện thoại hoặc ghi chú giao hàng bản rõ.

**Workflow:** NEW → NEEDS_REVIEW → (NEEDS_MORE_EVIDENCE / ESCALATED) → APPROVED → ENFORCEMENT_PENDING → VERIFIED. Trạng thái cụ thể có thể khác theo hệ thống nhưng phải phân biệt **decision** và **implementation**.

**Nếu comment đã lan:** kiểm kê consumer, event archive, queue, log, BI, test, backup và bên nhận; xem quyền, mục đích, bản sao và việc giữ/xóa theo chính sách; sửa contract và đánh giá tác động có liên quan.

### 24.3. Kiểm thử mẫu

~~~text
GIVEN OrderCreated v2 contains recipient_phone and delivery_comment
WHEN event is published for operations_analytics
THEN payload does not contain raw recipient_phone or delivery_comment

GIVEN delivery_partner is assigned to order_A only
WHEN partner asks for recipient_phone of order_B
THEN access is denied and a safe audit event is recorded

GIVEN delivery_comment has review_state = NEEDS_REVIEW
WHEN a new external consumer requests it
THEN the request is denied or routed to an approved review process
AND the field is not treated as PUBLIC
~~~

**Điều kiện release:** các field được xử lý đúng mục đích, contract theo consumer đã được cập nhật và kiểm thử; nhãn còn cần review không được tự động xuất; dữ liệu thừa trong log/test đã được xử lý; các điểm rủi ro còn lại có owner và quyết định rõ.

## 25. Checklist triển khai Label review

- [ ] Có taxonomy rõ cho category, sensitivity, purpose, necessity và retention.
- [ ] Asset/field có định danh, owner, schema version và nguồn/lineage.
- [ ] Nhãn dự đoán được phân biệt với nhãn đã được reviewer/owner duyệt.
- [ ] Các asset chưa quét hoặc không hỗ trợ có trạng thái riêng, không bị coi là negative đã xác minh.
- [ ] Có trigger cho field mới, đổi schema, mục đích, bên nhận, drift và sự cố.
- [ ] Review item lưu lý do, bằng chứng tối thiểu, reviewer, người phê duyệt, version và thời điểm.
- [ ] Có phân tầng rủi ro và escalation phù hợp.
- [ ] Quyết định hạ mức/mở rộng quyền có kiểm tra độc lập theo policy.
- [ ] Nhãn xung đột được giải quyết có audit, không chọn last-write-wins.
- [ ] Có negative sampling, adjudication và kiểm tra chất lượng reviewer.
- [ ] Review không làm lộ thêm secret hoặc dữ liệu cá nhân trong ticket, log và mẫu kiểm tra.
- [ ] Purpose/necessity được đánh giá theo field, operation, recipient và ngữ cảnh.
- [ ] Data minimization ưu tiên bỏ trường không cần trước khi masking.
- [ ] Nhãn đã duyệt được kết nối tới API, SQL, event, ETL, BI, logging và export policy.
- [ ] Quyền theo bản ghi và assignment được kiểm tra ngoài field-level label.
- [ ] Dữ liệu dẫn xuất sau JOIN/masking/aggregation có review riêng.
- [ ] Retention và xóa được theo dõi ở nguồn, cache, queue, export, log, backup, test và đối tác.
- [ ] Quyết định label và triển khai control có trạng thái nghiệm thu riêng.
- [ ] Có kiểm thử policy, regression và evidence cho luồng dữ liệu quan trọng.
- [ ] Các kết quả review có review due/trigger và hồ sơ thay đổi đủ để kiểm toán.

**Ghi nhớ:** **Label review** là bước **xác minh có trách nhiệm** trong phân loại thủ công: dùng taxonomy, bằng chứng, kiến thức nghiệp vụ và đánh giá tác động để ra quyết định về nhãn. Một review hiệu quả không dừng ở chữ **APPROVED**; nó phải dẫn tới **giới hạn thu thập và chia sẻ, phân quyền, masking, retention, xóa và kiểm thử** trên đúng những đường dữ liệu đang tồn tại. Với nhãn thiếu, xung đột hoặc chưa đủ tin cậy, cần quản lý trạng thái và bảo vệ mặc định phù hợp cho đến khi có quyết định có căn cứ.

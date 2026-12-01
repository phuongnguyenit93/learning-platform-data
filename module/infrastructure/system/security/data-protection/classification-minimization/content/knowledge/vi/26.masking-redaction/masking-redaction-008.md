# Dynamic masking: Che dữ liệu động theo người nhận, mục đích và ngữ cảnh truy cập

> **Chương:** Masking và redaction  
> **Chủ đề:** Dynamic masking  
> **Phạm vi:** Trong mô-đun SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION, dynamic masking là một kiểm soát tiết lộ dữ liệu theo thời gian truy cập. Nó kết nối kiểm kê, nhãn nhạy cảm, purpose, quyền theo field/record, masking và redaction, encryption, retention, xóa, và kiểm soát dữ liệu tại log, API, file, bản sao và môi trường thử nghiệm.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích **dynamic masking** là che hoặc biến đổi giá trị **theo chính sách và ngữ cảnh của lần đọc**, thay vì sửa giá trị gốc trong kho dữ liệu.
2. Phân biệt **full masking, partial masking, format-preserving display, token/reference, derived status và aggregation** với **static masking, redaction thực, encryption, pseudonymization, anonymization**.
3. Thiết kế quyết định hiển thị theo **actor, action, tenant, purpose, quan hệ nhiệm vụ, nhãn, field, record, kênh, thời điểm và trạng thái dữ liệu**.
4. Xác định thứ tự **row authorization → field disclosure decision → projection/transform tại trusted boundary → output minimization**, không dùng masking làm thay thế authorization.
5. Triển khai nguyên tắc này tại **API/DTO, Spring Boot, SQL/view, data warehouse, GraphQL, export, search, log và streaming**, nhận diện giới hạn của database dynamic data masking.
6. Kiểm soát **side channel** qua filter/sort/count, pagination, errors, caching, query inference, metadata, liên kết dữ liệu và nội dung đã bị thu thập ở downstream.
7. Kết hợp dynamic masking với **application-level encryption, key access, retention, data accuracy, access revoke, label conflict và bản sao của dữ liệu**.
8. Viết pseudo policy-as-code, code minh họa và test matrix để chứng minh dữ liệu raw không rời ranh giới cho recipient không được phép.

## 1. Dynamic masking là gì?

**Dynamic masking** là cơ chế tạo **biểu diễn dữ liệu được phép tiết lộ tại thời điểm một actor/consumer truy cập**, căn cứ vào chính sách và ngữ cảnh hiện hành. Giá trị nguồn thường được giữ nguyên trong hệ thống được bảo vệ; response hoặc kết quả truy vấn **bị lược bỏ, che, tổng hợp hoặc chuyển thành dạng ít tiết lộ hơn** cho người nhận không cần xem raw.

Ví dụ có một số liên hệ đã được xác minh ở hệ thống giao hàng:

~~~text
Raw trong vùng được bảo vệ:  +84 90 123 4567
Support xem trạng thái:      •••• 4567
Courier đang được giao:     Contact relay reference
Analytics theo vùng:        Không có số điện thoại
Investigation reviewer:     Raw chỉ theo case và quyền đã phê duyệt
Unassigned user:            Không được truy cập record
~~~

Các giá trị trên chỉ để minh họa. Hình thức che cụ thể phải phù hợp mục đích; **4 chữ số cuối vẫn có thể là dữ liệu cá nhân** hoặc giúp đối chiếu định danh. Trong nhiều trường hợp **contact relay hoặc trạng thái đã xác minh** an toàn và đủ dùng hơn hiển thị một phần raw contact.

Điểm cốt lõi: **cùng một trường nguồn có thể có output khác nhau cho những actor và mục đích khác nhau**. Cơ chế không tự cập nhật hoặc xóa raw data trong database, và không mặc nhiên sửa tất cả bản sao đã tồn tại.

### 1.1. Dynamic ở đâu?

Tính động nằm ở việc đánh giá **chính sách hiệu lực trên mỗi request/job/query** hoặc theo các mốc reauthorization đã thiết kế. Có thể thay đổi khi:

- actor chuyển role hoặc rời một case;
- một shipment chuyển từ IN_PROGRESS sang COMPLETED;
- nhãn tăng mức nhạy cảm sau review;
- purpose hoặc điều kiện xử lý thay đổi;
- phiên quyền tạm JIT hết hạn;
- recipient chỉ cần aggregate thay vì raw;
- một dữ liệu bị đánh dấu disputed;
- chính sách được phát hành version mới.

**Không phải cứ thay ký tự bằng dấu sao trong frontend là dynamic masking đúng nghĩa bảo mật.** Nếu browser nhận full value rồi mới che bằng CSS/JavaScript, raw vẫn có trong network, bộ nhớ, DevTools và có thể trong analytics.

## 2. Masking khác redaction, encryption và xóa như thế nào?

| Cơ chế | Tác động chính | Giá trị nguồn còn? | Điều không bảo đảm |
| --- | --- | --- | --- |
| **Dynamic masking** | Biến đổi/giảm dữ liệu tại đường đọc theo ngữ cảnh | Thường còn | Không xóa dữ liệu hoặc mọi bản copy |
| **Static masking** | Tạo dữ liệu đã biến đổi lâu dài, thường cho bản sao/test | Có thể còn ở nguồn, bản test đổi | Không tự vô danh hoặc giải quyết mọi rủi ro liên kết |
| **Redaction thực** | Loại phần thông tin khỏi tài liệu/bản phát hành | Nguồn có thể còn | Không tự thu hồi bản phát trước |
| **Application-level encryption** | Bảo vệ dữ liệu trước khi lưu/đi qua boundary | Còn ở dạng ciphertext | Không giảm nhu cầu raw hay quyền decrypt |
| **Tokenization** | Thay giá trị bằng token, quản lý mapping ở vùng tách biệt | Có thể còn trong vault | Token vẫn có khả năng liên kết |
| **Pseudonymization** | Giảm liên kết trực tiếp bằng mã giả, có thông tin bổ sung riêng | Thường còn khả năng liên kết qua mapping | Không phải anonymization |
| **Anonymization** | Xử lý nhằm ngăn nhận diện theo tiêu chí và bối cảnh đánh giá | Tùy thiết kế | Không thể mặc định kết luận chỉ nhờ che một field |
| **Data deletion** | Xử lý loại dữ liệu khỏi scope/kho theo lifecycle | Có thể còn bản sao/ngoại lệ | Không tự ngăn mọi quyền ở hệ thống khác |
| **Access revoke** | Ngăn actor truy cập mới khi quyền hết | Thường còn | Không xóa file người nhận đã tải |

**Dynamic masking là một kiểm soát tiết lộ**, không phải giấy phép thu thập thêm. Nếu một consumer chỉ cần mã trạng thái, **không gửi raw field lẫn bản đã che** vẫn là lựa chọn tối thiểu hơn.

### 2.1. Phân biệt redaction trong tài liệu

Một PDF được **che đen bằng lớp hiển thị** nhưng còn text layer hoặc annotation vẫn có thể để lộ nội dung; đó không phải **redaction thực đã kiểm chứng**. Dynamic masking cho viewer có thể dùng trong phiên đọc, còn **file được tải ra** phải được tạo thành bản redacted/limited có kiểm tra các lớp ẩn nếu người nhận không được phép thấy raw.

## 3. Threat model: Dynamic masking bảo vệ khỏi ai và khỏi điều gì?

Các rủi ro thường gặp:

- Nhân viên nội bộ cần tra cứu trạng thái đơn nhưng không cần số liên hệ nguyên bản.
- Một đối tác chỉ cần biết hồ sơ đã được xác minh.
- Role BI có quyền query nhiều cột hơn nhu cầu thống kê.
- API trả nguyên entity và client tự bỏ các trường nhạy cảm.
- Log/trace ghi response raw trước khi masking.
- Cache dùng chung lưu response raw rồi phục vụ cho người có quyền thấp.
- Người dùng đoán giá trị raw qua filter, sort, count, lỗi hoặc export.
- Một service đã mất assignment vẫn giữ policy ALLOW cache cũ.
- OCR text hoặc dữ liệu free text chứa thông tin nhạy cảm không có field label rõ.
- Một người có quyền masked access dùng endpoint khác để tải raw file.

### 3.1. Ranh giới tin cậy

Một mục tiêu thiết kế là **plaintext không rời ranh giới đáng tin tới recipient không được phê duyệt**. Nhưng cần phân biệt:

1. **Storage:** có thể giữ raw hoặc ciphertext theo chính sách.
2. **Trusted compute:** xử lý dữ liệu cần thiết để mask/aggregate.
3. **Decision boundary:** xác minh actor, task, purpose, row, field và label.
4. **Egress boundary:** gửi response, event, file, log hoặc data product cho recipient.

Nếu masking diễn ra **sau** khi gateway đã log full body hoặc sau khi producer phát event raw, dữ liệu thừa đã rời boundary trước khi được che.

### 3.2. Hạn chế quan trọng

Dynamic masking không tự bảo vệ khỏi actor có quyền raw được phê duyệt nhưng cố tình sử dụng sai mục đích, máy client đã bị chiếm quyền hoặc plaintext trong RAM của service. Cần **least privilege, audit, rate limits, purpose controls, monitoring và bảo vệ thiết bị**.

## 4. Xác định field nào cần che theo mục đích

Một bài toán dynamic masking bắt đầu từ **field inventory và purpose**, không từ regex.

| Field/category | Purpose minh họa | Dạng ít dữ liệu hơn có thể đủ | Lưu ý |
| --- | --- | --- | --- |
| recipientPhone | Xác nhận đúng đơn | Last 4 digits hoặc trạng thái contact verified | Chữ số cuối vẫn có thể nhận diện |
| recipientPhone | Liên lạc giao hàng | Relay contact/token | Raw chỉ khi thật sự cần |
| deliveryAddress | Báo cáo hoạt động | RegionCode/zone aggregate | Không phát địa chỉ chi tiết |
| paymentInstrument | Nhận biết phương thức thanh toán | Brand + last 4 nếu chính sách cho phép | Không lộ PAN đầy đủ |
| email | Xác nhận đã đăng ký | Email masked hoặc trạng thái | Tên miền/chuỗi còn có thể nhạy cảm |
| dateOfBirth | Xác minh điều kiện tuổi | ageEligible hoặc ageBand | Ngưỡng cần kiểm soát |
| identityDocument | Xác nhận đã đối chiếu | verified status + evidenceRef | Ảnh và OCR có vòng đời riêng |
| healthNote | Điều phối hoạt động ngoài mục đích y tế | Không phát trường | Mask không thay mục đích |
| freeTextNote | Nhiệm vụ đặc thù | Trích đoạn đã review hoặc ẩn toàn bộ | PII có thể nằm trong câu tự do |
| GPS/location | Thống kê logistics | Vùng/thời điểm coarse | Cần đánh giá nhóm nhỏ và liên kết |
| IP/device ID | Chẩn đoán kỹ thuật | Event code hoặc hash/token có scope | Hash không tự làm vô danh |
| signed URL/token | Hiển thị hoặc hỗ trợ | Không phát trong log/BI | Đây có thể là bearer secret |

**Không đặt một mask chung cho mọi field có nhãn Confidential.** Một trường cần **full suppression**, trường khác có thể **status-only**, còn trường raw cần quản trị bằng authorization riêng.

### 4.1. “Optional” và “mask” là hai câu hỏi

Một field **không cần thu** thì không nên thu chỉ để có cái che. Một field cần thu cho nhiệm vụ A nhưng không cần cho B nên được **loại khỏi đầu ra B**, thay vì luôn trả bản masked. Data minimization trước, rồi mới chọn biểu diễn cho những field thật sự cần tồn tại.

## 5. Các chế độ che/giảm tiết lộ

| Chế độ | Hành vi | Ví dụ | Rủi ro |
| --- | --- | --- | --- |
| **OMIT** | Không có field trong output | Không trả recipientPhone | Client có thể suy luận qua field presence nếu schema không thống nhất |
| **NULL/UNAVAILABLE** | Trả trạng thái không có quyền hoặc không sẵn dùng theo contract | phoneStatus=RESTRICTED | Phải phân biệt NULL thật với bị ẩn |
| **FULL_MASK** | Thay toàn giá trị bằng chuỗi đại diện | "••••" | Độ dài hoặc giá trị đặc biệt có thể bị lộ |
| **PARTIAL_MASK** | Chỉ giữ phần được duyệt | "•••• 4567" | Last digits/domain có thể nhận diện |
| **COARSE_GRAIN** | Giảm độ chính xác | District thay địa chỉ cụ thể | Nhóm nhỏ có thể vẫn nhận diện |
| **STATUS_ONLY** | Chỉ trả kết luận cho tác vụ | documentVerified=true | Kết luận cũng có thể nhạy cảm |
| **REFERENCE/TOKEN** | Thay bằng mã truy cập có kiểm soát | contactRelayRef | Token mapping cần bảo vệ, có thể liên kết |
| **AGGREGATE** | Tổng hợp có kiểm soát | ordersByRegion | Query differencing và small groups |
| **REDACTED_DOCUMENT** | Tạo tài liệu đã loại vùng nhạy cảm thực | PDF phát hành hẹp | Cần kiểm tra text layer/metadata |
| **RAW** | Cho biết giá trị nguồn | Địa chỉ chi tiết | Chỉ khi authorization và purpose phù hợp |
| **DENY** | Không cho truy cập resource/action | HTTP status được thiết kế an toàn | Không được dùng mask thay cho deny toàn record |

**OMIT khác DENY**: actor không có quyền với record phải bị chặn đúng cơ chế; không trả một object toàn dấu sao để lộ sự tồn tại của tài nguyên nhạy cảm.

### 5.1. Một biểu diễn ít dữ liệu hơn chưa chắc là masking ký tự

Nếu Support chỉ cần xác nhận có contact hợp lệ, **boolean contactVerified** có thể phù hợp hơn “****4567”. Nếu Analytics chỉ cần số đơn theo vùng, **aggregation** tối ưu hơn gửi từng bản ghi có địa chỉ đã che.

## 6. Từ policy đến quyết định runtime

Dynamic masking thường cần ít nhất các thuộc tính:

| Dimension | Ví dụ |
| --- | --- |
| Actor identity | userRef/serviceRef, tenantRef, trạng thái tài khoản |
| Role/entitlement | Support, Courier, Analytics; quyền cụ thể |
| Relationship | assigned_to shipment/case, delegated access |
| Action | read_summary, read_masked, read_raw, export, share_external |
| Purpose | active_delivery, support_case, incident_review |
| Record scope | orderRef, caseRef, tenant, owner |
| Field | recipientPhone, address, identityDocument |
| Label/category | Confidential/Restricted và category |
| Lifecycle | active/completed, disputed, retention restricted |
| Channel | API, UI, export, event, webhook, BI |
| Device/session/time | Ngữ cảnh được phê duyệt, validity |
| Policy version | Rule đã được công bố, quyết định hiệu lực |

### 6.1. Ma trận quyền ví dụ

| Actor/purpose | Đơn được phép? | recipientPhone | address | document |
| --- | --- | --- | --- | --- |
| Khách xem đơn của mình | Theo ownership | MASKED hoặc raw trong workflow riêng | Hiển thị theo quyền chủ thể | Chỉ file đã được duyệt |
| Support xử lý trạng thái | Chỉ case được phân công | MASK_LAST4 khi cần xác minh | REGION_ONLY | OMIT |
| Courier đang giao | Chỉ chuyến đang được giao | RELAY hoặc RAW có giới hạn | RAW địa chỉ phục vụ giao | OMIT |
| Courier đã kết thúc | Không còn active assignment | DENY raw; có thể status nhiệm vụ | DENY raw | DENY |
| Analytics | Chỉ dataset/report được phép | OMIT | REGION_AGGREGATE | OMIT |
| Security reviewer | Theo case/JIT/break-glass | RAW nếu thật sự cần | RAW nếu thật sự cần | Viewer có kiểm soát |
| Partner notification | Event đã được duyệt | OMIT | OMIT | OMIT |
| Người lạ/tenant khác | Không | DENY | DENY | DENY |

Đây là **ma trận nghiệp vụ tham khảo**, không phải quy tắc pháp lý phổ quát. Quyền của chủ thể dữ liệu đối với thông tin của mình và những nhiệm vụ thiết yếu phải được xây dựng theo chính sách áp dụng, không suy từ ma trận ví dụ.

### 6.2. Không chọn chế độ dựa role duy nhất

Một actor có role Support nhưng không được giao case A **không có quyền masked access cho case A chỉ vì role**. Ngược lại, một reviewer được ủy quyền đặc biệt có thể có quyền raw trong thời gian hẹp. Điều kiện **row/case/purpose** phải được đánh giá trước khi chọn mask.

## 7. Thứ tự enforcement đúng: Row, field, output

Một thiết kế an toàn thường đi theo thứ tự:

~~~mermaid
flowchart TD
    A[Request của actor/consumer] --> B[Authenticate + trusted tenant]
    B --> C[Authorize action và row/case scope]
    C --> D{Có quyền trên resource?}
    D -->|Không| E[DENY an toàn + audit metadata]
    D -->|Có| F[Load purpose, field labels, assignment, policy]
    F --> G[PDP chọn field mode + obligations]
    G --> H{Cần raw cho output?}
    H -->|Không| I[Projection status/ref/aggregate]
    H -->|Có, được phép trong trusted compute| J[Fetch/decrypt tối thiểu]
    J --> K[Server-side mask hoặc raw theo quyết định]
    I --> L[Response DTO allowlist]
    K --> L
    L --> M[No raw logging/cache/export ngoài policy]
    N[Revoke/label/workflow changes] --> F
~~~

### 7.1. Row-level authorization là điều kiện trước

Ngay cả thông điệp “đơn này có số liên hệ” cũng có thể làm lộ **sự tồn tại hoặc mối quan hệ của một hồ sơ**. Do đó phải kiểm tra actor có được biết record/case tồn tại không trước khi trả một field masked.

### 7.2. Masking sớm nhưng không tự làm lộ dữ liệu ở pipeline

Lý tưởng là **projection/giảm độ chi tiết càng gần nguồn được phép càng tốt**. Nếu backend load raw, chuyển qua nhiều service rồi mới che trước UI, dữ liệu có thể bị lưu trong log, trace, queue, cache hoặc service trung gian.

### 7.3. DENY, OMIT, MASKED và RAW có ý nghĩa riêng

Một policy engine nên trả **action và obligations** rõ, không chỉ boolean ALLOW cho toàn object. Ví dụ cùng một record, actor có read_status nhưng không có read_raw_phone; action thứ hai phải bị từ chối hoặc chỉ hỗ trợ dạng masked qua endpoint riêng theo contract, không âm thầm cấp raw.

## 8. PDP/PEP, PIP và nơi thực hiện masking

- **PAP** quản trị policy, approval, version.
- **PDP** tính quyết định disclosure mode từ actor, purpose, nhãn và resource.
- **PIP** cung cấp thuộc tính xác thực: role, assignment, tenant, label, workflow, revocation version.
- **PEP** thực thi quyết định khi lấy dữ liệu, dựng DTO, truy vấn hoặc tải file.
- **Audit/reconciliation** chứng minh hiệu lực tại những đường đọc thực tế.

### 8.1. Masking ở đâu?

| Điểm | Ưu điểm | Giới hạn |
| --- | --- | --- |
| Database view / policy engine | Hạn chế dữ liệu ra khỏi DB cho một số role/query | SQL readers đặc quyền hoặc truy vấn khác có thể bypass |
| Backend application / service | Hiểu purpose, case, assignment, recipient; có thể trả DTO hẹp | Raw có thể đã tới process; cần kiểm soát logs và code paths |
| API gateway | Áp policy chung ở egress | Có thể thiếu ngữ cảnh field/row và body đã log trước đó |
| BI semantic layer | Dễ biểu đạt quyền theo dataset/role | Query trực tiếp/table khác có thể bypass |
| File export service | Tạo bản redacted/projection dành riêng | File đã phát là bản sao độc lập |
| Browser/frontend | Hỗ trợ UX hiển thị | **Không là ranh giới bảo mật** nếu browser nhận raw |

Một hệ thống phức tạp có thể phối hợp nhiều PEP; phải **bảo đảm mọi đường tới dữ liệu nhạy cảm đều chịu chính sách**, tránh giả định API chính là lối vào duy nhất.

### 8.2. Tránh PDP tự tin dữ liệu do client tự khai

Không chấp nhận một request tự gửi **role=admin, dataLabel=Public, canViewRaw=true, tenantId khác** rồi dùng trực tiếp làm căn cứ. Resolve role/relationship từ nguồn được tin cậy; nhãn từ catalog/owner và context từ server.

## 9. Dynamic masking trong database: Có ích nhưng có giới hạn

Một số hệ quản trị có tính năng **dynamic data masking** hiển thị dạng đã che đối với các principal không có quyền đặc biệt. Mức enforcement và các lối vượt phụ thuộc **sản phẩm, cấu hình và version**. Không mặc định tính năng DB này bảo vệ khỏi mọi actor truy vấn SQL.

### 9.1. Phân biệt output masking và data-at-rest protection

Một DB có thể lưu raw phone trong bảng nhưng trả “****4567” cho role nhất định. Quyền **SELECT trên bảng, views, bulk export, schema owner/admin, query predicate, backup và replication** có thể tạo đường khác thấy hoặc suy ra dữ liệu. **Dynamic data masking không tự mã hóa cột**.

### 9.2. Row filtering phải phối hợp

Nếu actor chỉ được xem đơn tenant A, một rule che phone trên mọi record **không ngăn actor nhìn thấy order IDs của tenant B**. Cần **row-level security hoặc predicate được kiểm tra ở service**, rồi mới apply field mode.

### 9.3. SQL minh họa tại truy vấn

~~~sql
-- Pseudo-SQL nhằm minh họa projection, không phải một cơ chế
-- bảo mật hoàn chỉnh. :trusted_tenant và :approved_mode do
-- server-side PDP xác định; không đọc trực tiếp từ client.

SELECT
    order_ref,
    status,
    CASE
        WHEN :approved_mode = 'RAW'
            THEN recipient_phone
        WHEN :approved_mode = 'LAST4'
            THEN CONCAT('**** ', RIGHT(recipient_phone, 4))
        ELSE NULL
    END AS recipient_contact_display
FROM orders
WHERE tenant_ref = :trusted_tenant
  AND order_ref = :authorized_order_ref;
~~~

Hạn chế của mẫu:

- DB engine **vẫn truy cập raw recipient_phone** khi đánh giá biểu thức.
- Hàm **RIGHT/CONCAT** không đồng nhất giữa mọi DB và không đủ xử lý mọi format.
- Không bảo vệ khỏi tài khoản có quyền query trực tiếp bảng nếu không có ranh giới DB/role.
- **:approved_mode** phải đến từ quyết định được xác thực cho actor, purpose và record.
- Quyền đọc raw và export có thể cần **endpoint, view hoặc principal khác**.
- Với field không cần, **không SELECT raw column** có thể tốt hơn che tại output.

### 9.4. Nếu dùng database masking built-in

Cần xác minh bằng tài liệu đúng version và test thực tế:

- role/principal nào nhìn thấy raw;
- quyền **UNMASK** hoặc tương đương được cấp ra sao;
- có hành vi bypass qua view, function, copy/export, owner/admin không;
- predicates, sort, aggregate, joins và errors lộ gì;
- snapshot, replicas, log và backup lưu dữ liệu nào;
- policy có hỗ trợ purpose/assignment hay chỉ role;
- người dùng DB/service account dùng chung ảnh hưởng tới role mapping thế nào.

**Không dựa vào một thuộc tính DDM duy nhất làm biện pháp chống đọc raw cho đối thủ có quyền truy vấn rộng.**

## 10. SQL view, row-level policy và data products

Một thiết kế có thể tạo **view chi tiết dành cho actor có quyền** và **view hạn chế** cho các nhóm nhu cầu khác nhau. Ví dụ report chỉ dùng:

~~~sql
-- Ví dụ minh họa: thao tác lọc tenant, quyền dataset
-- và ngưỡng bảo vệ nhóm nhỏ phải được enforce riêng.
SELECT
    region_code,
    COUNT(*) AS order_count
FROM approved_orders_for_reporting
GROUP BY region_code;
~~~

Thay vì cho Analytics query toàn OrderEntity rồi dùng masking cho address, **một data product chỉ chứa region và aggregate** giảm diện tích lộ raw.

### 10.1. View không thay policy nếu owner vẫn có SELECT bảng

Nếu tài khoản BI còn quyền SELECT bảng gốc, nó có thể bỏ qua view. Cần tách principal, revoke quyền trực tiếp và đánh giá các đường **notebook, ETL, warehouse, BI extract, scheduled export**.

### 10.2. Tránh query rewrite làm thay đổi nghĩa

Một biểu thức **NULL** khi bị che có thể bị consumer hiểu là **giá trị thật không có**, làm hỏng báo cáo và gây quyết định sai. Dùng contract mô tả trạng thái **REDACTED/UNAVAILABLE_BY_POLICY** khi cần, thay vì giả tạo một giá trị nghiệp vụ.

## 11. Spring Boot: Dùng DTO hẹp và policy decision

Một endpoint status không cần giải mã raw phone. Với endpoint hiển thị contact, service nên **authorize record trước**, sau đó chọn mode và chỉ xử lý raw trong boundary đã kiểm soát.

### 11.1. Pseudo Java domain model

~~~java
// Ví dụ cấu trúc; không phải ứng dụng compile độc lập.
public enum DisclosureMode {
    DENY, OMIT, FULL_MASK, LAST4, RELAY_REF, RAW
}

public record DisclosureDecision(
    DisclosureMode mode,
    String policyVersion,
    String reasonCode
) {}

public record ContactDisplay(
    String orderRef,
    String contactState,
    String contactDisplay,
    String contactRelayRef
) {}

public interface DisclosurePolicy {
    DisclosureDecision evaluate(
        AuthenticatedActor actor,
        OrderContext order,
        String purpose,
        String fieldPath);
}
~~~

**DisclosureDecision** phải thể hiện đúng một chế độ áp dụng ở một hành động/recipient cụ thể. Không dùng mode RAW từ request parameter mà không kiểm tra lại quyền.

### 11.2. Quy trình service

~~~java
// Giả mã Java: các repository/service minh họa.
public ContactDisplay getContactDisplay(
        AuthenticatedActor actor,
        String orderRef) {

    OrderContext order = orders.requireRowAuthorized(
        actor, orderRef, "read_order_contact");

    DisclosureDecision d = policy.evaluate(
        actor, order, "assigned_delivery", "delivery.recipientPhone");

    return switch (d.mode()) {
        case DENY -> throw new AccessDeniedException("Denied");
        case OMIT -> new ContactDisplay(
            order.ref(), "NOT_DISCLOSED", null, null);
        case FULL_MASK -> new ContactDisplay(
            order.ref(), "MASKED", "••••", null);
        case RELAY_REF -> new ContactDisplay(
            order.ref(), "RELAY", null,
            contactRelay.issueScopedReference(actor, order));
        case LAST4 -> {
            // Lấy/giải mã raw ở trusted boundary sau policy check.
            String normalized = contacts.readApprovedCanonicalPhone(order);
            yield new ContactDisplay(
                order.ref(), "MASKED",
                PhoneMasker.lastFour(normalized), null);
        }
        case RAW -> {
            String normalized = contacts.readApprovedCanonicalPhone(order);
            yield new ContactDisplay(
                order.ref(), "RAW", normalized, null);
        }
    };
}
~~~

Mẫu dùng các kiểu/hàm giả định, và chế độ **FULL_MASK** không cần đọc raw nếu chỉ cần biết trường tồn tại. Trong production cần phân biệt presence thật và giá trị bị hạn chế; nếu việc tiết lộ presence không được phép, **OMIT/DENY** mới là kết quả đúng.

### 11.3. Một hàm last-four minh họa có giới hạn

~~~java
public final class PhoneMasker {
    private PhoneMasker() {}

    public static String lastFour(String validatedCanonicalE164) {
        if (validatedCanonicalE164 == null ||
            !validatedCanonicalE164.matches("\\+[1-9][0-9]{5,14}")) {
            throw new IllegalArgumentException("Invalid canonical phone");
        }

        String digits = validatedCanonicalE164.substring(1);
        String last4 = digits.substring(digits.length() - 4);
        return "•••• " + last4;
    }
}
~~~

Ví dụ này **giả định input E.164 đã được validate đúng**, là logic minh họa hiển thị chứ không phải thư viện parsing số điện thoại đầy đủ. Với Unicode, email, tên, địa chỉ, thẻ và ID, không áp công thức substring chung. **LAST4 chỉ được dùng khi policy cho phép tiết lộ phần đuôi**; không coi kết quả là anonymized.

### 11.4. Không trả entity rồi để Jackson tự mask một phần

Một serializer có annotation che trường có thể hữu ích nhưng dễ sót đường **Map, record mới, nested object, logging before serialization, GraphQL, file exports**. Nên dùng **response DTO/output contract tường minh**, test tất cả endpoints và không để raw entity đi qua lớp không cần.

## 12. Dynamic masking ở API REST và JSON

Một endpoint có thể trả output trạng thái thay vì raw:

~~~json
{
  "orderRef": "ORDER-DEMO-031",
  "status": "IN_DELIVERY",
  "contact": {
    "visibility": "MASKED",
    "displayValue": "•••• 4567"
  }
}
~~~

Một recipient chỉ cần trạng thái có thể nhận:

~~~json
{
  "orderRef": "ORDER-DEMO-031",
  "status": "IN_DELIVERY"
}
~~~

Một recipient không có quyền với order **không nên nhận object masked** chỉ để biết rằng order có tồn tại. Policy có thể trả 403 hoặc 404 theo threat model và contract, tránh lộ định danh qua thông báo lỗi.

### 12.1. Contract phải chỉ rõ tình trạng

Tránh dùng một chuỗi “****” để mang nhiều nghĩa:

- field tồn tại nhưng bị che;
- field chưa có dữ liệu;
- field không còn được phép sử dụng;
- dữ liệu đang tranh chấp hoặc không được xác minh;
- request bị từ chối hoàn toàn.

Có thể dùng **visibility/status metadata** nhưng bản thân metadata cũng phải được đánh giá về khả năng tiết lộ. Với một số actor, tốt nhất không trả trường.

### 12.2. Không dùng masking làm cơ chế sửa lỗi chất lượng

Nếu số điện thoại sai, hiển thị “****1234” không làm dữ liệu chính xác hơn. Cần quy trình **rectification, invalidation hoặc restriction** để ngăn dùng giá trị sai như đúng. Masking chỉ giới hạn lượng thông tin người nhận thấy.

## 13. GraphQL, gRPC và nested field

**GraphQL** cho client chọn nested fields, aliases hoặc fragments; điều này có thể mở đường bypass nếu resolver chỉ che các field cấp cao. **gRPC/protobuf** có contract rõ nhưng cũng có nested messages và streaming.

### 13.1. Các điểm cần kiểm tra

- Mỗi field nhạy cảm có **policy theo actor/row/purpose** tại resolver hoặc service layer.
- Query alias không thay đổi permission của field gốc.
- Nested collections không làm lộ raw qua serializer riêng.
- Introspection/schema visibility không đồng nghĩa quyền đọc dữ liệu, nhưng có thể là metadata nhạy cảm trong một số hệ thống.
- Field bị che không được rò qua **error extensions, debug traces, exception messages**.
- Batching/DataLoader cache không chia sẻ kết quả raw qua actor/tenant.
- Có giới hạn query complexity, page size và bulk export phù hợp.
- WebSocket/subscriptions và gRPC streams phải reauthorize theo chiến lược đã duyệt.

### 13.2. Tránh khác biệt giữa GraphQL và REST

Nếu REST trả masked phone nhưng GraphQL resolver trả entity.phone nguyên bản, dynamic masking không có hiệu lực toàn hệ thống. Tốt nhất đưa **disclosure policy vào service boundary chung**, không chỉ vào controller của một giao thức.

## 14. Filter, sort, count và inference attacks

Một người chỉ thấy masked value vẫn có thể **suy ra raw value** nếu hệ thống cho phép query/filter theo raw field và trả khác nhau tùy điều kiện.

Ví dụ actor không có quyền xem ngày sinh, nhưng API cho lọc:

~~~text
GET /people?birthDate=YYYY-MM-DD
Response: count=1 hoặc 0
~~~

Nếu có thể thử nhiều lần, người đó có thể tìm ra thông tin bị che bằng các phản hồi count hoặc membership. Tương tự:

- sort theo raw salary làm lộ thứ tự thu nhập;
- filter theo exact phone xác nhận một số thuộc hồ sơ;
- search autocomplete hiển thị gợi ý từ raw email;
- pagination cursor/bucket biểu lộ dữ liệu nền;
- aggregate theo nhóm quá nhỏ tiết lộ record đơn lẻ;
- điều kiện lỗi khác nhau khi so khớp raw value.

### 14.1. Nguyên tắc kiểm soát

1. Authorization áp dụng cả **predicate/filter/sort/group**, không chỉ output columns.
2. Chỉ cho phép **field và operators** được duyệt trong query contract.
3. Với analyst không được xem raw, dùng **data products/aggregate an toàn** thay vì predicate trên raw.
4. Giới hạn query rate, kích thước nhóm, phép liên kết và truy vấn lặp theo threat model.
5. Đánh giá **differencing**: trừ hai kết quả tổng hợp có thể suy ra một cá nhân.
6. Không trả thông báo lỗi phản chiếu raw field được dùng để match.

### 14.2. Count có thể là dữ liệu nhạy cảm

Một số liệu tổng hợp không tự an toàn nếu nhóm nhỏ hoặc có thể kết hợp với thông tin công khai. Threshold, query budget hoặc các kỹ thuật bảo vệ thống kê có thể cần tùy use case; không có một ngưỡng chung bảo đảm anonymity cho mọi dataset.

## 15. Partial masking: Nguyên tắc thiết kế không rò rỉ ngoài ý định

Partial masking thường giữ một phần của giá trị để hỗ trợ xác minh, ví dụ 4 chữ số cuối. Những câu hỏi phải được giải quyết:

- Mục đích nào thật sự cần biết những ký tự còn lại?
- Có nguy cơ **trùng last4** làm xác minh nhầm người không?
- Với chuỗi rất ngắn, mask có vô tình trả toàn bộ giá trị?
- Độ dài, domain email, prefix mã vùng hoặc format có nhạy cảm không?
- Có thể dùng một **mã tham chiếu/relay** thay partial raw không?
- Có thể phối hợp các trường masked để tái nhận diện không?
- Người dùng có hiểu “đã che” khác “không có dữ liệu” không?
- Có cần bản đã che nhất quán giữa các lần xem hay không?

### 15.1. Tránh lộ độ dài

Nếu một tên được biến thành **A*** và một tên khác thành **A**********, người quan sát có thể suy ra độ dài và chữ cái đầu. Với dữ liệu nhạy cảm, **constant placeholder** hoặc OMIT có thể thích hợp hơn giữ hình dạng nguyên bản.

### 15.2. Unicode và grapheme clusters

Dùng substring theo byte/code unit có thể cắt sai dấu tiếng Việt, emoji hoặc ký tự ghép. Nếu policy thực sự cho phép hiển thị một phần tên/email Unicode, dùng bộ xử lý Unicode/grapheme phù hợp và test normalization. Không dùng phép cắt ASCII cho mọi loại text.

### 15.3. Masking theo mẫu cố định có thể tạo sai nghĩa

Che “0” thành “****” trong một field trạng thái số, hoặc đưa “unknown” vào record chưa có dữ liệu, có thể khiến nghiệp vụ suy ra thông tin sai. Output nên có **type và semantics riêng**, không sử dụng literal mask làm dữ liệu nguồn.

## 16. Dynamic masking và application-level encryption

Nếu dữ liệu được **mã hóa tại ứng dụng**, nơi masking có thể phải giải mã để tạo partial value. Thiết kế phải quyết định có cần giải mã hay không.

~~~mermaid
flowchart TD
    A[(Ciphertext + envelope)] --> B[Policy: row, field, actor, purpose]
    B --> C{Disclosure mode}
    C -->|DENY| D[Không truy vấn/không decrypt]
    C -->|OMIT or STATUS| E[Projection từ metadata được duyệt]
    C -->|RELAY| F[Scoped contact capability]
    C -->|MASKED LAST4| G[Authorized decrypt trong trusted service]
    C -->|RAW| G
    G --> H[AEAD tag + AAD verification]
    H --> I[Server-side render theo mode]
    I --> J[Response DTO allowlist]
    E --> J
    F --> J
~~~

### 16.1. Không cấp KMS Decrypt chỉ để status

Notification hoặc Analytics có thể dùng trạng thái đã được producer tạo trong boundary đáng tin, không cần key giải mã phone. Nếu một service phải unwrap DEK để hiển thị “contact exists”, có thể kiến trúc chưa tách đủ giữa **trạng thái nghiệp vụ và raw value**.

### 16.2. Decrypt permission không đồng nghĩa RAW disclosure

Một workload có thể được phép giải mã tạm để tạo masked output, nhưng **người dùng cuối không được phép nhận raw**. Kiểm soát tại service egress và logging rất quan trọng; quyền KMS của workload không thay authorization người nhận.

### 16.3. Không làm hỏng AEAD bằng việc chỉnh ciphertext

Dynamic masking áp trên **plaintext trong boundary đáng tin hoặc dữ liệu dẫn xuất**. Không cắt vài byte của ciphertext AES-GCM để “che nửa số” rồi mong decrypt được. Khi tạo bản mới, dùng thuật toán và lifecycle khóa phù hợp.

## 17. Caching: Nguy cơ trả raw response cho người có quyền thấp

Một lỗi nguy hiểm là cache **theo URL/recordRef** nhưng không theo **actor, tenant, purpose, disclosure mode và policy version**:

~~~text
T1: Reviewer có quyền RAW gọi /orders/31/contact
T2: CDN/application cache giữ response raw theo key /orders/31/contact
T3: Support không có quyền RAW gọi cùng URL
T4: Cache trả nguyên raw response, bỏ qua dynamic masking
~~~

### 17.1. Cách thiết kế

- Ưu tiên **không cache shared** các response nhạy cảm; thiết lập cache-control phù hợp.
- Nếu cache, phải phân biệt **actor/tenant/purpose/field policy/authorization version** và cân nhắc vô hiệu hóa khi role/assignment thay đổi.
- Không dựa vào **Vary** chung chung mà bỏ qua session hoặc quyền hiện hành.
- Invalidate cached ALLOW và masked/raw projections khi revoke, đổi label, đổi purpose hoặc case state.
- Kiểm tra **reverse proxy, API gateway, CDN, GraphQL DataLoader, Redis và browser storage**.
- Tránh lưu raw DTO trong cache rộng rồi chỉ mask khi render ở một endpoint khác.
- Nếu cache nội bộ raw là thật sự cần, bảo vệ như dữ liệu raw, quyền và TTL riêng.

### 17.2. Cache mode không thay được authorization

Một kết quả masked dành cho user A chưa chắc được phép phục vụ user B, vì **B có thể không có quyền biết record tồn tại**. Vì vậy cache masking không chỉ phân tầng **RAW/MASKED** mà còn phải xét **row-level access**.

## 18. Phân quyền thay đổi trong phiên: Dynamic masking và access revoke

Một worker có thể được phân công case khi request bắt đầu, nhưng bị thu hồi trước khi file xuất hoặc stream kết thúc.

### 18.1. Những thời điểm cần kiểm tra lại

- Khi API bắt đầu xử lý và trước khi đọc field nhạy cảm.
- Khi gọi KMS/decrypt nếu field được mã hóa.
- Trước khi serialize/send response chứa raw.
- Khi job export lấy dữ liệu hoặc phát file.
- Khi WebSocket/subscription gửi event mới.
- Khi người dùng dùng cursor tải trang kế tiếp.
- Khi signed URL được phát hoặc dùng.
- Khi một role/group/assignment thay đổi trong hệ thống.

### 18.2. Stale JWT và policy cache

Một JWT có claim role cũ vẫn có chữ ký hợp lệ. PEP phải dùng **quyền hiệu lực** hoặc một cơ chế version/introspection/revocation được thiết kế cho mức rủi ro. Không tự cho phép RAW vì token chưa hết hạn nếu assignment đã mất.

### 18.3. Không thể thu hồi byte đã gửi

Nếu một stream đã truyền một phần raw data trước khi revoke, việc đóng kết nối chỉ ngăn phần còn lại. Không tuyên bố dữ liệu đã gửi được xóa. Giảm nguy cơ bằng **streaming theo chunk được phép, reauthorization, scope hẹp và không stream raw không cần thiết**.

## 19. Event, queue, webhook và CDC

Producer thường phát event cho nhiều consumer. Nếu event chứa raw contact cho mọi bên, việc mỗi consumer áp dynamic masking sau khi nhận không đủ để bảo đảm minimization: raw đã đi qua broker, retry, dead-letter queue và logs.

### 19.1. Projection trước khi phát

~~~text
Order Service
  -> OrderStatusChanged:
       orderRef, status
     (Notification)

  -> ShipmentAssigned:
       shipmentRef, deliveryRegion, contactRelayRef
     (Assigned Shipping)

  -> RegionalOrderCount:
       regionCode, totalOrders
     (Analytics)

  -> IncidentEvidenceReference:
       caseRef, evidenceRef, classification
     (Authorized Security)
~~~

Không tự sao chép **CustomerEntity** sang mọi topic rồi mặc định event consumer sẽ che đúng. Dynamic masking tại **consumer** có thể là lớp bổ sung, nhưng **producer-side minimization** giảm số bản raw ngay từ đầu.

### 19.2. CDC là đường riêng

Change data capture có thể phát **giá trị nguồn trước/sau** theo cấu hình. Nếu bảng chứa raw hoặc field mã hóa, downstream cần hợp đồng dữ liệu, quyền broker và kiểm soát schema; **masking của API không tự áp lên CDC**.

### 19.3. Retry, DLQ và replay

Một event từng hợp lệ có thể được replay sau khi actor/purpose hết hiệu lực. Consumer không nên lấy decision cũ làm quyền dùng raw vô hạn; cần kiểm tra ngữ cảnh hiệu lực tại thời điểm xử lý. TTL và retention của DLQ vẫn là bản sao cần quản trị.

## 20. Export, spreadsheet, báo cáo và file

Một màn hình support trả masked phone nhưng nút **Export CSV** lại chứa phone raw là một thất bại phổ biến.

| Bề mặt | Điều phải kiểm tra |
| --- | --- |
| CSV/TSV | Cột và từng cell chỉ ở mức được phép; formula injection và encoding phải xử lý riêng |
| XLSX | Sheet ẩn, công thức, comments, pivot cache, metadata, embedded objects |
| PDF | Text layer, annotations, form fields, file nhúng, metadata và chữ bị che |
| HTML print | DOM/print styles không mang giá trị raw bị ẩn bằng CSS |
| Screenshots | Raw giá trị có thể được chụp trước masking |
| Signed URL | Người nhận có quyền tải file ở thời điểm sử dụng không? |
| Email attachment | Tài liệu đã gửi là bản sao độc lập |
| BI report | Export underlying data khác view hiển thị |
| Dashboard download | Dataset và filter có bypass masking không? |

### 20.1. Server tạo artifact theo recipient

Không xuất full dataset rồi mask ở Excel hoặc trong browser. Export service cần **xác minh actor, purpose, row/field/action=export và policy version**, sau đó tạo một **artifact thực sự không chứa field vượt scope**. Kiểm tra binary/metadata sau khi tạo.

### 20.2. Download sau khi quyền thay đổi

Nếu file READY được tạo khi actor có quyền nhưng assignment đã hết trước khi tải, download endpoint cần reauthorize theo policy. File có thể vẫn được giữ cho retention riêng nhưng **người nhận không còn quyền tải**.

### 20.3. Redaction thực với PDF/ảnh

Một vùng mờ/đen trên viewer không đủ nếu ảnh nguồn, OCR text, text layer hoặc metadata vẫn có thể được tải. Nếu mục tiêu là phát một bản tài liệu đã loại dữ liệu, phải **thực thi redaction trước phân phối và kiểm chứng bằng công cụ/xem xét phù hợp**, không chỉ thêm overlay.

## 21. Free text, OCR, tài liệu và ảnh: Không thể chỉ dựa field name

Một field deliveryNote có thể chứa:

- số điện thoại phụ;
- bệnh trạng hoặc thông tin an toàn;
- tên người khác;
- địa chỉ chi tiết;
- thông tin thẻ hoặc mã truy cập bị nhập sai chỗ.

Một PDF có thể có **hình ảnh chứa chữ, lớp OCR, chữ ký, QR và EXIF**, còn video/audio có thể có lời nói hoặc mặt người.

### 21.1. Dynamic masking có cấu trúc và phi cấu trúc khác nhau

- **Structured field:** policy biết fieldPath/category, có thể OMIT/MASK/RAW.
- **Free text:** phải hiểu hoặc review những đoạn có nội dung nhạy cảm; regex/NER có thể sai.
- **Document/image:** cần redaction/derivative asset thực cho file phát hành; dynamic overlay chỉ giúp viewer trong boundary phù hợp.
- **OCR output:** có thể là bản sao plaintext độc lập; phải gắn nhãn và quyền như nguồn dẫn xuất.
- **AI summary:** một tóm tắt có thể vô tình tiết lộ lại thông tin bị che.

### 21.2. Scanner không phải sự thật tuyệt đối

Regex, OCR và NER có **false positives và false negatives**, đặc biệt với tiếng Việt, tên riêng, viết tắt, chữ viết tay và dữ liệu trong ảnh. Không tự gắn Public chỉ vì scanner không nhận diện PII. Với loại tài liệu có tác động cao, **review có thẩm quyền** và kiểm thử trên dữ liệu giả/được phép có thể cần thiết.

### 21.3. Tránh để đoạn đã che phá nghĩa vụ an toàn

Nếu một ghi chú có thông tin thiết yếu cho ứng cứu hoặc giao hàng an toàn, cần policy **phân biệt ai thực sự cần gì**. Có thể cung cấp **cờ hướng dẫn an toàn đã duyệt**, không phải gửi toàn bộ free text đến mọi actor hoặc xóa tất cả mà không có đường xử lý thay thế.

## 22. AI, RAG, prompt và analytics

Nếu một ứng dụng dùng LLM để tóm tắt hồ sơ, dynamic masking phải áp ở **điểm xây dựng context/prompt và kết quả phát ra**, không chỉ ở UI hiển thị câu trả lời.

~~~mermaid
flowchart LR
    A[Data inventory + classification] --> B[Retrieval theo tenant/row/purpose]
    B --> C[Policy field projection/redaction]
    C --> D[Prompt/context tối thiểu]
    D --> E[Model/provider được duyệt]
    E --> F[Output review + policy]
    F --> G[Recipient-allowed answer]
    D --> H[Provider logging/retention review]
~~~

### 22.1. Prompt không thay authorization

Không chỉ viết trong prompt “đừng tiết lộ số điện thoại” rồi gửi toàn bộ raw profile đến model/provider. Nếu consumer không được phép xử lý raw field, phải **loại hoặc giảm dữ liệu trước khi gửi**. Kết quả model có thể nhớ/nhắc lại một chi tiết trong context, nên output filtering cũng cần review và test nhưng không thay input minimization.

### 22.2. Embedding và vector store

Embedding, document chunks, search indexes và reranking payloads có thể chứa hoặc suy ra dữ liệu cá nhân. Nếu nguồn bị che trên UI nhưng vector index vẫn có raw text, một query RAG khác có thể lấy lại. Cần **lineage, data retention, access scope và xóa bản dẫn xuất**.

### 22.3. Provider là recipient

Đánh giá provider, mục đích, onward sharing, logs và retention. Không suy rằng “masked” đồng nghĩa dữ liệu đã vô danh hoặc được phép truyền sang mọi bên.

## 23. Log, trace, metrics và error response

Dynamic masking thất bại nếu logger ghi raw value ở bất cứ điểm nào trên đường xử lý.

### 23.1. Các đường rò thường gặp

- HTTP gateway ghi request/response body.
- Exception handler gọi toString của entity có raw phone.
- APM ghi header Authorization, SQL params hoặc span attributes.
- Metrics dùng email, order note hoặc ID nhạy cảm làm nhãn.
- Error JSON phản chiếu input bị từ chối.
- Debugging middleware lưu bản response trước khi mapper apply mask.
- Audit nội bộ ghi cả giá trị trước/sau để “tiện đối soát”.
- Query logs lưu predicate trên field bị che.
- Helpdesk ticket đính kèm ảnh chụp màn hình raw.

### 23.2. Audit tối thiểu

~~~json
{
  "eventType": "field.disclosure.decided",
  "actorRef": "USER-DEMO-021",
  "resourceRef": "ORDER-DEMO-031",
  "fieldRef": "recipientPhone",
  "purposeRef": "support_case",
  "disclosureMode": "MASK_LAST4",
  "policyVersion": "masking-v4",
  "outcome": "ALLOWED_MASKED"
}
~~~

Không đưa raw value hoặc giá trị bị cắt nửa vào log để chứng minh đã che; audit vẫn có thể liên kết cá nhân qua refs, cần quyền và retention riêng.

### 23.3. Log masking không giống policy tại API

Một logging library có thể redact secrets trong log nhưng **API response vẫn raw**. Ngược lại API response đã masked nhưng SQL query log chứa raw params. Hai lớp phải được kiểm tra độc lập.

## 24. Label conflict và dữ liệu chưa phân loại

Một trường có thể có nhiều nhãn **category, sensitivity, purpose, retention, recipient**; không nên gộp mọi chiều thành một mức “cao nhất”. Khi scanner và owner bất đồng:

- giữ **provenance/version** của từng đề xuất nhãn;
- xác định conflict thật hay metadata nhiều chiều hợp lệ;
- tạm dùng policy bảo vệ phù hợp rủi ro khi chưa review;
- không mặc định Public hoặc RAW;
- review với owner/thẩm quyền và cập nhật catalog;
- invalidation các cached disclosure decisions;
- test event/API/export sử dụng nhãn phiên bản mới.

### 24.1. Classification cao không tự là full mask mọi nơi

Một chứng từ Restricted có thể cần được xem raw bởi reviewer đang xử lý case có thẩm quyền. Cơ chế phải **đúng actor và task**, không ngăn mọi chức năng hợp lệ chỉ vì nhãn cao. Các quyền ngoại lệ phải có **scope, mục đích, thời gian và audit**.

### 24.2. Ngược lại, nhãn Public không tự cho phép mọi truy cập

Nếu dataset có quan hệ tenant/record hạn chế, việc một field có nhãn Public không làm lộ sự tồn tại của record cho mọi người. **Row/purpose/relationship authorization** vẫn được áp.

## 25. Retention, accuracy và xóa dữ liệu sau khi che

Dynamic masking thay biểu diễn khi đọc, nhưng **raw source và bản sao đã có vẫn chịu retention/xóa riêng**.

Ví dụ:

- Contact của chuyến đã giao không còn cần cho nghiệp vụ thường ngày: quyền raw bị revoke và cache được xử lý theo lifecycle.
- Chứng từ cần giữ vì exception đã duyệt: có thể giữ raw trong vault với quyền hẹp; support chỉ thấy metadata/trạng thái.
- Dữ liệu contact bị gắn nhầm người: cần **rectify/unlink/restrict**, không chỉ che dấu một phần.
- Event và file cũ đã phát: phải đối soát recipient, không giả định che ở API nguồn sửa được bản copy cũ.
- Backup bất biến chứa raw: phải quản trị backup, restore reconciliation và giới hạn sử dụng.

### 25.1. Data quality không phải phần thưởng của masking

Một trường bị sai nhưng che ở UI vẫn có thể được dùng trong **decision, notification, delivery hoặc analytics**. Khi phát hiện sai lệch, áp workflow chất lượng dữ liệu và ngăn sử dụng không đúng; không dùng masking để che giấu lỗi.

### 25.2. Masked output không gia hạn retention

Không tự giữ các masked snapshots vô thời hạn vì chúng “không còn raw”. Metadata còn liên kết người, file xuất và analytics artifacts vẫn là bản sao cần purpose, quyền, retention và kế hoạch xóa.

### 25.3. Restore có thể hồi sinh chính sách cũ

Sau restore backup, hệ thống cần đối soát **label, policy version, grant/revocation, retention/deletion state và cached projections** trước khi mở API. Không để bản policy cũ trong snapshot vô tình trả RAW cho actor đã mất quyền.

## 26. Policy-as-code: Quyết định disclosure theo ngữ cảnh

Pseudo YAML dưới đây **không phải cấu hình chạy trực tiếp** của một policy engine. Nó mô tả những quyết định cần được hiện thực bởi PDP/PEP, API, database và export.

~~~yaml
policy_id: dynamic_masking_data_protection
version: 4
taxonomy_ref: company-classification-v2

defaults:
  unknown_actor_or_tenant: deny
  unverified_record_access: deny
  missing_label: review_or_restrict
  missing_purpose: deny_raw
  unknown_field: omit
  unapproved_recipient: deny
  unreviewed_secondary_use: deny
  raw_personal_value_in_operational_log: forbidden

rules:
  - id: support_order_contact
    resource_type: order
    field: recipientPhone
    require:
      - authenticated_active_actor
      - same_tenant
      - assigned_support_case
      - purpose_support_case
    disclose: MASK_LAST4
    prohibit:
      - raw_export
      - onward_share_without_review

  - id: active_delivery_contact
    resource_type: shipment
    field: recipientPhone
    require:
      - same_tenant
      - active_shipment_assignment
      - approved_delivery_purpose
      - current_grant_version
    disclose: CONTACT_RELAY
    raw_exception:
      require:
        - specific_task_needs_raw
        - authorized_raw_action
        - time_bounded_scope
      disclose: RAW

  - id: analytics_address
    field: deliveryAddress
    require:
      - approved_reporting_dataset
      - purpose_operations_analytics
    disclose: REGION_AGGREGATE
    prohibit:
      - raw_address
      - record_level_export

  - id: notification_status
    recipient: notification_service
    allowed_fields: [orderRef, status, notificationRef]
    forbidden_fields:
      - recipientPhone
      - deliveryAddress
      - identityDocument

enforcement:
  row_authorization_before_field_decision: true
  server_side_projection_before_egress: true
  client_supplied_disclosure_mode: ignored
  recheck_on_revoke_or_label_change: true
  output_schema_allowlist: true
  deny_raw_in_shared_cache: true
  verify_export_and_download_separately: true
  audit_metadata_only: true
~~~

### 26.1. Không tự động suy mức RAW từ clearance

Policy phải xét **need-to-know và purpose**, không chỉ mức clearance. Một actor có quyền xử lý Confidential không mặc nhiên được xem mọi field Confidential ở mọi record.

### 26.2. Quy tắc thiếu ngữ cảnh

Nếu thiếu assignment, purpose, label hoặc state, hệ thống nên **không phát raw theo mặc định**; với nhiệm vụ thiết yếu có thể áp cơ chế emergency đã phê duyệt và kiểm toán. Không tự mở dữ liệu vì PDP lỗi hoặc cache hết hạn.

## 27. Giả mã engine quyết định masking

~~~text
function buildResponse(actorToken, resourceRef, purpose, channel):
    actor = authenticateTrustedActor(actorToken)
    resource = resolveTrustedResource(resourceRef)

    if not authorizeRowAndAction(actor, resource, channel):
        return DENY_WITHOUT_DISCLOSING_RECORD_EXISTENCE

    labels = loadApprovedLabels(resource)
    policy = resolveCurrentMaskingPolicy(
        actor, resource, labels, purpose, channel
    )

    if labels missing or policy cannot be trusted:
        return RESTRICT_OR_REVIEW

    allowedFields = policy.outputFieldAllowlist
    response = new MinimalResponse()

    for field in allowedFields:
        mode = policy.disclosureMode(actor, resource, field)
        if mode == DENY:
            return DENY
        if mode == OMIT:
            continue
        if mode == STATUS_ONLY:
            response[field] = approvedDerivedStatus(resource, field)
            continue
        if mode == AGGREGATE:
            return buildApprovedAggregateDataset(...)
        if mode == RELAY_REF:
            response[field] = issueScopedRelay(actor, resource)
            continue
        if mode == FULL_MASK:
            response[field] = approvedConstantPlaceholder(field)
            continue

        # LAST4 hoặc RAW cần xem giá trị trong trusted compute.
        raw = fetchOrDecryptAuthorizedField(resource, field)
        if mode == LAST4:
            response[field] = safeMaskFromValidatedCanonical(raw)
        if mode == RAW:
            requireSeparateRawAccess(actor, resource, field, purpose)
            response[field] = raw

    auditDecisionMetadataOnly(actor, resource, policy.version)
    return serializeWithoutUnknownFields(response)

# Kiểm soát cụ thể cho errors, logs, stream, cache,
# pagination, export và recipient phải được áp riêng.
~~~

### 27.1. Engine không được chỉ kiểm tra ở cuối

Nếu fetchOrDecryptAuthorizedField được gọi **trước khi biết mode**, service có thể đọc và lưu raw vào logs/cache không cần. Tách **status/reference/aggregate** khỏi raw path, dùng projection càng sớm càng tốt.

### 27.2. Fail-safe cần vận hành

Khi PIP hoặc label registry không sẵn sàng, hành động raw có thể bị chặn và case được chuyển review. Tuy nhiên, phải có xử lý khả dụng cho nhiệm vụ chính đáng theo chính sách: trạng thái tối thiểu, retry, escalation hoặc đường khẩn cấp có kiểm soát. Không biến lỗi policy thành quyền RAW toàn cục.

## 28. Kiểm thử end-to-end

| Tình huống | Kết quả kỳ vọng |
| --- | --- |
| Support được giao case xem đơn | Mask theo field rule, không raw |
| Support không được giao case | Deny trước khi trả object masked |
| User tenant A yêu cầu record B | Deny, không lộ presence |
| Courier có active assignment | Chỉ contact relay/field đã duyệt |
| Courier sau khi giao xong | Không còn raw contact theo nhiệm vụ cũ |
| Role mới không có policy | Không mặc định RAW |
| Field chưa có nhãn | Restrict/review thay vì Public |
| Nhãn tăng mức giữa phiên | Cache invalidation/re-evaluate |
| Request gửi displayMode=RAW | Server không tin mode từ client |
| API status | Không decrypt phone nếu không cần |
| DTO mới thêm trường nhạy cảm | Field không tự xuất hiện ngoài allowlist |
| GraphQL alias/nested field | Không bypass masking/row policy |
| DataLoader cache giữa hai actors | Không trả raw/masked object của actor khác |
| Query filter raw phone | Không xác nhận giá trị ngoài quyền |
| Sort theo salary bị che | Không lộ thứ tự raw ngoài policy |
| Aggregate trên nhóm nhỏ | Không cho suy một record nếu quy trình yêu cầu bảo vệ |
| API search/autocomplete | Không lộ raw contact qua gợi ý |
| Error handler exception | Không echo field hoặc raw request |
| Audit/APM/log | Không có raw secrets/PII |
| Proxy/CDN cache | Không trả raw cho actor có quyền thấp |
| Export CSV/XLSX | Chỉ columns/cells được duyệt; không sheet ẩn raw |
| PDF viewer overlay | Download bản đã redact thực |
| OCR text/index | Không truy xuất raw qua đường phụ |
| Event producer/CDC | Không phát raw field ngoài contract |
| Consumer DLQ/replay | Không mở rộng quyền dữ liệu |
| WebSocket/subscription | Reauthorization theo chính sách khi đổi grant |
| Job queued trước revoke | Không tạo/phát raw export sau revoke |
| JWT role claim stale | Không dùng claim stale để cấp raw |
| KMS decrypt | Chỉ sau policy; không phát plaintext ngoài mode |
| Mobile/offline | Bản đã tải có giới hạn và lifecycle phù hợp |
| Backup restore | Chính sách mới không bị ghi đè bằng grant cũ |
| Staging/CI | Chỉ synthetic fixtures hoặc ngoại lệ có duyệt |
| Accessibility | Người dùng hiểu field bị ẩn khác missing |
| Masking Unicode/chuỗi ngắn | Không vô tình lộ toàn bộ hoặc cắt sai |
| Đổi thông tin sai | Không che lỗi dữ liệu thay quy trình correction |

### 28.1. Given–When–Then

~~~text
Given:
  - một nhân viên Support có role phù hợp nhưng không được giao case
  - case tồn tại ở tenant khác
When:
  - nhân viên gọi API xem số liên hệ
Then:
  - PEP từ chối record access
  - API không trả phone masked hay metadata tiết lộ hồ sơ
  - audit chỉ ghi mã tham chiếu an toàn và reason code

Given:
  - Support được giao case
  - mode chỉ cho LAST4
When:
  - Support gọi REST, GraphQL hoặc export của case
Then:
  - raw contact không xuất hiện ở network response hoặc file
  - không có raw contact trong log/cache/trace
  - GraphQL alias và nested field không bypass policy

Given:
  - một nhân viên Courier đang được giao chuyến
  - assignment kết thúc và quyền bị revoke
When:
  - Courier gọi lại endpoint bằng token cũ hoặc cursor cũ
Then:
  - server đánh giá quyền hiện hành
  - không tiếp tục cấp raw/relay ngoài workflow
  - cache và stream được xử lý theo thời điểm hiệu lực đã duyệt

Given:
  - PDF có vùng chữ được che bằng overlay
When:
  - file được tải và kiểm tra text layer/metadata
Then:
  - bản phát hành không chứa nội dung cần redact
  - nếu không chứng minh được, không coi là redacted hoàn tất
~~~

### 28.2. Negative tests quan trọng hơn screenshot UI

Một screenshot trông như đã che chỉ xác nhận một phần giao diện. Test phải kiểm tra **raw response bytes, serialized DTO, database query permissions, error payload, event, export artifacts, cache và provider input** bằng fixtures giả. Với PDF/ảnh, dùng kiểm tra nội dung thực và các lớp ẩn.

## 29. Hiệu năng, vận hành và consistency

Dynamic masking có thể tăng chi phí PDP, fetch field, decrypt, projection và policy cache. Tối ưu phải giữ ranh giới quyền.

### 29.1. Cách giảm chi phí có kiểm soát

- **Projection sớm:** endpoint status không load raw phone.
- **Batch policy evaluation:** đánh giá nhiều field/record theo cùng actor/purpose có version.
- **Policy cache có ngữ cảnh:** key theo tenant/actor/role/purpose/resource/decision version nếu phù hợp; invalidate khi quyền đổi.
- **Precomputed derived status:** dùng cờ đã xác minh nếu chính sách cho phép, không decrypt raw cho mỗi lượt hiển thị.
- **Data products hẹp:** analytics chỉ query tổng hợp thay vì quét từng raw record.
- **KMS chỉ ở đường cần decrypt:** tránh gọi KMS cho OMIT/STATUS.
- **Rate limiting và query budgets:** giảm nguy cơ inference và tải bất thường.
- **SLA rõ cho revoke:** đo thời gian stale ALLOW/RAW ở các PEP khác nhau.

### 29.2. Trade-off của cache

Cache quyết định masking có thể tăng hiệu năng nhưng phải tính **độ mới** và thay đổi assignment/label. Với field rủi ro cao, kiểm tra lại ở runtime có thể phù hợp hơn cache dài. Không hardcode một thời gian cache là an toàn cho mọi loại dữ liệu.

### 29.3. Progressive delivery của policy

Khi thay policy:

1. Ghi version, owner, căn cứ và scope.
2. Kiểm thử ma trận vai trò/record/field.
3. Chạy shadow decision hoặc canary với dữ liệu giả/được phép nếu phù hợp.
4. Theo dõi số RAW decisions, denies, mask misses và raw leakage.
5. Invalidates cache/consumer state và test export/job.
6. Có rollback policy an toàn nhưng không tự phục hồi quyền RAW rộng hơn khi quay phiên bản.

## 30. Monitoring và bằng chứng masking có hiệu lực

| Metric | Câu hỏi | Giới hạn |
| --- | --- | --- |
| Raw disclosure decisions theo purpose | Có quá nhiều lần phát RAW không? | Có thể hợp lệ trong workflow hẹp |
| Field mode distribution | Tỷ lệ OMIT/MASK/RELAY/RAW thay đổi ra sao? | Không đếm số mask như chất lượng duy nhất |
| Unknown/missing label decisions | Có data gap hoặc policy drift? | Scanner có thể sai |
| Cross-tenant/row denial attempts | Có request sai scope? | Không suy ngay ác ý |
| Masking bypass findings | Có endpoint/SQL/file bypass? | Cần test từng đường |
| Export artifacts with raw values | Có tạo bản sao vượt quyền? | Quét bằng dữ liệu giả/được phép |
| Raw values in logs/APM | Có leakage trước masking? | Scanner có false negatives |
| Cached stale RAW after revoke | Permission cache có vấn đề? | Theo target/version |
| Query inference controls triggered | Predicate/rate/group có nguy cơ? | Phải tránh false positives gây hỏng nhiệm vụ |
| Policy evaluation latency | Chi phí PDP có chấp nhận được? | Không tắt checks để tối ưu mù |
| Masked response verification coverage | Có test API, BI, event, files? | Coverage không chứng minh không có lỗ hổng |
| OCR/redaction failure rate | File phát hành có raw layers? | Có thể cần review thủ công |
| Downstream recipient confirmations | Bên nhận đã xử lý đúng scope? | ACK khác VERIFIED |
| Restore masking state drift | Backup có hồi sinh policy/grant cũ? | Cần diễn tập phục hồi |

### 30.1. Không tạo dữ liệu nhạy cảm mới để đo masking

Một metric kiểm tra LAST4 không cần gửi 4 chữ số cuối vào labels. Có thể dùng **policyRef, mode, resultCode, source version, target PEP**, với quyền và retention phù hợp. Tránh log raw customer data để chứng minh hệ thống đã bảo vệ nó.

## 31. Tình huống xuyên suốt: Nền tảng đơn hàng và đối tác giao nhận

Một ứng dụng có các bảng và tài sản:

~~~text
orders(
  order_ref, tenant_ref, customer_ref, status,
  recipient_phone, delivery_address, delivery_note,
  amount, updated_at, version
)

assignments(
  shipment_ref, courier_ref, tenant_ref,
  state, valid_until, version
)

documents(
  document_ref, order_ref, object_ref,
  ocr_text_ref, classification, version
)
~~~

Các luồng hiện tại:

1. Support dùng portal xem trạng thái, cần xác minh đúng đơn.
2. Courier được giao cần đến đúng điểm giao, đôi khi cần liên hệ.
3. Analytics chỉ cần thống kê số chuyến theo vùng.
4. Notification gửi trạng thái và receiptRef.
5. Security reviewer có thể cần bằng chứng theo case được giao.
6. Export job tạo CSV dùng cùng OrderEntity cho mọi role.
7. GraphQL resolver trả nested customer object.
8. Log APM ghi raw response khi lỗi.
9. PDF chứng từ được che bằng lớp CSS trong viewer, nhưng URL raw file vẫn tải được.
10. Một event OrderUpdated gửi toàn order object sang broker.
11. Cache theo orderRef không phân biệt actor.
12. Một shipper đã kết thúc chuyến vẫn giữ token cũ.
13. Một số file cũ đã được tải và backup chứa snapshot trước khi policy đổi.
14. Staging copy dữ liệu production để demo màn hình.

### 31.1. Data classification và minimization

| Dữ liệu | Tác vụ cần | Mode ưu tiên | Khi nào cần RAW? |
| --- | --- | --- | --- |
| orderRef/status | Hầu hết workflow theo quyền record | DTO status | Không liên quan |
| recipientPhone | Support xác minh đơn | LAST4 nếu được duyệt hoặc CONTACT_STATUS | Chỉ nhiệm vụ cụ thể |
| recipientPhone | Courier liên lạc | RELAY_REF | Khi relay không đủ và có quyền riêng |
| deliveryAddress | Courier đang giao | Độ chi tiết đủ để giao | Khi địa chỉ cần thiết |
| deliveryAddress | Analytics | REGION_AGGREGATE | Thông thường không |
| deliveryNote | Giao nhận có điều kiện | OMIT hoặc bản trích có review | Chỉ khi nhiệm vụ yêu cầu |
| document/PDF | Reviewer được phân công | Redacted viewer/metadata | Raw theo quyền case hẹp |
| OCR text | Tìm kiếm chứng từ có quyền | Index/preview được kiểm soát | Chỉ khi cần và có thẩm quyền |
| payment data | Status notification | OMIT | Không |
| support audit logs | Điều tra truy cập | Metadata về quyết định | Raw log không là mặc định |

### 31.2. Mẫu kết quả cho Support

~~~json
{
  "orderRef": "ORDER-DEMO-031",
  "status": "IN_DELIVERY",
  "recipientContact": {
    "visibility": "MASKED",
    "displayValue": "•••• 4567"
  },
  "deliveryRegion": "REGION-DEMO"
}
~~~

### 31.3. Mẫu kết quả cho Notification

~~~json
{
  "eventType": "OrderStatusChanged",
  "orderRef": "ORDER-DEMO-031",
  "status": "IN_DELIVERY",
  "notificationRef": "NOTIFY-DEMO-012"
}
~~~

### 31.4. Mẫu kết quả cho Courier đang hoạt động

~~~json
{
  "shipmentRef": "SHIP-DEMO-022",
  "status": "IN_PROGRESS",
  "dropoffReference": "DROP-DEMO-014",
  "contactRelayRef": "RELAY-DEMO-028"
}
~~~

Mẫu trên giả định contact relay có quyền và hiệu lực thời gian phù hợp. Nếu thật sự cần raw địa chỉ để giao nhận, API riêng phải áp **same tenant + active assignment + purpose + field authorization**, không dùng masked customer profile chung.

### 31.5. Kiến trúc cải tiến

~~~mermaid
flowchart TD
    A[Actor request/API/GraphQL/export] --> B[Authenticate + tenant]
    B --> C[PDP: row + actor + purpose + classification]
    C --> D{Authorized record?}
    D -->|No| E[DENY + metadata audit]
    D -->|Yes| F{Field disclosure mode}
    F -->|Status/OMIT| G[Minimal DTO]
    F -->|Mask| H[Trusted masking adapter]
    F -->|Relay| I[Scoped contact relay]
    F -->|Raw| J[Extra raw privilege + workflow]
    H --> K[Response contract]
    I --> K
    J --> K
    G --> K
    L[Policy/label/revoke version] --> C
    K --> M[No raw shared cache/log]
    K --> N[Recipient-specific egress]
~~~

### 31.6. Các lỗi cần sửa và ưu tiên

| Lỗi | Rủi ro | Biện pháp |
| --- | --- | --- |
| Frontend CSS che phone | Raw vẫn trong network | Server-side projection/masking |
| OrderEntity dùng cho mọi response | Over-sharing và schema drift | DTO theo use case |
| Event full order | Broker/consumer nhận dữ liệu thừa | Projection riêng theo recipient |
| GraphQL nested customer | Bypass chính sách REST | Resolver/service boundary dùng cùng PEP |
| Cache theo orderRef | Raw leak qua actor khác | No-store hoặc cache key/policy isolation |
| Export raw | Bản copy không kiểm soát | Export action và output allowlist |
| PDF overlay-only | Text layer/raw URL vẫn lộ | Redacted artifact thực + download authorization |
| Log APM raw body | Tràn dữ liệu vào observability | Tắt body capture, metadata audit |
| Assignment đã kết thúc | Actor vẫn dùng token cũ | Reauthorization, invalidation và test |
| Staging copy production | Bản sao ngoài scope | Synthetic fixtures, quyền/TTL riêng |
| Backup chứa policy cũ | Restore phục vụ RAW ngoài quyền | Reconcile policy/grants trước mở traffic |

### 31.7. Kế hoạch triển khai có kiểm chứng

1. **Inventory** các field, category, classification, source/derivative/copies.
2. Xác định **recipient–purpose–field matrix** và chốt chế độ OMIT/STATUS/MASK/RELAY/AGGREGATE/RAW.
3. Bổ sung row-level authorization theo tenant và assignment, không tin client mode.
4. Tách API DTO cho status, Support, Courier, Analytics và reviewer.
5. Đưa policy decision vào service boundary dùng cho REST, GraphQL, job, download.
6. Thay frontend-only masking bằng server-side output projection.
7. Với field được mã hóa, kiểm tra quyền trước decrypt, chỉ unwrap khi cần.
8. Thiết kế cache/response headers theo authorization và policy version.
9. Chặn filter/sort/search/count suy ra raw ngoài quyền.
10. Sửa event producer, CDC, DLQ, webhook theo recipient contracts.
11. Rà soát logger, APM, gateway, query logs, BI exports, CSV/PDF attachments.
12. Với PDF, tạo bản phát hành redacted thực; kiểm tra text layer và metadata.
13. Thử revoke assignment/token, stale cache, stream và queued export.
14. Quản lý retention của source, masked artifacts, logs, backups và bên nhận.
15. Chuyển staging/CI sang synthetic fixtures, tách quyền dữ liệu thật.
16. Chạy test end-to-end và ghi rõ target VERIFIED/PENDING.

### 31.8. Tiêu chí nghiệm thu

- Support chỉ nhận field thực sự cần, không có raw phone ở network/GraphQL/export.
- Người chưa được giao case không nhận response masked tiết lộ tồn tại record.
- Courier có active assignment chỉ thấy dữ liệu cần phục vụ chuyến.
- Courier sau kết thúc không còn đường raw qua token/cursor/cache cũ.
- Notification và Analytics không được cấp raw contact hoặc full order event.
- REST, GraphQL, WebSocket, batch export, BI và signed URL có policy tương thích.
- Cache không trả response của reviewer RAW cho Support hoặc tenant khác.
- Filter/sort/count không cho suy ra field bị che ngoài quyền được duyệt.
- Không có raw trong audit/APM/error logs do luồng masking tạo.
- PDF/OCR/file export không còn các lớp/metadata chưa được phép trong bản phát.
- Retention/hold xử lý độc lập với masked display.
- Backup restore không tái kích hoạt permission/policy cũ.
- Dữ liệu test dùng synthetic, không nhân bản production ngoài nhu cầu.
- Bằng chứng kiểm tra ghi chính xác scope và giới hạn.

### 31.9. Câu hỏi tự kiểm tra

1. Dynamic masking khác static masking ở điểm nào?
2. Vì sao masking trong CSS không phải security boundary?
3. Trình tự row authorization và field masking nên ra sao?
4. Vì sao actor có role Support chưa chắc xem được masked contact ở mọi case?
5. Khi nào OMIT tốt hơn LAST4?
6. Vì sao last4 vẫn có thể được coi là dữ liệu cá nhân?
7. DDM ở database có thay TDE hoặc application encryption không?
8. Vì sao SELECT từ view đã che không đủ nếu tài khoản còn quyền bảng gốc?
9. Filter theo raw birthDate có thể làm lộ thông tin đã che thế nào?
10. Query sort hoặc count cũng cần phân quyền vì sao?
11. Một CDN cache có thể làm bypass masking như thế nào?
12. GraphQL alias hoặc nested resolver tạo nguy cơ gì?
13. Vì sao producer phải giảm dữ liệu event trước khi phát?
14. Tại sao PDF overlay-only chưa phải redaction hoàn tất?
15. Mã hóa nguồn có che OCR text trong index không?
16. Vì sao raw access phải được kiểm tra lại khi assignment hoặc purpose thay đổi?
17. Một file đã tải có bị xóa bởi việc revoke quyền viewer không?
18. Vì sao dynamic masking không thay retention hoặc xử lý dữ liệu sai?
19. Những test nào chứng minh masking hiệu lực trên export và log?
20. Khi không rõ nhãn/owner, engine có nên tự cấp RAW không?

## 32. Sai lầm thường gặp

**Sai lầm 1 — “Dữ liệu hiện dấu sao là an toàn.”**  
Có thể raw vẫn có trong HTML source, network, debug, cache hoặc file export.

**Sai lầm 2 — “Masking là access control.”**  
Một record không được phép xem phải bị DENY đúng scope, không trả bản masked để lộ sự tồn tại.

**Sai lầm 3 — “Mọi field Confidential đều chỉ cần last4.”**  
Purpose, field semantics và rủi ro quyết định chế độ; đôi khi phải OMIT hoàn toàn.

**Sai lầm 4 — “Một role là đủ quyết định RAW.”**  
Cần tenant, assignment, action, purpose, field, lifecycle, policy version.

**Sai lầm 5 — “DDM trong DB đã bảo vệ khỏi mọi SQL reader.”**  
Quyền bảng gốc, UNMASK/admin, predicate, backup, export hoặc bản sao có thể bypass.

**Sai lầm 6 — “Chỉ che cột trả về, WHERE không sao.”**  
Filter/sort/count có thể tạo oracle suy ra giá trị ẩn.

**Sai lầm 7 — “Null có nghĩa người dùng chưa khai.”**  
Có thể là bị che hoặc chưa được phép; contract phải phân biệt.

**Sai lầm 8 — “Masked value tự là anonymized.”**  
Last4, mã vùng, reference và masked email vẫn có thể liên kết với cá nhân.

**Sai lầm 9 — “JSON serializer che trường là đủ.”**  
GraphQL, logging, events, exports và background jobs có đường riêng.

**Sai lầm 10 — “Mã hóa field thì không cần masking.”**  
Sau decrypt raw vẫn có thể bị chia sẻ quá mức; hai biện pháp có vai trò khác nhau.

**Sai lầm 11 — “Redact ảnh bằng hình chữ nhật đen.”**  
PDF text layer, annotation, EXIF hoặc object gốc có thể còn chứa nội dung.

**Sai lầm 12 — “Revoke role là xóa file đã tải.”**  
Revoke chỉ chặn đường mới trong phạm vi kiểm soát, không thu hồi mọi bản sao.

**Sai lầm 13 — “Log masked output nên trace chắc an toàn.”**  
Gateway và APM có thể ghi raw trước bước masking.

**Sai lầm 14 — “Một test UI đủ chứng minh không rò.”**  
Phải test response bytes, role, row, GraphQL, BI, event, file, cache, restore.

**Sai lầm 15 — “Dữ liệu sai thì cứ che.”**  
Accuracy cần correction, không thể dùng masking để tiếp tục quyết định bằng dữ liệu sai.

## 33. Checklist triển khai Dynamic masking

Trước khi đưa policy mới lên production, xác minh:

- **Purpose:** Mỗi recipient và field có mục đích sử dụng rõ.
- **Necessity:** Đã thử không thu/không chia sẻ, status, relay, coarse hoặc aggregate trước partial mask.
- **Inventory:** Asset, field path, category, lineage, owner và các bản sao đã biết.
- **Classification:** Nhãn được phê duyệt, conflict/unknown được kiểm soát.
- **Row authorization:** Actor không xem record ngoài tenant/assignment/case.
- **Action scope:** read_status khác read_masked, read_raw, export, share_external.
- **Field policy:** OMIT/MASK/RELAY/AGGREGATE/RAW có định nghĩa và test.
- **Trusted context:** Role/purpose/tenant/label không lấy từ client tự khai.
- **PDP/PEP:** Áp tại điểm xử lý thực, không chỉ frontend.
- **Projection:** DTO hẹp; không load hoặc decrypt raw nếu không cần.
- **DB:** Không nhầm DDM với encryption; giới hạn SELECT bảng gốc.
- **API:** REST/GraphQL/gRPC được kiểm tra nhất quán.
- **Inference:** Filter, sort, count, search và pagination có rule.
- **Cache:** Không dùng shared raw response; invalidate khi revoke/label đổi.
- **Events:** Producer giảm payload; CDC, DLQ và replay có scope.
- **Files:** CSV/XLSX/PDF/ảnh/OCR thật sự không chứa phần ngoài quyền.
- **AI:** Prompt, retrieval, embeddings, output, provider được review.
- **Logs:** Proxy, app, APM, audit không lưu raw ngoài mục đích.
- **Encryption:** Decrypt quyền hẹp, raw xử lý trong trusted boundary.
- **Retention:** Masked artifacts và nguồn có vòng đời riêng.
- **Deletion/accuracy:** Không dùng masking thay xóa hoặc sửa sai.
- **Access revoke:** Trạng thái assignment/token và policy version được cập nhật.
- **Backup/restore:** Reconcile nhãn, quyền, policy và bản sao trước phục vụ.
- **Testing:** Negative test cross-tenant, stale role, export, raw logging, PDF layer.
- **Evidence:** Ghi target và version VERIFIED; nêu phần PENDING.
- **Safety/accessibility:** UI cho biết bị hạn chế khác dữ liệu thiếu; đường phục vụ nhiệm vụ thiết yếu có thẩm quyền.

## 34. Tổng kết

**Dynamic masking** là một công cụ **kiểm soát lượng dữ liệu được tiết lộ ở thời điểm đọc**. Nó không chỉ thay chuỗi bằng dấu sao: hệ thống phải **xác định actor có được biết record không, mục đích và nhiệm vụ có hợp lệ không, field nào thật sự cần, nhãn và policy nào áp dụng, và dạng đầu ra tối thiểu nào đủ cho recipient**.

Chuỗi thực hành là **inventory + classification → purpose/recipient necessity → row/action authorization → field disclosure policy → projection hoặc mask ở trusted boundary → kiểm soát API/GraphQL/DB/BI/event/export/log/cache → kiểm tra inference và file ẩn → theo dõi revoke, retention, xóa, backup → test end-to-end và audit metadata**.

Một thiết kế đạt yêu cầu khi **raw data không được phát tới actor hay hệ thống không cần nó**, kể cả qua đường phụ hoặc bản sao; các tình huống cần truy cập hợp lệ vẫn được giải quyết có điều kiện; và kết quả che dữ liệu được chứng minh tại runtime thay vì chỉ dựa vào một màn hình có dấu sao.


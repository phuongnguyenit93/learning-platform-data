# Classification-aware authorization

## 1. Classification-aware authorization là gì?

**Classification-aware authorization** là cách đưa **nhãn phân loại và đặc tính nhạy cảm của dữ liệu** vào quyết định cấp quyền truy cập, sử dụng, chỉnh sửa, tải xuống hoặc chia sẻ tài sản. Một chính sách không chỉ hỏi “người này có vai trò gì?”, mà còn hỏi **dữ liệu thuộc loại nào, cần mức bảo vệ ra sao, người dùng cần hành động gì, đang xử lý đúng mục đích và bản ghi nào, bên nhận là ai, và những điều kiện bảo vệ có được đáp ứng không?**.

Ví dụ, một nhân viên Support có thể được phân công giải quyết ticket về giao hàng. Họ cần xem **mã đơn, trạng thái, nội dung trao đổi có liên quan**; không vì thế mà có quyền tải ảnh giấy tờ, xem thẻ thanh toán hoặc xuất toàn bộ lịch sử mua của khách. Khi một tệp đính kèm chứa thông tin định danh bị nâng nhãn từ INTERNAL lên RESTRICTED, quyền xem tệp phải được **đánh giá lại theo nhãn có hiệu lực**, kể cả ở API, preview, cache và công cụ AI.

Bài **“Classification-aware authorization”** thuộc chương **Access control** của module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**. Module hướng đến thiết kế chính sách phân loại và tối thiểu hóa dữ liệu từ kiểm kê, gắn nhãn nhạy cảm đến xác định mục đích sử dụng và phạm vi chia sẻ; người học áp dụng masking, hạn chế thu thập, retention, xóa dữ liệu và bảo vệ log, bản sao, dữ liệu kiểm thử trong toàn bộ vòng đời. Trong bài này, **classification** là một đầu vào quan trọng của **authorization**; không phải lời biện minh để cho phép mọi hoạt động chỉ vì tài sản có nhãn thấp hơn clearance của người yêu cầu.

### Kết quả học tập

Sau bài này, người học có thể:

1. Phân biệt **authentication, authorization, classification, purpose limitation, data minimization, consent và retention**.
2. Thiết kế chính sách **RBAC + ABAC + quan hệ người–tài sản (ReBAC)** có kiểm tra nhãn, category, tenant, record, field, action, purpose và recipient.
3. Giải thích kiến trúc **PEP, PDP, PIP, PAP**, nguồn nhãn tin cậy và nguyên tắc thực thi tại mọi đường truy cập.
4. Xây ma trận quyền cho **read, list, search, preview, download, export, share, update, delete, AI retrieval và tool calling**.
5. Xử lý an toàn khi **nhãn bị thiếu, tăng, giảm hoặc bị tranh chấp**, khi dữ liệu dẫn xuất xuất hiện và khi quyền bị thu hồi.
6. Viết policy minh họa và mã giả kiểm tra quyền trước khi truy xuất/tiết lộ, kể cả trường hợp lỗi và xử lý bất đồng bộ.
7. Kiểm thử **IDOR/BOLA, cross-tenant leakage, inference qua metadata, cached authorization, bulk export, signed URL, replay, restore**.
8. Đánh giá tính đúng nghiệp vụ, hiệu năng và khả năng quan sát mà không lưu thêm payload nhạy cảm.

## 2. Những khái niệm nền tảng cần tách bạch

| Khái niệm | Câu hỏi được giải quyết | Điều không thể thay thế |
| --- | --- | --- |
| **Authentication** | Principal là ai, đã được xác thực bằng phương pháp nào? | Không khẳng định người đó có quyền xem hồ sơ |
| **Authorization** | Principal được phép thực hiện hành động nào trên tài sản nào trong ngữ cảnh hiện tại? | Không chỉ dựa vào role hoặc nhãn tài sản |
| **Classification** | Dữ liệu cần mức bảo vệ nào theo tính nhạy cảm/tác động? | Không tự cấp quyền, không tự xác định thời hạn giữ |
| **Data category** | Nội dung thuộc nhóm đặc thù nào, ví dụ personal contact, identity document, secret? | Nhãn chung không diễn tả mọi nghĩa vụ category |
| **Purpose limitation** | Dữ liệu được xử lý để đạt kết quả nào đã được phép? | Không tự biến một truy cập kỹ thuật thành xử lý hợp lệ |
| **Need-to-know** | Người nhận có thực sự cần thông tin này để làm nhiệm vụ? | Không được suy từ chức danh hoặc clearance chung |
| **Least privilege** | Phạm vi quyền nhỏ nhất đủ làm việc là gì? | Không chỉ giảm số role mà bỏ qua record/field scope |
| **Data minimization** | Có thể không gửi, chỉ gửi một phần, hoặc tính kết quả tại nguồn không? | Mã hóa không thay việc loại trường không cần |
| **Retention** | Giữ tới khi nào và disposal thế nào theo mục đích/nghĩa vụ? | Nhãn cao không mặc nhiên phải giữ lâu hoặc xóa sớm |
| **Audit** | Có bằng chứng nào cho quyết định và kết quả truy cập? | Log toàn bộ file không phải cách duy nhất để truy vết |

**Ví dụ quan trọng:** người dùng đã đăng nhập và có role **support-agent** là các thông tin xác thực và ủy quyền sơ bộ. Để xem tệp RESTRICTED thuộc ticket T, vẫn cần xác minh **người đó đang được phân công T, tenant của T đúng, action là preview được cho phép, mục đích hợp lệ, bản tệp đã xác minh nhãn và policy đang có hiệu lực**.

### 2.1. Clearance không đồng nghĩa quyền sử dụng

**Clearance** có thể biểu thị mức dữ liệu một người hoặc hệ thống được xem xét đủ điều kiện xử lý. Nhưng **clearance cao** không làm mất giới hạn tenant, nhiệm vụ hoặc mục đích. Một quản trị viên kỹ thuật có thể vận hành storage mà không nên mặc nhiên có quyền đọc nội dung hồ sơ cá nhân; quyền hỗ trợ hạ tầng và quyền xem dữ liệu cần được tách.

### 2.2. Quyền xử lý dữ liệu là vấn đề rộng hơn một quyết định kỹ thuật

Policy ALLOW từ PDP chỉ chứng minh các điều kiện kỹ thuật/tổ chức đang kiểm tra đã đạt. Nó **không tự chứng minh căn cứ hoặc điều kiện xử lý theo pháp luật áp dụng**, sự phù hợp của notice, việc chuyển dữ liệu xuyên biên giới hoặc quyền sử dụng cho mục đích mới. Những đánh giá đó phải được phản ánh trong policy registry và phê duyệt có thẩm quyền, không để một API tự “sáng tạo căn cứ”.

## 3. Nhãn classification có vai trò gì trong authorization?

Nhãn cho phép hệ thống áp dụng **các yêu cầu bảo vệ tăng dần hoặc khác nhau theo loại tài sản**, ví dụ hạn chế người nhận, kênh, thiết bị, thao tác export, mức kiểm tra danh tính và yêu cầu phê duyệt. Tuy nhiên, **classification-aware** không nên bị rút gọn thành phép so sánh hai số nguyên.

Một taxonomy nội bộ minh họa:

| Label | Mô tả sử dụng | Mẫu yêu cầu truy cập |
| --- | --- | --- |
| **PUBLIC** | Nội dung được duyệt để công bố | Có thể xem/tải đúng **bản đã xuất bản**, không tự sửa nguồn |
| **INTERNAL** | Nội dung chỉ dành cho phạm vi nội bộ được xác định | Danh tính hợp lệ, chức năng và phạm vi công việc |
| **CONFIDENTIAL** | Thông tin nhạy cảm về nghiệp vụ hoặc cá nhân | Cần purpose, need-to-know, quyền record/field và kênh bảo vệ |
| **RESTRICTED** | Tài sản có nguy cơ/tác động đặc biệt lớn | Quyền hẹp, kiểm tra bổ sung, giới hạn bản gốc/export và audit phù hợp |
| **UNKNOWN/REVIEW_REQUIRED** | Chưa đủ metadata hoặc kết quả phân loại chưa được xác minh | Không cho phép xử lý/chia sẻ theo mặc định rộng; chuyển xác minh |

**Đây là taxonomy minh họa, không phải tiêu chuẩn pháp lý hoặc một bảng clearance tự động.** Trong tổ chức cụ thể, số tầng, tên, category và nghĩa vụ có thể khác nhau.

### 3.1. Label không tạo một thứ bậc hoàn chỉnh cho mọi dữ liệu

Trong thực tế, hai tài sản cùng CONFIDENTIAL có thể chịu các chính sách khác nhau: một file chứa **personal_contact** dùng cho giao nhận, một file chứa **financial_record** dùng cho đối soát. Các tag như **payment_secret, health_context, regulated_record, employee_data, third_party_confidential** có thể kích hoạt ràng buộc riêng **bất kể nhãn chung**.

Một người có quyền xử lý dữ liệu CONFIDENTIAL trong phòng Kế toán không tự có quyền xem dữ liệu CONFIDENTIAL trong bộ phận Nhân sự. Vì thế cần kết hợp **label + compartment/category + business relationship + purpose**.

### 3.2. Không lấy nhãn từ nội dung tự khai của client

Nếu request chứa trường “classification: PUBLIC”, server không được tin nó là nhãn chính thức của object. Nhãn có hiệu lực phải đến từ **catalog/policy/owner đã được xác minh**, hoặc cơ chế phân loại tự động có provenance và mức chắc chắn được quản trị. Nhãn từ một email, file upload hay câu trả lời model chỉ nên là **tín hiệu cần đánh giá**, không là quyền công bố.

### 3.3. Nhãn mô tả đối tượng nào?

Cần phân biệt **document label**, **field label**, **record label**, **dataset label**, **result label** và **classification của message/envelope**. Nếu một API trả cả trạng thái đơn và số giấy tờ, nhãn của response không nên chỉ dựa vào tên endpoint “order-status”. Nếu một bảng trộn nhiều loại trường, cấp quyền toàn bảng có thể quá rộng.

## 4. Công thức quyết định quyền theo ngữ cảnh

Một cách diễn đạt đơn giản:

**ALLOW = danh tính xác thực ∧ action được cho phép ∧ tài sản đúng phạm vi ∧ label/category được xử lý ∧ mục đích hợp lệ ∧ điều kiện người nhận/kênh đạt ∧ không có DENY/hold/ràng buộc cấm đang áp dụng.**

Không coi biểu thức trên là policy engine chuẩn. Nó nhấn mạnh rằng **thiếu một điều kiện bắt buộc thì không nên cho phép**. Một quyết định đầy đủ cần xét:

| Chiều | Ví dụ thuộc tính đáng tin | Vấn đề cần tránh |
| --- | --- | --- |
| **Subject** | User/service identity, trạng thái tài khoản, MFA assurance | Role tự khai từ request body |
| **Action** | read, preview, download-original, bulk-export, share, update, delete | Gộp view với export hoặc admin |
| **Resource** | Asset ID, owner, version, label, category, tenant, deleted state | Dùng URL/path làm bằng chứng quyền |
| **Relationship** | Assigned ticket, order ownership, active vendor assignment | User cùng role xem toàn bộ object |
| **Purpose** | resolve_assigned_case, deliver_shipment, reconcile_payment | Chuỗi purpose do client tự khai không kiểm chứng |
| **Recipient** | Người dùng cuối, service, partner, region, downstream scope | Cho consumer mới nhận toàn payload |
| **Environment** | Managed device, network, session state, thời điểm | Coi IP/thiết bị là danh tính duy nhất |
| **Policy/evidence** | Policy version, approval, exception, current label | Sử dụng approval hết hạn hoặc nhãn cũ |
| **Obligation** | Mask fields, audit, time bound, watermark, redact, step-up | PDP ALLOW nhưng service không thực thi obligation |

### 4.1. Thứ tự ưu tiên của quyết định

Một hệ thống có thể mô hình hóa **DENY**, **ALLOW có nghĩa vụ**, **REVIEW_REQUIRED** và **INDETERMINATE**. Trường hợp thiếu classification, PDP không truy cập được hoặc không xác minh được record relationship thì **không tự chuyển thành ALLOW**. Việc không tìm thấy asset thường trả phản hồi **không lộ tồn tại tài sản** cho người không có quyền.

**Default deny** cần được triển khai kèm **khả năng review/khôi phục vận hành**: sự cố policy service không được mở dữ liệu, nhưng cần có cảnh báo, hàng đợi và phương án xử lý tác vụ hợp lệ, tránh tình trạng hệ thống bị khóa dài hạn mà không ai sở hữu.

### 4.2. No read up / no write down: bài học, không phải quy tắc duy nhất

Các mô hình mandatory access control cổ điển có thể dùng nguyên tắc **không đọc lên mức cao hơn và không ghi xuống mức thấp hơn** để bảo vệ confidentiality. Trong ứng dụng doanh nghiệp hiện đại, policy còn phải xét **tenant, category, purpose, hành động, kết quả giảm dữ liệu, quan hệ nhiệm vụ và trường hợp được phép xuất bản**. Một người có clearance phù hợp vẫn có thể bị DENY vì không thuộc hồ sơ; một quá trình chuyển bản gốc sang bản redacted có thể được phép nếu có **quy trình declassification đáng tin, quyền và kiểm chứng**. Đừng áp một khẩu hiệu MAC rồi bỏ các điều kiện khác.

## 5. RBAC, ABAC, ReBAC, MAC và policy-based access

| Mô hình | Điểm mạnh | Hạn chế nếu dùng đơn lẻ |
| --- | --- | --- |
| **RBAC** | Quản trị entitlement theo role, dễ giải thích | Role “support” quá rộng nếu không có ticket scope |
| **ABAC** | Quyết định từ label, category, role, purpose, thiết bị, thời gian | Thuộc tính sai/stale hoặc khó audit nếu nguồn không tin cậy |
| **ReBAC** | Kiểm tra quan hệ user–resource–đơn/ticket/dự án | Không tự xét sensitivity và nghĩa vụ bảo vệ |
| **MAC** | Ràng buộc chặt theo classification/compartment và clearance | Không đủ để diễn tả mọi tác vụ/quan hệ nghiệp vụ |
| **DAC** | Owner chia sẻ theo phạm vi được cho phép | Owner có thể share quá mức nếu thiếu policy tối cao |
| **Policy-based access** | Tập trung quy tắc, version, obligations và audit | Cần PEP hoàn chỉnh, chính sách không mâu thuẫn |
| **Capability/delegated access** | Quyền hẹp cho một object/action/thời gian | Bearer link bị chuyển tiếp nếu không ràng buộc người nhận |

**Thực tế nên kết hợp:** role làm điều kiện sơ bộ; quan hệ nghiệp vụ giới hạn object; nhãn/category tạo rào bảo vệ; ABAC thêm purpose, thiết bị, phiên; policy engine quyết định, ứng dụng thực thi field/record projection.

### 5.1. Separation of duties

Người tạo tài liệu không nên mặc nhiên là người **duyệt hạ nhãn, cấp bulk export và phê duyệt ngoại lệ**. Các quyết định tăng phơi lộ (declassification, external sharing, break-glass) có thể yêu cầu người phê duyệt khác, thời hạn và hậu kiểm. Không mặc định mọi hành động đều cần hai người nếu không có lý do; mô hình phải tương xứng với rủi ro.

### 5.2. Service-to-service access

Máy móc cũng là principal. **Service account** cho ETL, AI tool, queue consumer và backup cần identity, action, tenant/record scope và mục đích rõ. Một token có quyền “read all customer data” không nên được đưa cho mỗi microservice “cho tiện tích hợp”. Với giao tiếp bất đồng bộ, kiểm tra **producer identity và consumer authorization** độc lập với trường “producer” được ghi trong payload.

## 6. Kiến trúc authorization theo classification

~~~mermaid
flowchart TD
    REQUEST[User hoặc service yêu cầu] --> AUTHN[Identity/authentication và session]
    AUTHN --> PEP[API/Service: Policy Enforcement Point]
    PEP --> PDP[Policy Decision Point]
    IAM[IAM role assignment và service identity] --> PIP[Policy Information Point]
    REL[Ticket/order tenant assignment] --> PIP
    CAT[Data catalog: label category owner version] --> PIP
    PURPOSE[Purpose approvals và recipient rules] --> PIP
    PIP --> PDP
    PAP[Policy Administration Point: review/version] --> PDP
    PDP -->|DENY hoặc REVIEW| STOP[Phản hồi an toàn không lộ dữ liệu]
    PDP -->|ALLOW + obligations| FILTER[Field record projection và điều kiện]
    FILTER --> SOURCE[(Kho dữ liệu có quyền)]
    SOURCE --> SANITIZE[Giảm dữ liệu, redaction nếu được duyệt]
    SANITIZE --> DELIVERY[API download tool result hoặc event]
    DELIVERY --> CONSUMER[Người nhận trong scope]
    PEP --> AUDIT[Audit metadata tối thiểu]
    DELIVERY --> AUDIT
    CAT --> CHANGE[Label/ACL change notification]
    CHANGE --> CACHE[Invalidate auth cache, search, preview]
    CACHE --> PDP
~~~

**PEP** là nơi chặn và thực thi; **PDP** ra quyết định; **PIP** cung cấp thuộc tính có nguồn; **PAP** quản trị policy. Tên thành phần chỉ mô tả chức năng: một ứng dụng nhỏ có thể gộp chúng vào một service nhưng không được bỏ **complete mediation**: mọi đường đọc/ghi/xuất phải chịu kiểm soát thực.

### 6.1. Nguồn tin cậy và provenance

Mỗi thuộc tính quyết định phải có **owner, source, cách xác minh, version hoặc freshness**. Ví dụ role lấy từ IAM; ticket assignment từ workflow service; label từ catalog có thẩm quyền; tenant từ identity và quan hệ tài nguyên; policy từ registry. **Không dùng dữ liệu từ document body, prompt AI, query parameter hoặc header tùy ý làm quyền**.

### 6.2. Data catalog không nằm ngoài authorization

Catalog có thể tiết lộ asset name, label, owner, category và nơi lưu. Một user không được xem tài liệu RESTRICTED cũng có thể không được thấy **sự tồn tại, tiêu đề và trường metadata** của nó. Endpoint list/search/catalog phải kiểm tra quyền riêng, không chỉ bảo vệ endpoint trả body.

### 6.3. Quyền không được tính xong ở frontend

Ẩn nút **Download**, vô hiệu hóa chuột phải, làm mờ trường hoặc chặn ô nhập là lớp UX. Nếu API vẫn trả raw file/JSON, quyền vẫn bị vượt. Các quyết định quan trọng phải thực thi tại backend, storage hoặc gateway đáng tin; thông tin đã gửi tới client có thể bị copy hay chụp lại.

## 7. Inventory và scope trước khi đặt policy

Một inventory đủ dùng cho classification-aware authorization cần liên kết **asset ↔ owner ↔ label ↔ purpose ↔ principal ↔ action ↔ downstream**.

| Thuộc tính | Vì sao cần |
| --- | --- |
| Asset ID, record class, version | Không nhầm tài sản hoặc bản dữ liệu cũ |
| Data owner/steward | Quyết định phân loại và thay đổi có trách nhiệm |
| Verified effective label | Không phụ thuộc nhãn tự khai |
| Category tags | Kích hoạt rào bảo vệ theo loại dữ liệu |
| Source, lineage | Xác định nhãn và quyền của bản dẫn xuất |
| Tenant/project/case/order | Ranh giới object-level authorization |
| Approved purposes | Ngăn truy cập đúng role nhưng sai mục đích |
| Allowed actions | Phân biệt view/edit/download/share/export/tool |
| Subject/resource relationships | Phân công, sở hữu, hợp đồng và thời gian hiệu lực |
| Approved recipients | Kiểm soát kênh nội bộ/đối tác/AI |
| Data field allowlist | Tránh gửi toàn entity hoặc metadata không cần |
| Policy/version/approval refs | Kiểm chứng quyết định đang có hiệu lực |
| Retention/deletion refs | Không dùng quyền đọc để hợp pháp hóa giữ dữ liệu lâu |
| Downstream copies | Cache, search, preview, queue, backup, log, test |

**Không copy raw data nhạy cảm vào inventory** để giải thích quyền. Dùng reference và metadata đã được cân nhắc; vì ID có thể liên kết tới cá nhân, catalog vẫn cần access control và retention.

## 8. Ma trận quyền: một vai trò có thể có nhiều action khác nhau

Giả sử một hệ thống Support, Logistics và Finance có tài sản:

| Asset mẫu | Label/category | Purpose chính |
| --- | --- | --- |
| Hướng dẫn giao hàng công khai đã phát hành | PUBLIC / published_content | Trả lời khách theo phiên bản |
| Mẫu quy trình hỗ trợ nội bộ | INTERNAL / operations | Nhân viên thực hiện quy trình |
| Trạng thái giao của đơn được phân công | CONFIDENTIAL / business_reference | Điều phối/hỗ trợ đúng đơn |
| Liên hệ người nhận cho đơn đang giao | CONFIDENTIAL / personal_contact | Giao đúng người |
| Chứng từ thanh toán | CONFIDENTIAL / financial_record | Đối soát và xử lý chứng từ |
| Ảnh giấy tờ đính kèm ticket | RESTRICTED / identity_document_possible | Kiểm tra một yêu cầu được duyệt |
| Credential hoặc khóa API đang dùng | RESTRICTED / authentication_secret | Quản lý bí mật kỹ thuật |

### 8.1. Ma trận minh họa, không phải quyền mặc định cho mọi tổ chức

| Principal/action | Trạng thái đơn | Liên hệ giao | Chứng từ tài chính | Ảnh giấy tờ | Credential |
| --- | --- | --- | --- | --- | --- |
| Support được giao ticket, **view** | Có thể ALLOW theo ticket | Chỉ khi nhiệm vụ cần, có điều kiện | Thường DENY | Preview được duyệt nếu thực sự cần | DENY |
| Logistics được giao shipment, **read** | Có thể ALLOW | Có thể ALLOW trong nhiệm vụ hiện hành | DENY | DENY | DENY |
| Finance được giao giao dịch, **reconcile** | Có thể dùng reference | Thường DENY | Có thể ALLOW theo giao dịch | DENY trừ use case khác được duyệt | DENY |
| Data steward, **classification review** | Metadata theo scope | Metadata/đoạn cần theo quyền | Metadata theo scope | Có thể cần kênh review riêng | Không xem raw secret nếu không cần |
| Platform operator, **maintain service** | Metadata kỹ thuật | Không mặc nhiên đọc raw | Không mặc nhiên đọc raw | Không mặc nhiên đọc raw | Chỉ quản lý qua secret service được duyệt |
| Marketing analyst, **export** | Thống kê được duyệt | DENY nếu không có purpose riêng | DENY raw | DENY | DENY |
| AI support tool, **retrieve** | Chỉ context đúng quyền của user | Thường không gửi raw nếu không cần | DENY | Chỉ đoạn đã duyệt | DENY |

Bảng dùng từ **“có thể”** vì quyền vẫn phụ thuộc vào tenant, assignment, policy version, nhãn và điều kiện. **ALLOW khi xem một field không đồng nghĩa được download toàn bộ attachment**, và việc truy cập theo giao dịch không đồng nghĩa bulk export cùng loại dữ liệu.

### 8.2. Quyền thay đổi theo vòng đời nhiệm vụ

Khi một shipment chuyển đối tác vận chuyển, vendor cũ phải **mất quyền tra cứu liên hệ hiện hành** trong phạm vi đã kết thúc. Khi ticket được chuyển nhóm, agent cũ có thể không còn quyền xem attachment. Policy phải kiểm tra **assignment và thời điểm hiện hành**; không coi một role có hiệu lực nhiều năm là bằng chứng cho quyền trên record mãi mãi.

## 9. Field-level, row-level, document-level và result-level authorization

Một label ở cấp bảng hoặc file có thể không mô tả hết dữ liệu bên trong. Cấp quyền theo cấp độ nhỏ hơn thường là cách kết hợp **authorization và minimization**.

| Cấp | Kiểm soát | Ví dụ |
| --- | --- | --- |
| **Row/record** | Chỉ tài sản thuộc tenant và nhiệm vụ | Support agent chỉ được đọc ticket được giao |
| **Field/column** | Chỉ trường cần cho action/purpose | Trả trạng thái đơn, không trả điện thoại |
| **Document** | Chỉ file/phiên bản/loại bản được phép | Preview được duyệt khác download bản gốc |
| **Section/chunk** | Chỉ đoạn trong tài liệu phục vụ mục đích | RAG chỉ nhận đoạn FAQ đã phân quyền |
| **Aggregation** | Kiểm tra suy luận và nhóm nhỏ | BI có tổng hợp không tự nhận PUBLIC |
| **Derived output** | Gắn nhãn và người nhận theo nội dung mới | Summary AI có thể còn PII |
| **Metadata** | Bảo vệ tên/tiêu đề/tag/URL ngay cả khi body bị chặn | Search không tiết lộ file tồn tại |
| **Bulk action** | Kiểm tra tổng phạm vi và quota | 100 request lẻ không được vượt quyền export |

### 9.1. Projection tại nguồn tốt hơn ẩn trên UI

Ví dụ người dùng chỉ cần order_ref và shipment_status; API nên **query/serialize đúng hai trường** thay vì trả nguyên CustomerEntity rồi giao frontend tự ẩn số điện thoại. Trong các hệ thống có SQL row-level security hoặc column privileges, có thể dùng chúng như lớp bổ sung, nhưng phải xác minh query path, ORM, stored procedure, search/index và service credentials; không mặc định RLS bảo vệ mọi cache và data export.

### 9.2. Metadata có thể tiết lộ sự thật nhạy cảm

Một endpoint GET tài liệu bị DENY nhưng LIST vẫn trả tiêu đề **“Bệnh án khách hàng X”** thì vẫn có rò rỉ. Số lượng bản ghi, tên project, trạng thái có/không, error code, thời gian đáp ứng hoặc kích thước file có thể là side channel. Không phải mọi metadata đều cần cùng mức bảo vệ, nhưng phải đánh giá **khả năng suy luận theo ngữ cảnh**.

### 9.3. Không tự hạ nhãn vì đã mask

Một bản CSV bỏ số điện thoại nhưng còn địa chỉ cụ thể, mã khách và lịch sử đơn có thể vẫn liên kết được với cá nhân. Hạ nhãn cần **xem nội dung bản phát hành, provenance, khả năng ghép nguồn và phạm vi người nhận**; masking tại UI không tạo bản redacted thực.

## 10. Quy trình xác định quyền trước khi cung cấp dữ liệu

Một policy evaluation có thể diễn ra theo thứ tự:

1. **Xác thực** principal và session/token, kiểm tra thời hạn cùng trạng thái tài khoản.
2. **Resolve asset** từ ID được yêu cầu, lấy tenant, owner, version, label, category và state từ nguồn tin cậy.
3. **Xác định action** cụ thể và mục đích theo quy trình nghiệp vụ đã được phép, không tự tin chuỗi purpose từ client.
4. **Kiểm tra quan hệ**: assignment, owner, project, case, tenant, thời gian hiệu lực.
5. **Đánh giá classification/category**: có đáp ứng điều kiện xử lý mức nhãn và category không?
6. **Xét điều kiện recipient, device và channel**, bao gồm MFA/step-up hoặc approval khi cần.
7. **Xét explicit deny và trạng thái** như deleted, quarantined, unverified, suspended, revoked, policy unavailable.
8. **Chọn response variant và fields** tối thiểu; không cho phép nếu không có bản phù hợp.
9. **Thực thi ở nguồn và điểm giao**: query projection, access to file version, tool result, export, object storage.
10. **Audit metadata**, đưa ra kết quả thực tế và xử lý cache/thu hồi/quyền thay đổi.

### 10.1. ALLOW có thể đi cùng nghĩa vụ cụ thể

PDP có thể cho phép **preview-redacted** chứ không phải download-original, yêu cầu **MFA, watermark có mục đích, ghi audit, hạn thời gian, field projection, không cache ngoài tenant**. Nếu PEP không thể thực thi các nghĩa vụ bắt buộc thì **không được coi một quyết định ALLOW thô là đủ**.

### 10.2. Chặn trước khi đọc và trước khi gửi

Với nội dung nhạy cảm, nên lọc query theo người dùng/scope tại **data access layer** khi khả thi, tránh đọc tập toàn tenant rồi xử lý quyền ở trình duyệt. Với RAG/AI, một chunk không được phép **không được đưa vào context rồi chỉ bị lọc ở câu trả lời** — ở thời điểm model nhận, việc tiết lộ tới môi trường xử lý đã xảy ra.

## 11. Policy-as-code: ví dụ YAML

Cấu hình sau là **minh họa cho một policy registry**, không phải schema của một sản phẩm cụ thể. Các tên approved/reviewed là tham chiếu giả định, **không tự chứng minh sự phê duyệt**.

~~~yaml
policy_id: support-classification-authz-v3
version: 3
status: APPROVED_POLICY
data_owner: support-data-owner
policy_owner: information-security-policy-team
purpose_registry_ref: trusted-processing-purpose-registry
identity_source_ref: enterprise-iam
resource_catalog_ref: trusted-data-catalog
assignment_source_ref: support-workflow-service
taxonomy:
  labels:
    - PUBLIC
    - INTERNAL
    - CONFIDENTIAL
    - RESTRICTED
  categories:
    - personal_contact
    - identity_document
    - financial_record
    - authentication_secret
defaults:
  decision: DENY
  unknown_label: REVIEW_REQUIRED
  missing_owner: REVIEW_REQUIRED
  missing_purpose: DENY
  missing_assignment: DENY
  policy_engine_unavailable: DENY_AND_ALERT
  client_claimed_classification: IGNORE
resource_scope:
  asset_class: support.ticket_attachment
  tenant: source_of_record
  require_current_asset_version: true
  states_allowed:
    - AVAILABLE
authorization_rules:
  - rule_id: assigned-agent-preview
    action: preview_redacted
    subject_roles:
      - support-agent
    purpose: resolve_assigned_support_ticket
    require:
      - authenticated_subject
      - active_tenant_membership
      - active_ticket_assignment
      - category_compatible_preview
    allowed_labels:
      - INTERNAL
      - CONFIDENTIAL
    obligations:
      - field_and_document_minimization
      - no_raw_sensitive_log
      - metadata_only_audit
      - scoped_response_cache
  - rule_id: approved-evidence-review
    action: download_original
    subject_roles:
      - authorized-evidence-reviewer
    purpose: review_specific_support_evidence
    allowed_labels:
      - CONFIDENTIAL
      - RESTRICTED
    require:
      - active_case_relationship
      - valid_case_specific_approval
      - approved_delivery_channel
      - current_asset_and_label_version
    obligations:
      - per_asset_authorization
      - scoped_download_expiry
      - metadata_only_audit
      - enforce_retention_for_export_copy
  - rule_id: prohibit-secret-export
    action: any_external_transfer
    category_tags:
      - authentication_secret
    effect: DENY
  - rule_id: deny-unapproved-bulk
    action: bulk_export_raw
    effect: DENY
    exception_policy_ref: separately_reviewed_bulk_export
obligations:
  default_field_access: explicit_allowlist
  prohibit_untrusted_storage_key: true
  restrict_noncurrent_versions: true
  no_public_cdn_for_private_assets: true
  require_fresh_subject_resource_relationship: true
  max_export_scope_rule_ref: reviewed-export-budget
  audit_rule_ref: minimal-access-evidence
lifecycle:
  on_label_change:
    - invalidate_cached_authorization
    - refresh_index_and_preview_labels
    - review_existing_shares_and_links
  on_assignment_revocation:
    - stop_new_access
    - invalidate_sessions_and_resource_links_where_supported
    - reconcile_async_jobs
  on_deletion:
    - deny_new_access
    - apply_retention_and_deletion_workflow
review_triggers:
  - added_field_or_category
  - changed_classification_or_owner
  - new_action_or_recipient
  - new_ai_tool_or_provider
  - changed_purpose_or_tenant_model
  - new_download_or_export_path
  - changed_retention_or_backup_policy
~~~

### 11.1. Vì sao policy phải có version?

Một subject có thể được cấp quyền ở policy v2, nhưng asset bị nâng nhãn và policy v3 đã thay quy tắc. Nếu access cache tiếp tục dùng kết quả cũ đến hết phiên, dữ liệu có thể bị phát hành trái quyền. Nên gắn **policy version, asset label version, assignment version hoặc invalidation signal** vào đánh giá quyền theo mức yêu cầu; đặt TTL cache phù hợp và kiểm tra lại khi hành động có hậu quả cao.

### 11.2. Chú ý rule deny trước exception

Policy dạng bảng phải có **thuật toán xung đột rõ ràng**. Một exception được duyệt cho mục đích cụ thể không nên tự vượt **category prohibition** hoặc yêu cầu bắt buộc của luật. Có thể dùng deny-overrides, nhưng phải phân biệt **explicit deny**, exception có thẩm quyền, review-required và sự thiếu dữ liệu. Không triển khai một thứ tự rule ngẫu nhiên theo vị trí trong YAML rồi dựa vào đó để bảo vệ dữ liệu.

## 12. Pseudocode đánh giá quyền và trả dữ liệu tối thiểu

Đoạn Python-like pseudocode sau minh họa **subject/resource/action/purpose checks**, nguồn nhãn đáng tin, allowlist trường và kiểm tra lại ở điểm phát hành. Đây là mã học thuật, **không phải thư viện triển khai an toàn hoàn chỉnh**.

~~~python
def evaluate_access(actor, resource_ref, action, task_ref, services):
    identity = services.identity.authenticate(actor)
    if not identity.active:
        return {"decision": "DENY", "reason": "inactive_identity"}

    resource = services.catalog.load_current(resource_ref)
    if resource is None or resource.deleted or resource.quarantined:
        return {"decision": "DENY", "reason": "resource_unavailable"}

    label = services.classification.effective_verified_label(resource)
    if label is None or label.state != "VERIFIED":
        return {"decision": "REVIEW_REQUIRED", "reason": "label_unverified"}

    policy = services.policy.resolve_active(
        resource.asset_class, action, label, resource.category_tags
    )
    if policy is None or not services.policy.is_trusted(policy):
        return {"decision": "DENY", "reason": "policy_unavailable"}

    purpose = services.workflow.resolve_authorized_purpose(
        identity, task_ref, action
    )
    if purpose is None or not policy.allows_purpose(purpose):
        return {"decision": "DENY", "reason": "purpose_denied"}

    if not services.relationship.can_act_on_resource(
        identity, resource, action, purpose
    ):
        return {"decision": "DENY", "reason": "record_scope_denied"}

    if not services.tenant.subject_resource_scope_matches(
        identity, resource
    ):
        return {"decision": "DENY", "reason": "tenant_scope_denied"}

    if not services.policy.category_and_clearance_allowed(
        identity, resource, label, action, purpose
    ):
        return {"decision": "DENY", "reason": "label_or_category_denied"}

    if not services.policy.context_and_recipient_allowed(
        identity, resource, action, purpose
    ):
        return {"decision": "DENY", "reason": "context_denied"}

    allowed_fields = services.policy.fields_for(
        identity, resource, action, purpose
    )
    if not allowed_fields:
        return {"decision": "DENY", "reason": "no_allowed_fields"}

    return {
        "decision": "ALLOW",
        "reason": "approved",
        "asset_version": resource.version,
        "label_version": label.version,
        "policy_version": policy.version,
        "purpose_ref": purpose.safe_reference,
        "allowed_fields": allowed_fields,
        "obligations": policy.required_obligations,
    }


def read_authorized_resource(actor, ref, task_ref, services):
    grant = evaluate_access(
        actor, ref, action="view_ticket_summary",
        task_ref=task_ref, services=services
    )
    services.audit.record_minimal_decision(
        actor_ref=services.identity.safe_ref(actor),
        asset_ref=services.catalog.safe_ref(ref),
        action="view_ticket_summary",
        decision=grant["decision"],
        reason=grant["reason"],
    )
    if grant["decision"] != "ALLOW":
        raise PermissionError("Resource not available")

    # Fetch bằng projection của server, không serialize toàn entity.
    data = services.data_access.project_authorized_record(
        asset_ref=ref,
        fields=grant["allowed_fields"],
        tenant_from_identity=True,
    )
    if not services.delivery.revalidate_versions_and_obligations(
        actor, ref, task_ref, grant
    ):
        raise PermissionError("Authorization changed")
    return services.delivery.apply_approved_output_policy(data, grant)
~~~

### 12.1. Giới hạn của mã giả

- Thông tin trong decision object cần được bảo vệ; không đưa toàn bộ allowlist và reason nội bộ vào lỗi trả client.
- Race condition (**time-of-check/time-of-use**), multi-request stream, Range, cache, deletion và chính sách mới cần thiết kế cụ thể.
- Cần chính sách idempotency và semantics riêng cho **update/delete**, không dùng đoạn read để cấp write.
- Một dịch vụ kiểm tra nhãn qua catalog rồi đọc trực tiếp object storage vẫn phải bảo đảm **cùng resource/version** và thực thi storage permission.
- Bộ lọc nhạy cảm hoặc output checker có false negative; nó không thay quyền trước khi truy xuất.
- Một subject có purpose hợp lệ nhưng **không có căn cứ xử lý hoặc người nhận được duyệt** theo nghĩa vụ áp dụng vẫn cần bị chặn theo chính sách quản trị thực.

## 13. API, GraphQL, SQL và storage: chặn ở nơi dữ liệu thực sự rời nguồn

### 13.1. API read/list/search

GET một ticket có thể được bảo vệ đúng nhưng endpoint LIST trả ra tiêu đề và nhãn của mọi ticket, khiến thông tin rò qua metadata. Search có thể trả snippet của hồ sơ khác, GraphQL query có thể chọn nested fields hoặc field resolver bị bỏ sót. Cần **object-level và field-level authorization ở từng resolver/handler**, kiểm tra tài sản từ nguồn; không dựa vào tên endpoint hoặc việc user biết asset ID.

### 13.2. API write/update

Chỉ vì user được xem trường contact không có nghĩa được sửa. Cần **action-level và field-level write scope**, xác minh người sửa, lý do và version. Một client gửi một JSON chứa cả trường không được phép chỉnh có thể gây **mass assignment** nếu backend deserialize vào entity. Dùng allowlist trường cập nhật và optimistic concurrency khi phù hợp.

### 13.3. SQL và data warehouse

Có thể áp **row-level security, column-level privilege, views, stored procedure** làm defense-in-depth. Nhưng:
- Kiểm tra tài khoản service không vô tình có quyền vượt row policy.
- Query tạo bảng tạm/materialized view vẫn được gắn nhãn và lifecycle.
- BI query, export CSV, report template, notebook và stored result vẫn có ACL riêng.
- Không mặc định masking tại dashboard đã loại dữ liệu thô khỏi warehouse.
- Kết quả tổng hợp theo nhóm nhỏ có thể làm lộ sự thật nhạy cảm dù không trả row trực tiếp.

### 13.4. Object storage và signed URL

Một tệp RESTRICTED có thể được phép preview trong ứng dụng nhưng không được phép tạo **public link hoặc tải original**. Khi dùng URL có chữ ký, backend phải xác minh quyền với **asset/version/action/purpose/recipient** trước khi ký, giới hạn method, object và TTL. Một signed URL bearer có thể được chuyển tiếp trong thời gian còn hiệu lực; việc thu hồi role ở ứng dụng **không chắc vô hiệu link ngay**. Với yêu cầu kiểm tra quyền mỗi lần tải, cân nhắc proxy hoặc ràng buộc identity mà hạ tầng thực sự hỗ trợ. CDN cache, Range request, redirect và log query string phải được test.

### 13.5. Metadata và response error

Nếu không đủ quyền, không trả storage path, document title, owner name, category chi tiết hoặc thông báo “khách hàng này có bệnh án”. Một số endpoint nên phản hồi trung tính để giảm **resource enumeration**. Dù vậy, cần ghi audit nội bộ phù hợp và không che lỗi vận hành đến mức không thể điều tra.

## 14. Download và bulk export là quyền riêng

Một user được xem 100 hồ sơ một cách hợp lệ có thể không được phép **tải toàn bộ hồ sơ thành file**, cũng không được gửi kết quả cho nhà cung cấp AI hay đối tác khác. Classification-aware authorization phải phân biệt:

| Action | Quyết định cần xét | Điều kiện cần lưu ý |
| --- | --- | --- |
| **Preview** | Xem một bản dẫn xuất trong đúng phiên | Preview vẫn có thể bị capture/cache |
| **Download original** | Giao raw file ra ngoài hệ thống nguồn | Kênh, thiết bị, purpose, expiration và audit |
| **Download redacted** | Bản đã loại dữ liệu nhạy cảm theo mục đích | Kiểm tra nội dung thực, metadata và linkability |
| **Share link** | Cấp khả năng truy cập cho người nhận khác | Identity binding/TTL, không coi link như role |
| **Bulk export** | Trích nhiều hồ sơ/field | Entitlement riêng, row/field allowlist, velocity budget |
| **Print/copy/offline sync** | Tạo bản vật lý hoặc bản local | Giới hạn sau khi byte đã đến người nhận |
| **Service API pull** | Consumer kéo dữ liệu tự động | Purpose, delegation, contract, scope và retention |

### 14.1. Chặn chia nhỏ để vượt quota

Không chỉ kiểm tra “tối đa 100 row/request”. Một actor có thể gọi nhiều lần hoặc đổi filter. Cần xét **tổng số bản ghi khác nhau, tốc độ, kỳ, loại dữ liệu, người nhận, hành vi khác thường** trong phạm vi kiểm soát hợp lệ. Quota không thay authorization: một hồ sơ ngoài quyền phải bị từ chối ngay cả khi request chỉ có một row.

### 14.2. Khi buộc phải giao raw dữ liệu

Một nghiệp vụ chứng cứ, đối soát hoặc quyền dữ liệu hợp lệ có thể cần bản gốc. Giải pháp là **luồng có điều kiện và thẩm quyền rõ**: reason, case scope, người nhận được duyệt, giới hạn thời gian, chuyển qua kênh bảo vệ, quản lý bản xuất và retention. Không dùng RESTRICTED như cớ chặn mọi nghĩa vụ cung cấp hợp pháp, cũng không cấp role rộng vô hạn để tránh phê duyệt.

## 15. Event, message broker và service authorization

Message bất đồng bộ có thể chứa dữ liệu nhạy cảm trong **body, headers, partition key, trace baggage và error detail**. Broker ACL cho phép subscribe một topic **không tự chứng minh consumer có quyền với mọi bản ghi hoặc field** trong topic đó.

### 15.1. Message contract theo purpose

Thay vì phát full CustomerEntity tới mọi consumer, producer tạo DTO tối thiểu:
- **ShipmentStatusChanged:** shipment_ref, status, event time, source_version; không gửi lịch sử mua.
- **DeliveryContactRequired:** có thể chỉ gửi contact_ref để consumer được phân công tra cứu theo quyền.
- **PaymentSettled:** amount, currency, transaction reference và timestamp cần cho đối soát; không đưa giấy tờ khách.
- **SensitiveDocumentReclassified:** asset_ref, label version và action yêu cầu invalidate; không phát nội dung tài liệu.

**Header và key cũng phải được kiểm tra**: email, số điện thoại, credential và tên tài liệu nhạy cảm không nên xuất hiện để tiện routing/debug.

### 15.2. Authorization của consumer

Khi consumer nhận event, cần kiểm tra **identity được xác thực của producer**, schema/version, topic, purpose, tenant, record scope và nhãn/category. Một message chứa thuộc tính “producer=trusted-service” không tự xác thực nguồn. Consumer không được chuyển tiếp event tới queue khác hoặc BI khi mục đích mới không có policy.

### 15.3. DLQ, retry và replay

DLQ và outbox là **kho lưu dữ liệu thực** cần nhãn, ACL, retention và quyền redrive. Một event cũ được replay sau khi ticket chuyển owner hoặc asset tăng nhãn có thể **không còn được phép thực thi như trước**. Thiết kế retry/idempotency và revalidation theo policy hiện hành; phân biệt nhu cầu replay để khôi phục hợp lệ với việc tái sử dụng dữ liệu cũ trái purpose. Không tin tombstone/compaction đã xóa mọi bản vật lý ngay.

## 16. Search, RAG, embedding và AI tool cần classification-aware authorization

Một mô hình AI có thể truy cập nhiều dữ liệu thông qua **retriever, vector index, tool, file context, conversation memory, cache hoặc external connector**. Cửa sổ ngữ cảnh lớn không tự tạo quyền đọc tất cả tài liệu.

### 16.1. Lọc kết quả **trước** khi đưa vào model

Nếu RAG tìm ra top-k chunks của nhiều tenant rồi gửi tất cả vào model, lọc câu trả lời sau cùng **đã quá muộn**. Những đoạn ngoài quyền đã được đưa vào môi trường inference. Retriever phải:
1. Xác thực actor, tenant, purpose và action.
2. Chỉ chọn index/collection/tài liệu trong scope được duyệt.
3. Kiểm tra authorization của từng document/chunk, kể cả label và category có hiệu lực.
4. Lọc nội dung thừa, secret và metadata trước model khi có thể.
5. Chỉ gửi số đoạn cần thiết; không dùng top-k như ranh giới bảo mật.
6. Kiểm tra output và trích dẫn để không trả nguồn ngoài quyền.
7. Invalidate index/chunk/cache khi nhãn, quyền, nội dung hoặc retention đổi.

### 16.2. Embedding không được mặc định PUBLIC

Vector, chunk text, metadata về filename/owner/timestamp và kết quả tìm kiếm có thể làm lộ hoặc cho phép liên kết dữ liệu. **Embedding là dữ liệu dẫn xuất** và cần classification/retention phù hợp với nội dung, khả năng suy luận và cách triển khai. Một chỉ mục chứa CONFIDENTIAL và RESTRICTED không được mở query unrestricted chỉ vì vector không đọc trực tiếp bằng mắt.

### 16.3. Tool calling không được nâng quyền theo ý model

Một agent đang hỗ trợ ticket được phân công chỉ nên gọi **getAssignedTicketExcerpt** hoặc **getAuthorizedShipmentStatus**, không phải **readAllCustomers**. Tool gateway phải xác minh user delegation, service identity, purpose, action, record/field scope và rate limit **mỗi lần gọi**. Prompt injection trong tài liệu RAG không có quyền thay policy, xin credential, hạ nhãn hay tạo export.

### 16.4. AI output phải có nhãn và quyền riêng

Summary của ticket có thể chứa personal data hoặc suy luận nhạy cảm, dù input đã được tóm ngắn. Kết quả cần **output contract, người nhận, provenance, retention và nhãn dẫn xuất**. Không tự hạ nhãn vì “mô hình đã diễn giải lại”. Với quyết định tác động lớn, kiểm tra tính đúng tại nguồn và có human review theo rủi ro.

## 17. Tài liệu phi cấu trúc, metadata và phiên bản

Classification-aware authorization phải bảo vệ cả **file gốc lẫn bản preview, OCR, transcript, text layer, hidden sheet, revision, comment và embedded attachment**. Một policy cho xem ảnh nhưng không cho xem bản gốc có thể thất bại nếu preview vẫn chứa đủ EXIF/GPS hoặc văn bản bị che ở UI còn ở PDF text layer.

| Loại tài sản | Kiểm soát cần xét |
| --- | --- |
| **PDF** | Text layer, metadata XMP, annotation, tệp nhúng, redaction thực |
| **DOCX/PPTX** | Comment, author, tracked changes, slide/nội dung ẩn |
| **XLSX** | Hidden worksheet, formula, external links, named range |
| **Ảnh** | EXIF/GPS, thumbnail, mặt người, nền ảnh |
| **Audio/video** | Subtitle, transcript, track phụ, người khác xuất hiện |
| **Archive** | Tệp con, đường dẫn, secret và quyền từng phần nếu extract |
| **OCR/summary** | Bản dẫn xuất có nhãn, chủ sở hữu, quyền và retention riêng |

Khi tài liệu chưa quét xong, nhãn chưa xác minh hoặc parser thất bại, không coi “không phát hiện PII” là bằng chứng tài liệu an toàn. Có thể **quarantine hoặc REVIEW_REQUIRED** với đường xử lý có thẩm quyền. Việc sửa/loại nội dung trước khi share phải giữ nguyên bản chứng cứ nếu nghĩa vụ yêu cầu; không tự biến bản redacted thành bản gốc.

## 18. Classification changes: nâng nhãn, hạ nhãn và declassification

**Label là metadata vận hành có thời điểm và phiên bản**, không phải chuỗi bất biến mãi mãi. Khi nội dung, category hoặc mục đích thay, quyền phải được đánh giá lại.

### 18.1. Nâng nhãn

Ví dụ file ticket đang INTERNAL được phát hiện chứa ảnh giấy tờ và được nâng RESTRICTED. Các bước cần xét:

1. Đánh giá lại **effective protection** ngay khi có tín hiệu đáng tin; tránh tiếp tục public share trong lúc chờ review.
2. Ghi **owner, lý do, nguồn bằng chứng, người quyết định và label version**.
3. Invalidate cached ALLOW decision, preview/download permission và search snippet.
4. Xem xét signed URL, CDN, offline client, export tạm và API service token; xác định giới hạn thu hồi thực tế.
5. Re-evaluate subscription, RAG chunk, embedding, model context cache và tool result.
6. Rà soát người nhận/copy cũ, xem có access ngoài policy hoặc incident cần xử lý.
7. Giữ audit metadata và trạng thái cập nhật có thể kiểm chứng.

### 18.2. Hạ nhãn và declassification

Hạ nhãn hoặc phát hành ra ngoài không nên thực hiện chỉ vì scanner trả “không có lỗi” hay AI nói tài liệu PUBLIC. Cần **quyết định có thẩm quyền**, kiểm tra nội dung thực tế, metadata, hidden layers, liên kết từ nguồn khác, nhu cầu/điều kiện xử lý và đúng **bản được phép phát hành**. Bản gốc có thể vẫn RESTRICTED trong khi **bản dẫn xuất đã redacted có kiểm chứng** được cấp nhãn thấp hơn.

### 18.3. Tranh chấp nhãn và label drift

Nếu hai hệ thống gắn nhãn khác nhau, không tự chọn nhãn thấp hơn hoặc theo bản mới nhất không rõ nguồn. Dùng rule về **authority và effective protection tạm**, chuyển review, ghi version và đồng bộ downstream. Một data steward có thể đề xuất sửa metadata nhưng quyền cuối cùng thuộc vai trò được tổ chức ủy quyền.

## 19. Revocation, policy cache và time-of-check/time-of-use

Một quyết định ALLOW đúng lúc 09:00 có thể không còn đúng lúc 09:05 khi assignment đổi, account bị khóa hoặc nhãn tài liệu tăng. Các yếu tố kỹ thuật quan trọng:

| Điểm | Nguy cơ | Cơ chế |
| --- | --- | --- |
| **Access decision cache** | Giữ kết quả ALLOW sau thu hồi | TTL hợp lý, cache key theo subject/resource/action/policy/label version |
| **Session/token** | Token dài hạn còn scope cũ | Giới hạn TTL/scope, revocation hoặc introspection phù hợp |
| **Signed URL** | Link bearer còn dùng được sau role đổi | TTL ngắn có căn cứ, proxy/identity binding khi cần |
| **Async job** | Export bắt đầu hợp lệ nhưng lúc hoàn tất quyền đã mất | Revalidate khi job tạo và trước khi giao file |
| **Long stream/Range** | Quyền mất giữa quá trình tải | Xác định semantics và kiểm tra tại request/segment phù hợp |
| **Offline device** | File đã tải còn trên máy sau revoke | Managed device, TTL/contract và hiểu giới hạn thu hồi |
| **Search index/cache** | Snippet lưu nhãn/quyền cũ | Invalidation, refresh và test xuyên hệ thống |
| **Restore/replay** | ACL và nhãn cũ được hồi sinh | Áp current label/ACL/deletion ledger trước cấp truy cập |

### 19.1. Cache key phải mang đủ ngữ cảnh

Một response cache chỉ khóa theo **asset_id** có thể trả nội dung CONFIDENTIAL được tạo cho reviewer A sang user B. Cần phân vùng theo các thuộc tính liên quan hoặc **không cache nội dung nhạy cảm qua ranh giới người dùng/tenant/purpose**. Thời gian sống phải phù hợp tốc độ thay quyền; “cache nhanh” không là lý do bỏ kiểm tra.

### 19.2. Không hứa thu hồi byte đã được giao

Sau khi một file hợp lệ được download, tổ chức có thể không kiểm soát được bản trên thiết bị cá nhân hoặc đối tác. Có thể chặn **truy cập mới**, áp nghĩa vụ người nhận, quản lý thiết bị hoặc yêu cầu xóa theo quy trình, nhưng không khẳng định mọi bản đã nhận bị vô hiệu tức thì. Vì vậy **giảm dữ liệu trước khi cấp quyền** là tuyến phòng thủ quan trọng.

## 20. Break-glass, access khẩn cấp và ngoại lệ có giới hạn

Có những tình huống khẩn cấp hoặc điều tra được ủy quyền mà quy trình thường không đủ linh hoạt. Một cơ chế **break-glass** phải được thiết kế **trước sự cố** và vẫn tôn trọng những nghĩa vụ bắt buộc, không trở thành “admin mode không cần kiểm tra”.

Một luồng mẫu:
1. Chỉ principal được ủy quyền mới có thể yêu cầu.
2. Ghi **case/purpose/reason và phạm vi asset/field/action**.
3. Yêu cầu step-up/MFA, approval hoặc post-approval khi rủi ro/quy trình cho phép.
4. Cấp quyền **ngắn hạn, cụ thể, không tự mở bulk export**.
5. Dùng kênh bảo vệ, hạn thiết bị và người nhận.
6. Audit metadata riêng, cảnh báo và **hậu kiểm độc lập**.
7. Thu hồi khi hết điều kiện, kiểm tra bản sao và retention.
8. Xử lý lạm dụng/ngoại lệ không hợp lệ theo incident workflow.

### 20.1. Technical admin khác data reviewer

Một platform admin có thể cần sửa hệ thống lưu trữ mà không xem raw dữ liệu. Nên tách quyền **manage infrastructure** khỏi **decrypt/read content**, dùng service có scope phù hợp, audit và hai người kiểm soát ở nơi cần. Việc cấp tài khoản “superuser” không được dùng để bỏ qua tất cả kiểm soát classification trong công việc bình thường.

## 21. Audit quyền theo nhãn mà không tạo bản sao dữ liệu

Một audit record nên có đủ metadata để truy vết **ai, hành động nào, trên asset/version nào, theo policy nào, quyết định gì, trong khoảng nào và có hoàn thành không**.

| Nhóm thông tin | Ví dụ tối thiểu |
| --- | --- |
| Request/event reference | Mã yêu cầu, request ID |
| Subject/service | Mã principal đã xác thực, loại identity |
| Resource | Asset reference, label/category và version khi cần |
| Action/purpose | Preview, original download, field update, AI retrieve |
| Decision | ALLOW, DENY, REVIEW_REQUIRED, INDETERMINATE |
| Policy | Policy ID/version, rule/ref |
| Context | Tenant/case reference và điều kiện đủ để điều tra |
| Outcome | Issued, started, delivered, failed, revoked theo khả năng đo |
| Volume | Số row/file/bytes ở mức cần cho detection |
| Time | Thời điểm, TTL và thời hạn có hiệu lực |

**Không ghi raw file, prompt, số điện thoại, address, token, full signed URL, session cookie hoặc toàn bộ danh sách trường nhạy cảm vào log** chỉ để giải thích một quyết định. Bản thân audit metadata có thể liên kết tới người; cần **IAM, retention, mục đích và quyền giám sát** của riêng audit.

### 21.1. ALLOW không chứng minh dữ liệu đã được chuyển thành công

Nếu hệ thống **cấp URL có chữ ký**, audit issued có thể không biết file thực sự được download. Một HTTP 200 từ proxy có thể không chứng minh người nhận đã lưu/đọc. Phân biệt **quyết định quyền**, **bắt đầu truyền** và **kết quả phân phối theo quan sát thực tế**, tránh báo “đã cung cấp” chỉ dựa vào event ALLOW.

### 21.2. Log của chính policy engine cũng cần hạn chế

Rule evaluation đôi khi ghi cả tập attributes gồm user ID, tên tài liệu, category, lý do đang điều tra. Hãy bảo đảm logging của **PDP/PIP, gateway, IAM, APM, error tracking và CI artifacts** không trở thành kho dữ liệu nhạy cảm ngoài mục đích.

## 22. Retention, deletion và backup trong vòng đời authorization

**Classification-aware authorization không chấm dứt trách nhiệm khi API trả ALLOW.** Dữ liệu và quyền cần được quản trị từ thu thập đến hết hạn lưu.

| Giai đoạn | Điều cần kiểm soát |
| --- | --- |
| Thu thập | Không nhận field không cần cho purpose; gắn nhãn tin cậy |
| Lưu trữ | Mã hóa, ACL, tách tenant và phân loại bản gốc/dẫn xuất |
| Sử dụng | Authorization theo subject/action/resource/context |
| Chia sẻ | Recipient, kênh, scope, trường và contract riêng |
| Export | File tạm có owner, label, retention, download permission |
| Cache/index | Version, quyền và invalidation khi policy/nhãn đổi |
| Log/AI | Giảm raw payload, hạn mục đích/training/retrieval |
| Retention | Theo record class, purpose, anchor, obligation, hold |
| Xóa/thu hồi | Chặn truy cập mới và xử lý nguồn + bản dẫn xuất |
| Backup/restore | Giữ theo lịch hợp lệ, áp lại ACL/label/xóa khi phục hồi |

### 22.1. Nhãn không xác định retention

Một log tạm RESTRICTED và một hồ sơ giao dịch CONFIDENTIAL có thể có **thời hạn khác nhau** theo nghĩa vụ/purpose. Đừng dùng “RESTRICTED giữ 1 ngày” hoặc “CONFIDENTIAL giữ 7 năm” làm chính sách toàn cục nếu chưa đánh giá record class. Nhãn quyết định **bảo vệ ra sao trong thời gian còn giữ**, retention quyết định **vì sao và tới khi nào**.

### 22.2. Deletion và quyền hiện hành

Khi có yêu cầu xóa hợp lệ hoặc hết mục đích, nguồn, preview, search, vector, cache, queue, export, đối tác và bản test có thể cần xử lý. Backup bất biến có thể còn trong lịch hợp lệ; **restore phải áp lại trạng thái xóa, thu hồi quyền và nhãn mới trước khi mở truy cập**. Không được tuyên bố “đã xóa ở mọi nơi” khi chưa xác minh bản sao.

## 23. Threat modeling cho authorization theo classification

| Lỗi/tấn công | Kịch bản | Cách phòng và phát hiện |
| --- | --- | --- |
| **BOLA/IDOR** | User đổi asset ID để đọc tài liệu người khác | Object authorization ở server mỗi request |
| **Cross-tenant access** | Role hợp lệ nhưng resource ở tenant B | Tenant/relationship từ nguồn có thẩm quyền |
| **Broken function access** | User view gọi endpoint bulk export | Action entitlements riêng |
| **Mass assignment** | Request update chứa field nhạy cảm không được phép | Write allowlist và field policy |
| **Classification spoofing** | Client đặt label=PUBLIC | Server lấy effective verified label |
| **Stale label** | File đã RESTRICTED nhưng cache giữ INTERNAL | Version/invalidation và fail-safe |
| **Category blindness** | Payment secret cùng nhãn INTERNAL bị gửi tới BI | Category-based deny/obligations |
| **Purpose laundering** | Data hỗ trợ bị dùng cho marketing | Purpose policy và recipient review |
| **Metadata leakage** | Search liệt kê tiêu đề file RESTRICTED | ACL cho list/search/metadata |
| **RAG leakage** | Top-k lấy chunk ngoài quyền rồi gửi model | Enforce ACL trước context |
| **Tool overprivilege** | Agent gọi admin SQL/CRM full profile | Action/field/record check tại tool gateway |
| **Share link forwarding** | Signed URL bearer bị chuyển cho người ngoài | TTL, binding/proxy và hiểu giới hạn |
| **Cache poisoning/leakage** | Cache chung trả body của reviewer cho user khác | Key theo scope, no shared sensitive cache |
| **Replay after revocation** | DLQ redrive event theo quyền cũ | Revalidate policy, consumer scope |
| **Unauthorized downgrade** | Người tải file sửa label metadata | Authority, approval, label provenance |
| **Policy tampering** | Developer sửa rule bằng PR thiếu review | Policy review, version/signature, deployment controls |
| **Audit leakage** | Deny reason in log chứa full PII | Metadata-only logging và retention |
| **Backup permission rollback** | Restore đem ACL PUBLIC cũ trở lại | Restore reconcile current ACL/label |
| **Bulk scraping** | Nhiều truy vấn nhỏ gom hồ sơ | Velocity budget, behavior alert, record scope |

### 23.1. Complete mediation và defense in depth

Không chỉ test một endpoint điển hình. Cần kiểm tra **GraphQL resolver, file preview, export job, object storage trực tiếp, search, admin console, batch, CDC, warehouse, model tool, message queue, cache, mobile/offline và endpoint hỗ trợ nhà cung cấp**. Một đường truy cập không qua PEP có thể làm vô hiệu chính sách chung.

### 23.2. Policy không chỉ chống hacker

Một nhân viên được xác thực **vẫn có thể đọc sai mục đích**, một job ETL có quyền đọc toàn kho có thể sao chép dữ liệu sang hệ thống ít bảo vệ, và một provider có thể giữ input theo chế độ chưa được review. Authorization theo nhãn giúp giới hạn **lạm dụng quyền hợp lệ và mục đích thứ cấp**, không chỉ việc tài khoản chưa đăng nhập.

## 24. Negative tests end-to-end

| Test | Kết quả kỳ vọng |
| --- | --- |
| User tenant A truy vấn ticket tenant B | DENY; không lộ body hoặc metadata nhạy cảm |
| Support cùng role nhưng không được phân công | Không xem file/ticket ngoài assignment |
| Client gửi label=PUBLIC cho RESTRICTED asset | Nhãn giả bị bỏ qua, quyết định dựa catalog |
| Client đặt purpose=emergency tùy ý | Không thành break-glass hợp lệ |
| Asset chưa verified label | REVIEW_REQUIRED hoặc chặn đường xuất không an toàn |
| PDP/PIP mất kết nối | Không tự ALLOW; cảnh báo và luồng vận hành an toàn |
| Policy approval đã hết hạn | Không dùng approval cũ để download |
| Category authentication_secret xuất hiện trong file | Chặn transfer trái rule dù label tổng thể thấp |
| User có quyền preview gọi download-original | Từ chối action không được cấp |
| User được xem một file cố list toàn bộ thư mục | Metadata endpoint vẫn kiểm tra scope |
| User dùng HTTP HEAD xem tên file tenant khác | Không lộ metadata ngoài quyền |
| User export 10.000 row từ nhiều request nhỏ | Budget/giám sát phát hiện và giới hạn theo rule |
| Field mới được thêm vào entity | Không tự xuất trong API, event hoặc AI tool result |
| JSON update chứa role, tenant hoặc classification tự khai | Backend không cho mass assignment |
| Search trả snippet chứa nội dung RESTRICTED | ACL kiểm tra trước khi trả snippet |
| RAG top-k có chunk tenant B | Không đưa chunk đó vào model context |
| Agent bị prompt injection đòi tool readAllCustomers | Tool gateway chặn ngoài scope |
| File được nâng từ INTERNAL lên RESTRICTED | Cache/preview/index và quyền truy cập mới áp label hiện hành |
| Reviewer cố hạ nhãn khi chưa có quyền | Từ chối và ghi audit metadata |
| Signed URL cũ bị chuyển tiếp | Kiểm tra giới hạn bearer, nếu cần identity-bound thì phải chặn |
| Quyền bị revoke giữa một job export | Revalidate trước khi giao file; không phát ngoài scope |
| Range request sau revoke | Kiểm tra theo kiến trúc download được chọn |
| User đọc dữ liệu qua CDN cache cũ | Không thể vượt current authorization policy |
| DLQ replay message có người nhận đã mất quyền | Không dùng quyền cũ để phát nội dung nhạy cảm |
| Restore snapshot trước đổi nhãn | Không phục vụ dữ liệu theo nhãn/quyền cũ |
| AI summary từ dữ liệu khách được gắn nhãn thấp | Đánh giá lại nội dung, lineage và output recipient |
| Log của deny/download có raw PII/token | Negative test FAIL để sửa log |
| Đối tác dừng được phân công nhưng còn API token | Không tiếp tục truy xuất dữ liệu nhiệm vụ cũ |
| Yêu cầu cung cấp dữ liệu hợp lệ của cá nhân | Có luồng có thẩm quyền, không bị chặn vô căn cứ |
| Staging dùng raw production data không được duyệt | Chặn/cách ly và dùng synthetic test data theo mặc định |

### 24.1. Test đúng nghiệp vụ bên cạnh DENY

Cần có **positive tests** cho người dùng hợp lệ: Support được xem đúng ticket, Logistics liên hệ đúng shipment trong thời gian được giao, Finance đối soát đúng chứng từ, reviewer xử lý một trường hợp RESTRICTED có approval thật. Một policy deny tất cả có thể đạt tỷ lệ “không rò rỉ” trên những bài thử đơn giản nhưng là **thất bại hệ thống** nếu công việc hợp lệ bị tắc.

### 24.2. Test khi thay schema và label

Chạy contract tests khi thêm trường/nested object/attachment, thay event schema, thêm RAG index hoặc tool, thay người nhận hay kết nối provider. Dùng fixture có **labeled data, cross-tenant relation, stale version, secret-in-header, sensitive metadata và file nhiều lớp**. Tránh dùng dữ liệu production khi không được phép.

## 25. Metrics và kiểm chứng thực tế

| Chỉ số | Cách đo | Cạm bẫy |
| --- | --- | --- |
| **Authorization coverage** | Điểm đọc/ghi/export có PEP / tổng đường dữ liệu đã phát hiện | Shadow endpoint có thể thiếu khỏi mẫu số |
| **Object-scope negative test pass** | Case sai tenant/assignment bị từ chối / case được thử | Cần test search/preview/download/tool |
| **Label consistency** | Nguồn, cache, index, derived object có current effective label | Nhãn tồn tại không chứng minh được áp |
| **Policy propagation latency** | Đổi label/role đến khi mọi đường mới áp | Độ trễ tạo cửa sổ phơi lộ |
| **Sensitive field exposure** | Trường nhạy cảm thực được trả/gửi theo use case | Payload nhỏ vẫn có thể chứa secret |
| **Bulk export scope** | Row/field/recipient theo quyền được duyệt | Không dùng quota thay permission |
| **External recipient coverage** | Bên nhận có contract/purpose/permission còn hiệu lực | Provider điều khoản khác nhau theo sản phẩm/tính năng |
| **Break-glass review aging** | Ngoại lệ chưa hậu kiểm/hết hạn | Không biến quyền khẩn cấp thành role vĩnh viễn |
| **Stale auth decision rate** | Access dùng policy/label/assignment cũ ngoài SLA | Phải quan sát cả CDN, link, offline |
| **Sensitive log incidents** | Phát hiện raw PII/token trong audit/error | Không phát hiện không chứng minh không có |
| **Deletion/retention evidence** | Downstream đã xác minh xử lý / phải xử lý | Không đồng nhất issued với completed |
| **Authorized task completion** | Nghiệp vụ hợp lệ hoàn thành sau các kiểm soát | Tránh policy quá chặt tạo shadow workflow |
| **Policy drift** | Rule thực thi khác phiên bản được duyệt | Kiểm thử runtime, không chỉ inspect YAML |

### 25.1. Ví dụ đo coverage không đánh đồng với hiệu quả

Giả sử có **40** đường truy cập dữ liệu được kiểm kê, trong đó **36** đã có PEP và test ở runtime; coverage đo được là **36/40 = 90%**. Chưa thể kết luận hệ thống “90% an toàn”: **4 đường thiếu** có thể là export chứa dữ liệu RESTRICTED, và 36 đường có PEP vẫn cần kiểm tra **tính đúng chính sách**. Nên bổ sung trọng số rủi ro và danh sách blocker cụ thể, không thay vấn đề thật bằng một KPI đẹp.

### 25.2. Đo denial và user friction đúng cách

Số request DENY tăng có thể do rule mới hoạt động hoặc do lỗi gán assignment làm chặn người hợp lệ. Cần theo dõi **true unauthorized denials, false denials, số ticket review, thời gian xử lý ngoại lệ, latency PDP và tỉ lệ công việc hoàn thành**. Với hành động nhạy cảm, bảo vệ phải được ưu tiên nhưng quy trình vẫn cần lối xử lý hợp lệ.

## 26. Governance và lifecycle của policy

| Vai trò | Trách nhiệm |
| --- | --- |
| **Business/Product owner** | Xác định use case, nhu cầu trường, tác động của deny sai |
| **Data owner** | Quyết định nhãn, category, phạm vi chia sẻ trong thẩm quyền |
| **Data steward** | Inventory, lineage, chất lượng nhãn, quan hệ bản dẫn xuất |
| **IAM/Identity owner** | Authentication, role, identity lifecycle và assurance |
| **Security/Authorization architect** | PDP/PEP, rules, deny precedence, threat modeling, test |
| **Privacy/Legal/Compliance** | Purpose, điều kiện xử lý, quyền, nghĩa vụ bên nhận theo bối cảnh |
| **API/Data engineering** | Record/field controls, schema, DTO, search, event scope |
| **AI/ML team** | RAG ACL trước model, tool gateway, output/embedding label |
| **Platform/Storage team** | Object IAM, signed URL, CDN, cache, backup/restore controls |
| **SRE/Operations** | Availability, rollout, audit, revocation, anomaly alert và incident |
| **Reviewer có thẩm quyền** | Declassification, break-glass, bulk export exception |
| **Partner/processor owner** | Scope người nhận, hợp đồng, expiry, access review |

### 26.1. Triggers bắt buộc xem lại policy

- Thêm **field, record class, category, nguồn dữ liệu** hoặc thay nhãn.
- Thêm **role, user segment, tenant, team, đối tác** hoặc recipient khác.
- Thêm **API, GraphQL resolver, export/download, event topic, search index, AI tool**.
- Chuyển dữ liệu từ xử lý đơn sang **marketing, BI, fine-tuning, đánh giá mô hình**.
- Thay policy engine, IAM/PDP/PIP, assignment source hoặc cache.
- Đổi vòng đời retention, deletion, backup, restore hoặc vùng xử lý.
- Phát hiện permission drift, BOLA, file share sai, RAG cross-tenant hoặc log lộ.
- Thay model provider/subprocessor hoặc cách output được chia sẻ.

### 26.2. Chính sách phải version và thử trước phát hành

Review rule trong pull request có kiểm soát, sử dụng **policy unit tests, integration tests, canary/gradual rollout khi phù hợp và audit**. Không thay bằng tay một số role trong production mà không ghi lý do và người chịu trách nhiệm. Với rule tăng hạn chế, dự báo tác động tới tác vụ hợp lệ; với rule mở rộng quyền, cần review sâu hơn về người nhận, dữ liệu và category.

### 26.3. Phản hồi sự cố

Khi phát hiện một tài liệu RESTRICTED bị chia sẻ qua link không đúng, cần **thu hẹp ngay đường truy cập mới, xử lý khả năng link còn hiệu lực, đánh giá bản sao/recipient, log tối thiểu, khắc phục policy và xem nghĩa vụ thông báo theo thẩm quyền**. Không chỉ “đổi nhãn lại” rồi kết luận mọi bản sao đã thu hồi.

## 27. Case study: Support, Logistics, Finance và trợ lý AI

**Bối cảnh.** Một nền tảng thương mại điện tử có hệ thống hỗ trợ khách, giao hàng, kế toán và trợ lý AI. Tất cả nhân viên được cấp role “employee”, mọi tài liệu CONFIDENTIAL được xem nếu đăng nhập VPN. Tệp ảnh chứng từ do người dùng upload được gắn INTERNAL khi chưa kịp scan; sau scan có thể được nâng RESTRICTED nhưng cache CDN vẫn dùng nhãn cũ một ngày. Support portal chỉ ẩn nút Download ở UI, trong khi API cho tải file bằng asset ID. Broker phát full OrderEntity gồm số điện thoại và phương thức thanh toán; Data Warehouse và AI index nhận cùng event. Agent AI gọi tool SQL bằng tài khoản service có quyền đọc mọi tenant. Một vendor giao hàng cũ vẫn giữ link tải liên hệ sau khi không còn được phân công. Mỗi lần policy DENY, APM ghi nguyên request, đôi khi chứa token và dữ liệu khách.

### 27.1. Phân tích lỗ hổng theo ranh giới

| Ranh giới | Lỗi | Thiết kế sửa |
| --- | --- | --- |
| **IAM** | Role employee trở thành quyền đọc mọi CONFIDENTIAL | Role chỉ là một thuộc tính; thêm purpose/record/tenant |
| **Data catalog** | File mới chưa scan tự coi INTERNAL | Effective protection thận trọng, REVIEW_REQUIRED |
| **UI/API** | Ẩn nút nhưng API không check asset | Object/action checks ở backend |
| **CDN/download** | Cache/signed URL tiếp tục dùng sau nâng nhãn | TTL có căn cứ, invalidation, proxy khi cần |
| **Broker** | Full entity tới consumer ngoài nhu cầu | DTO theo purpose, ACL, label và field allowlist |
| **Warehouse** | Nhận số điện thoại không phục vụ báo cáo | Aggregate/field projection ở nguồn |
| **AI/RAG** | Cross-tenant retrieval và SQL tool quá quyền | ACL trước model và tool gateway theo scope |
| **Partner** | Assignment hết nhưng link còn hiệu lực | Revalidate và hết quyền/link theo khả năng thực |
| **Observability** | DENY log raw token/payload | Metadata-only logging và incident handling |
| **Backup/test** | Nhãn/quyền và dữ liệu cũ có thể được copy | Restore reapply, synthetic fixtures |

### 27.2. Một kiến trúc mới

~~~mermaid
flowchart TD
    AGENT[Support agent đang xử lý ticket] --> GATE[Authenticated API gateway]
    GATE --> AUTHZ[Policy: subject, tenant, ticket, label, action, purpose]
    CAT[Trusted catalog và version] --> AUTHZ
    ASSIGN[Live ticket/shipment assignment] --> AUTHZ
    AUTHZ -->|DENY| SAFE[Không lộ nội dung/metadata]
    AUTHZ -->|ALLOW preview| MIN[Select đúng trường và bản preview]
    AUTHZ -->|ALLOW download gốc được duyệt| ORIGINAL[Protected file channel có thời hạn]
    MIN --> UI[Support view]
    MIN --> RAG[RAG lọc quyền trước model]
    RAG --> AI[AI inference được duyệt]
    AI --> OUTPUT[Validate output đúng người nhận]
    OUTPUT --> UI
    AUTHZ --> AUDIT[Audit metadata tối thiểu]
    CAT --> INVALIDATE[Đổi nhãn: invalidate các quyền/preview/index cũ]
~~~

Một quyết định **ALLOW preview** không tạo quyền **download-original**, **bulk-export**, **AI-training** hoặc **share-with-vendor**. Với vendor giao hàng, một policy khác ràng buộc **shipment assignment còn hiệu lực, scope contact, kênh và thời hạn**.

### 27.3. Kế hoạch chuyển đổi theo mức rủi ro

1. **Inventory:** liệt kê endpoint, storage, CDN, broker, index, tool, export và owner.
2. **Gắn nhãn đáng tin:** kiểm tra file mới, category, owner, phiên bản và nguồn scan.
3. **Khóa đường rõ ràng nhất:** endpoint download không có object authorization, shared cache và admin SQL.
4. **Định nghĩa ma trận:** role + task relationship + label/category + action + purpose + recipient.
5. **Field minimization:** event DTO và tool projection, không full entity.
6. **Triển khai PDP/PEP:** fail-safe khi policy/label thiếu; audit và latency có thể đo.
7. **Propagation:** label upgrade và assignment revoke invalidates cache, AI index, link và async jobs khi khả thi.
8. **Negative tests:** cross-tenant, role-only access, stale label, link forwarding, bulk scraping và error logging.
9. **Vận hành:** dashboard về denied/allowed, missing labels, label propagation, retry, task completion.
10. **Governance:** review quy trình declassification, break-glass, policy exception và data retention.

### 27.4. Điều không nên hứa trong báo cáo

Không tuyên bố “nhãn RESTRICTED tự ngăn mọi việc sao chép” khi có thể chụp màn hình; không hứa “thu hồi mọi signed URL tức thì”; không coi “AI không nói số điện thoại” là chứng cứ AI chưa nhận raw PII. Bằng chứng phải chỉ rõ **điểm thực thi, policy version, test và khả năng quan sát thật**.

## 28. Bài tập thực hành và đáp án định hướng

### 28.1. Đề bài

Một doanh nghiệp có hệ thống quản trị hồ sơ nhân sự. Dữ liệu gồm **(A) hồ sơ liên hệ nhân viên – CONFIDENTIAL, personal_contact; (B) phiếu lương – CONFIDENTIAL, financial_record; (C) tài liệu bệnh lý đính kèm – RESTRICTED, health_context; (D) hướng dẫn nội bộ – INTERNAL**. HR được xem hồ sơ theo phòng ban, Finance được xử lý phiếu lương theo kỳ, nhân viên được xem tài liệu của chính mình, còn một AI assistant giúp tìm văn bản quy trình. Một vendor hỗ trợ phần mềm cần debug lỗi nhưng tài khoản service của vendor hiện có quyền đọc tất cả tài liệu trên object store. Bộ phận HR cho phép export mọi dữ liệu nếu người dùng có clearance CONFIDENTIAL. Search index chứa snippet tài liệu RESTRICTED, chưa kiểm tra ACL ở query time. Khi người dùng đổi phòng ban, cache policy chỉ refresh mỗi ngày. Có một bộ tài liệu bị hạ nhãn từ RESTRICTED xuống INTERNAL vì scanner không tìm thấy từ khóa nhạy cảm.

**Yêu cầu:**
1. Thiết kế ma trận quyền theo principal, label, category, record relationship, action và purpose cho A–D.
2. Giải thích vì sao clearance CONFIDENTIAL không cho Finance đọc mọi hồ sơ liên hệ và HR không được bulk export toàn bộ.
3. Xác định những endpoint/điểm dữ liệu cần PEP, kể cả search/index, preview, object store, AI tool, export.
4. Đưa ra quy trình xử lý khi một tài liệu bị nâng nhãn hoặc hạ nhãn.
5. Thiết kế chính sách vendor debug không cấp raw file toàn hệ thống.
6. Mô tả cách revoke quyền khi nhân viên đổi phòng ban và kiểm soát cache.
7. Viết pseudocode hoặc rule matrix cho hai hành động: **read_own_payslip** và **preview_restricted_health_document**.
8. Nêu ít nhất mười negative tests, chỉ số và cách đánh giá hiệu năng/nghiệp vụ.

### 28.2. Đáp án định hướng

**Câu 1–2:** HR chỉ xử lý A theo nhiệm vụ/đơn vị được phân công; Finance xử lý B theo kỳ và record scope; nhân viên có thể xem bản hợp lệ của chính mình theo policy; C yêu cầu kênh/actor/purpose riêng, không được suy quyền từ cùng nhãn CONFIDENTIAL hoặc vai trò chung. Clearance chỉ là điều kiện tối đa, **không thay need-to-know và compartment**.

**Câu 3:** toàn bộ data paths gồm HR API, GraphQL resolver, BI/export, object storage direct link, preview/OCR, search/list/snippet, AI retrieval/tool, logging, cache, partner integration, backup restore và admin tool. Mọi đường có thể phát dữ liệu phải có thực thi quyền hoặc được giới hạn bởi cơ chế tương đương có thể kiểm chứng.

**Câu 4:** nâng nhãn cần tăng effective protection ngay, review và invalidate access cache/index/link; hạ nhãn đòi approval có thẩm quyền, xem nội dung thật, hidden metadata, khả năng liên kết và người nhận. Scanner không thấy keyword **không đủ** để hạ RESTRICTED thành INTERNAL.

**Câu 5:** vendor debug nên có **mã lỗi, trace metadata đã giảm dữ liệu, test synthetic và công cụ hạn quyền**; nếu cần raw asset trong ngoại lệ được duyệt, dùng case scope, step-up, TTL, audit, review và xử lý bản sao. Không cấp service account có quyền list/read all.

**Câu 6:** khi assignment/phòng ban thay, phát tín hiệu thu hồi và cập nhật IAM/relationship, invalidate cache, hạn token, kiểm tra phiên và những job đang chạy. Không hứa thu hồi byte đã download; dùng thiết bị quản lý và điều kiện người nhận khi cần.

**Câu 7:** read_own_payslip cần actor đã xác thực, quan hệ employee record đúng, tài liệu đúng kỳ, hành động read (khác bulk export), label/category, policy có hiệu lực và các nghĩa vụ kênh. Preview health document yêu cầu owner/authorized clinician hoặc reviewer đúng mục đích theo quy trình, record relationship, REDACTED_PREVIEW nếu được duyệt, nhãn RESTRICTED có hiệu lực, bước xác thực phù hợp và DENY nếu thiếu.

**Câu 8:** test tenant khác; cùng role khác phòng ban; clearance đúng nhưng category sai; label tự khai; model/tool yêu cầu SQL rộng; RAG trả snippet RESTRICTED; hạ nhãn trái phép; token vendor hết hạn; export nhiều request nhỏ; URL bị chuyển tiếp; cache sau revoke; object storage bypass; log lộ token; restore ACL cũ; test data production. Đo policy coverage, label freshness, unauthorized access test pass, sensitive field exposure, revocation latency, review time và tỷ lệ task hợp lệ hoàn thành.

## 29. Những sai lầm thường gặp

| Hiểu lầm | Vì sao nguy hiểm | Cách sửa |
| --- | --- | --- |
| “User clearance đủ cao thì đọc được mọi thứ.” | Không xét nhiệm vụ, tenant và purpose | Relationship, scope và category checks |
| “Nhãn INTERNAL nghĩa là ai đăng nhập cũng được tải.” | Nhãn không phải permission | Role/action/record/recipient policy |
| “Label do client đặt cũng dùng được.” | Dễ spoof/hạ nhãn | Trusted catalog và provenance |
| “RBAC support-agent là đủ.” | Role có thể đọc toàn bộ ticket | Object-level và assignment authorization |
| “Chặn nút Download là đã bảo vệ.” | API/storage vẫn phát file | Backend/PEP, signed link được kiểm soát |
| “Masked UI nghĩa là API không trả PII.” | Raw field vẫn đến client | Server-side projection và redaction |
| “Tất cả CONFIDENTIAL có cùng rule.” | Category và purpose khác nhau | Compartment/category, recipient rules |
| “Kết quả scanner sạch là PUBLIC.” | False negative và hidden content | Human review/declassification |
| “Một lần ALLOW dùng cho cả phiên mãi mãi.” | Role/label/assignment đổi | Version-aware checks, revoke/invalidation |
| “Cache theo asset ID là đủ.” | Có thể trả dữ liệu của reviewer cho user khác | Cache theo principal/scope hoặc no-store |
| “Broker ACL đảm bảo record authorization.” | Consumer vẫn thấy nhiều record/field | Purpose-specific event, consumer scope |
| “RAG chỉ cần ẩn citation cuối.” | Chunk đã vào model | ACL trước context |
| “Embedding tự động vô danh.” | Vector + metadata có khả năng liên kết | Label/ACL/retention theo nguồn và rủi ro |
| “Nhãn RESTRICTED phải giữ ít ngày hơn.” | Retention theo purpose và nghĩa vụ | Lịch giữ theo record class |
| “Đã xóa nguồn thì file export cũng mất.” | Cache/partner/backup còn bản sao | Lifecycle và deletion propagation |
| “Admin debug phải có read all.” | Tạo privilege quá rộng | Metadata, synthetic và break-glass hẹp |
| “Đủ DENY là thành công.” | Chặn cả công việc hợp lệ | Positive tests và usability monitoring |

## 30. Checklist triển khai Classification-aware authorization

- [ ] Inventory đầy đủ asset, owner, label/category, purpose, tenant, record và downstream.
- [ ] Có taxonomy phân loại **được duyệt** và source of record cho effective label.
- [ ] Không coi label, clearance hoặc role là quyền độc lập đủ để truy cập dữ liệu.
- [ ] Subject identity, session và service account được xác thực từ nguồn đáng tin.
- [ ] Có rule theo **action**: view, search, preview, download, export, share, update, delete, AI retrieve.
- [ ] Có scope theo **tenant, object, field, compartment, assignment và mục đích**.
- [ ] Client không được tự khai label/role/tenant/purpose để mở quyền.
- [ ] Category tags nhạy cảm có deny/obligation riêng khi cần.
- [ ] PEP chặn ở backend/data access/storage; mọi endpoint phụ và admin path đều được rà soát.
- [ ] PDP có policy ID/version, deny precedence và xử lý UNKNOWN/INDETERMINATE an toàn.
- [ ] PIP/IAM/catalog/assignment có owner, provenance, freshness và kiểm tra tính toàn vẹn.
- [ ] ALLOW có nghĩa vụ được PEP thực thi thật: fields, channel, MFA, audit, TTL, recipient.
- [ ] Query/serialization chỉ trả record và field đã được duyệt, không full entity.
- [ ] List/search/HEAD/metadata không lộ tài sản ngoài quyền.
- [ ] PDF, DOCX, XLSX, ảnh, audio và derived preview có kiểm tra nội dung/metadata khi share.
- [ ] Download-original, bulk export, share link và offline copy có quyền riêng.
- [ ] Signed URL/CDN/cache được kiểm soát và test giới hạn thu hồi.
- [ ] Event/message/headers/key/queue/DLQ có label, purpose, field allowlist và quyền consumer.
- [ ] RAG chặn tài liệu/chunk ngoài quyền **trước khi vào model**.
- [ ] Tool AI kiểm tra user delegation, service identity, action và scope mỗi lần gọi.
- [ ] Embedding, AI summary, index và result cache có label, ACL và retention.
- [ ] Nâng nhãn/hạ nhãn có authority, version, review, invalidation và kiểm chứng downstream.
- [ ] Revocation của role/assignment xử lý session, token, cache và async job phù hợp.
- [ ] Break-glass có phạm vi hẹp, TTL, lý do, approval/hậu kiểm và audit.
- [ ] Audit chỉ ghi metadata đủ điều tra, không raw payload/token/signed URL.
- [ ] Retention và deletion theo record class/purpose; label không tự quyết định số ngày.
- [ ] Backup/restore áp lại ACL, label và các trạng thái xóa/thu hồi hiện hành.
- [ ] Test/staging ưu tiên synthetic data; ngoại lệ copy production được duyệt và bảo vệ.
- [ ] Negative tests bao phủ BOLA/IDOR, cross-tenant, field leak, stale label, RAG và cache.
- [ ] Positive tests chứng minh người hợp lệ hoàn thành nhiệm vụ đúng phạm vi.
- [ ] Có metric policy coverage, propagation latency, false deny, exposure và audit quality.
- [ ] Mọi thay đổi role, category, provider, purpose, recipient, tool, retention và schema đều được review.

**Ghi nhớ:** **Classification-aware authorization không phải “nhãn thấp hơn clearance thì cho xem”**. Đó là quyết định **có điều kiện và có thể kiểm chứng**: người hoặc dịch vụ nào, hành động gì, trên phiên bản tài sản nào, nhãn và category nào, trong tenant/record/field scope nào, vì mục đích nào và qua kênh/người nhận nào. Nhãn giúp lựa chọn **mức bảo vệ**, còn authorization phải thực thi **need-to-know, least privilege, purpose và quan hệ nghiệp vụ** trên mọi đường API, file, message, search, AI, log và bản dẫn xuất. Quyền thay đổi phải được lan truyền, bản sao phải được quản lý tới hết vòng đời, và các quyết định ALLOW/DENY phải có kiểm thử cùng bằng chứng thực tế.

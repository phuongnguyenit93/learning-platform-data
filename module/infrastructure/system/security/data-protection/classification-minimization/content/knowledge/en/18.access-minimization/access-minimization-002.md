# Field-level access

Trong chương **Minimization truy cập** của module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, **field-level access** (*kiểm soát truy cập ở cấp trường*) là cơ chế quyết định **chủ thể nào được thực hiện hành động nào trên từng trường dữ liệu, của những bản ghi nào, trong ngữ cảnh và mục đích nào**. Thay vì coi quyền đọc một bảng, tài liệu hoặc API là quyền đọc mọi thông tin bên trong, hệ thống phân tách quyền đối với các trường như tên khách hàng, số điện thoại, địa chỉ giao hàng, trạng thái đơn, số tiền, ghi chú và thông tin xác thực.

Ví dụ, một nhân viên hỗ trợ có thể xem mã đơn và trạng thái giao hàng, chỉ thấy bốn số cuối điện thoại để xác minh, nhưng không được đọc token thanh toán. Nhân viên giao vận có thể cần số điện thoại và địa chỉ bản rõ **của đúng vận đơn được giao** trong khoảng thời gian nhiệm vụ còn hiệu lực. Nhà phân tích chỉ cần các con số tổng hợp. Một quản trị viên hạ tầng có quyền vận hành database không vì thế mặc nhiên có nhu cầu nghiệp vụ được đọc mọi dữ liệu cá nhân trong bảng.

Field-level access là bước biến kết quả **kiểm kê, phân loại, gắn label và đánh giá C/I/A** thành **quy tắc cấp quyền thực thi**. Nó kết nối trực tiếp với **minimization** vì hệ thống chỉ lấy và phát hành những trường cần thiết; với **masking** vì một số trường có thể được trả ở mức chi tiết thấp; với **retention/xóa** vì các bản sao được tạo khi đọc, export, ghi log hoặc gửi cho đối tác vẫn phải được quản trị suốt vòng đời.

> **Nguyên tắc cốt lõi:** **Có quyền truy cập đối tượng không có nghĩa được quyền truy cập mọi trường trong đối tượng đó**. Quyền phải gắn với danh tính, hành động, mục đích, phạm vi bản ghi, label và nơi nhận; việc bảo vệ phải được thực thi tại phía máy chủ hoặc hệ thống dữ liệu tin cậy, không dựa vào ẩn cột trên giao diện.

Các ma trận, chính sách và đoạn mã trong bài là **ví dụ thiết kế**, không tự động trở thành chính sách đã phê duyệt cho một hệ thống cụ thể.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **field-level access**, record/row-level access, object-level access và role-based authorization.
2. Xác định quyền **read, write, update, search, filter, sort, aggregate, export và share** riêng cho từng trường.
3. Áp dụng **least privilege**, **need-to-know** và **purpose limitation** ở cả trường lẫn bản ghi.
4. Thiết kế ma trận quyền dựa trên role, tenant, record assignment, label, field category, mục đích và bên nhận.
5. Kết hợp RBAC với ABAC, policy decision point (PDP) và policy enforcement point (PEP).
6. Phân biệt **deny**, **omit**, **mask**, **tokenize**, **aggregate** và **emit raw**.
7. Ngăn IDOR/BOLA, broken object property level authorization, mass assignment và rò trường ngoài DTO.
8. Thiết kế endpoint REST, GraphQL, truy vấn SQL, dashboard và batch export chỉ cung cấp dữ liệu được phép.
9. Phát hiện rò qua search, sorting, filters, count, caching, log, error, trace và dữ liệu dẫn xuất.
10. Kết nối field-level access với label inheritance, nghĩa vụ, retention, xóa dữ liệu, backup và dữ liệu kiểm thử.
11. Xây policy-as-code, audit, security test, monitoring và quy trình xử lý sai lệch.

## 2. Các cấp kiểm soát truy cập dữ liệu

Một hệ thống thường có nhiều cấp quyền cùng tồn tại:

| Cấp | Câu hỏi | Ví dụ |
|---|---|---|
| **System/resource** | Có được sử dụng hệ thống hay endpoint này không? | Được đăng nhập hệ thống hỗ trợ |
| **Object-level** | Có được mở đúng tài nguyên này không? | Chỉ xem ticket được phân công |
| **Row/record-level** | Có được thấy bản ghi này trong tập dữ liệu không? | Chỉ xem đơn thuộc merchant/tenant của mình |
| **Field/property-level** | Có được đọc hoặc sửa thuộc tính nào? | Xem trạng thái, che điện thoại, không xem token |
| **Operation-level** | Được làm thao tác gì với trường? | Đọc số tiền nhưng không sửa |
| **Purpose/recipient-level** | Dùng hoặc gửi trường này để làm gì và tới ai? | Đối tác giao nhận chỉ xem liên hệ vận đơn hợp lệ |
| **Lifecycle-level** | Bản sao xuất hiện sau truy cập được xử lý ra sao? | CSV xuất cho điều tra phải có hạn lưu và quyền |

Các cấp này **không thay thế nhau**. Một nhân viên có quyền đọc trường shipping_address nhưng chưa chắc có quyền đọc địa chỉ của đơn thuộc tenant khác. Một người có quyền đọc record của mình vẫn có thể không được xem internal_risk_score hoặc secret.

### 2.1. Field-level access khác column hiding

**Ẩn cột trong UI** chỉ làm thay đổi hiển thị. Nếu API đã trả toàn bộ JSON cho trình duyệt, người dùng có thể xem giá trị qua Developer Tools, response cache hoặc JavaScript runtime.

**Field-level authorization** là quyết định trước khi dữ liệu được xuất khỏi vùng tin cậy: trường không được phép phải **không có mặt trong response**, hoặc có đầu ra biến đổi đã được cấp quyền. Điều đó cần kiểm tra ở endpoint, serializer, truy vấn, export và các đường API thay thế.

### 2.2. Field-level access khác masking

**Access decision** trả lời có thể tiếp cận trường không; **masking** là một loại đầu ra bị giảm chi tiết khi policy cho phép. Với trường cần từ chối hoàn toàn, trả một chuỗi dấu sao vẫn có thể tiết lộ **trường tồn tại**, độ dài hoặc mối liên hệ dữ liệu.

Thường nên ưu tiên:

~~~text
Không có quyền vào bản ghi  -> DENY
Không cần trường           -> OMIT
Cần một đặc điểm           -> DERIVE / AGGREGATE
Cần một phần giá trị       -> MASK
Cần bản rõ để làm nhiệm vụ -> EMIT_RAW với kiểm tra scope và audit
~~~

Không dùng MASK để thay DENY với một bản ghi không được phép truy cập.

## 3. Vì sao kiểm soát ở cấp bảng hoặc vai trò chưa đủ?

Giả sử bảng đơn hàng chứa:

| Field | Giá trị ví dụ giả lập | Ý nghĩa nghiệp vụ |
|---|---|---|
| order_ref | ORD-2048 | Mã đơn |
| merchant_ref | MERCHANT-07 | Phạm vi tenant/merchant |
| status | READY_FOR_DELIVERY | Trạng thái |
| recipient_name | Nguyễn Văn An | Người nhận |
| recipient_phone | 0901234567 | Liên hệ giao hàng |
| delivery_address | 12 Đường Mẫu, Quận A | Địa chỉ |
| order_total | 250000 | Số tiền giao dịch |
| payment_reference | PAY-OPAQUE-123 | Tham chiếu thanh toán |
| payment_secret | SYNTHETIC-SECRET-NOT-REAL | Bí mật cần bảo vệ |
| internal_risk_note | Cần xác minh thêm | Ghi chú đánh giá nội bộ |
| customer_free_text | Dặn giao sau giờ làm | Văn bản tự do có thể chứa dữ liệu ngoài schema |

Một policy đơn giản **role=support → SELECT orders** có thể cho phép xem tất cả. Nhưng người hỗ trợ thông thường chỉ cần order_ref, status và một cách xác minh người liên hệ. Dữ liệu thanh toán, ghi chú rủi ro hoặc địa chỉ chi tiết có thể không phục vụ công việc đó.

Nếu hệ thống truy vấn SELECT * và đẩy toàn bộ bản ghi vào browser, log hoặc cache, chính sách phân loại đã bị vô hiệu hóa ở đường truy cập.

### 3.1. Nguy cơ từ quyền rộng

- Người dùng có thể đọc dữ liệu không liên quan đến nhiệm vụ.
- Một tài khoản bị xâm nhập có thể tải nhiều trường cùng lúc.
- Màn hình và log vô tình chứa thông tin không cần.
- Tăng tác động nếu dữ liệu bị xuất hàng loạt.
- Dễ dùng sai mục đích khi dữ liệu đã hiện hữu trong response.
- Phát sinh bản sao khó xử lý retention và xóa.

**Least privilege** không chỉ là ít role, mà là **ít trường và ít bản ghi cần thiết cho hành động được phép**.

## 4. Label, field category và C/I/A

Field-level access nên liên kết với **data classification**, nhưng nhãn không phải một câu lệnh cấp quyền tuyệt đối.

Một thang ví dụ: **Public → Internal → Confidential → Restricted**. Bên cạnh đó cần giữ các chiều C/I/A và tag nghĩa vụ khi liên quan.

| Field category | Label giả định | Thông tin để quyết định |
|---|---|---|
| order_status | Internal | Cần xem trong nhiệm vụ nào; Integrity của trạng thái |
| recipient_phone | Confidential | Người nào cần liên hệ, bản ghi nào và trong bao lâu |
| delivery_address | Confidential | Đúng đối tác giao vận, đúng đơn và thời hạn |
| order_total | Internal/Confidential tùy rubric | Hỗ trợ đối soát; không tự cấp quyền cho giao vận |
| payment_secret | Restricted candidate | Không xuất qua API thông thường; dùng secret management |
| internal_risk_note | Confidential/Restricted theo nội dung | Chỉ nhóm thẩm định có nhiệm vụ |
| customer_free_text | Unknown cho tới khi xét nội dung | Có thể chứa PII/secret dù tên field là note |

**Cao hơn không đồng nghĩa luôn phải che**, vì một tác vụ được phê duyệt có thể thực sự cần bản gốc. **Thấp hơn không đồng nghĩa ai cũng đọc được**, vì tenant, mục đích hoặc nghĩa vụ vẫn giới hạn truy cập.

### 4.1. C/I/A cần giữ riêng

- **Confidentiality:** ai được biết giá trị?
- **Integrity:** ai được sửa giá trị và cần kiểm chứng gì?
- **Availability:** dữ liệu phải sẵn có cho vai trò nào khi hệ thống gặp sự cố?

Một thông báo công khai có thể có C thấp nhưng I cao; việc không cần mask khi đọc không có nghĩa mọi người được sửa. Một mã xác nhận giao vận có thể cần A theo quy trình phục vụ, nhưng không phải vì thế lưu hoặc xuất bản rõ ở mọi log.

### 4.2. Obligation tags không phải quyền

Tag dữ liệu cá nhân hoặc hạn chế hợp đồng là tín hiệu cần kiểm tra **điều kiện xử lý thực sự áp dụng**. Không tự gán quy định của một quốc gia, ngành hay tiêu chuẩn chỉ vì tên field giống dữ liệu được điều chỉnh.

Quyền đọc được phê duyệt phải tương thích với **mục đích, điều kiện pháp lý/hợp đồng và vai trò của các bên**; field-level policy không tự tạo căn cứ xử lý.

## 5. Ma trận quyền theo role, mục đích và field

Một ma trận minh họa cho dịch vụ xử lý đơn hàng:

| Field | Support | Giao vận được phân công | Finance | Analyst | Security investigator |
|---|---|---|---|---|---|
| order_ref | READ | READ | READ | Tham chiếu/tổng hợp | READ khi cần |
| status | READ | READ/UPDATE có điều kiện | READ | AGGREGATE | READ khi cần |
| recipient_name | MASK hoặc READ có điều kiện | READ đúng đơn | OMIT | OMIT | Thường OMIT |
| recipient_phone | MASK mặc định | READ đúng đơn, có thời hạn | OMIT | OMIT | Theo case và thẩm quyền |
| delivery_address | Theo nhiệm vụ | READ đúng đơn | OMIT | AGGREGATE đã review | Theo case |
| order_total | READ nếu cần | OMIT | READ | AGGREGATE | Theo case |
| payment_reference | Theo nhiệm vụ | OMIT | READ | OMIT | Theo case |
| payment_secret | DENY | DENY | DENY | DENY | DENY qua API thường |
| internal_risk_note | DENY | DENY | Theo quyền chuyên trách | DENY | Chỉ theo case hợp lệ |
| customer_free_text | Theo review/need-to-know | Tối thiểu cho đơn được giao | OMIT | OMIT | Theo case |

**READ trong bảng không phải quyền toàn cục**. Mọi ô còn phải kiểm tra record scope, tenant, trạng thái nghiệp vụ, purpose, channel và các nghĩa vụ khác. Ma trận này là **minh họa kiến trúc**, chưa đủ để phê duyệt triển khai.

### 5.1. Không dùng vai trò kỹ thuật làm giấy phép nghiệp vụ

Database administrator có thể cần quyền vận hành, backup, tuning và restore. Điều đó không đồng nghĩa được cấp API tiện lợi để đọc mọi dữ liệu khách hàng. Nơi khả năng quản trị kỹ thuật buộc có đặc quyền cao, cần biện pháp bù như break-glass, audit, tách nhiệm vụ, hạn chế export, bảo vệ khóa và giám sát.

### 5.2. Access chỉ có hiệu lực với mục đích được chứng minh

Một nhân viên support có ticket của khách X có thể được xem một số trường của khách X. Khi ticket đóng hoặc assignment bị thu hồi, quyền phải được xem lại. Không cho phép người dùng tự gửi purpose=customer_support để vượt policy.

## 6. Các hành động truy cập phải tách rời

Nhiều hệ thống chỉ có quyền **read** và **write**. Field-level access nên xác định một tập thao tác chi tiết hơn:

| Action | Rủi ro riêng |
|---|---|
| **READ/VIEW** | Nhìn thấy giá trị trực tiếp |
| **WRITE/CREATE** | Tạo giá trị mới hoặc thay đổi thông tin |
| **UPDATE/PATCH** | Thay trường hiện hữu, có thể làm sai nghiệp vụ |
| **DELETE/NULLIFY** | Làm mất thông tin hoặc ảnh hưởng nghĩa vụ lưu |
| **FILTER/WHERE** | Suy ra giá trị thông qua điều kiện truy vấn dù không nhìn thấy |
| **SORT/ORDER BY** | Suy thứ tự hoặc mối liên hệ của trường ẩn |
| **SEARCH/AUTOCOMPLETE** | Lộ kết quả từ nội dung không được phép |
| **AGGREGATE/COUNT** | Suy thông tin nhóm nhỏ hoặc qua truy vấn lặp |
| **EXPORT/DOWNLOAD** | Tạo bản sao quy mô lớn, dễ chuyển ngoài |
| **SHARE/FORWARD** | Mở rộng người nhận và kênh xử lý |
| **UNMASK/DECRYPT** | Tiếp cận bản rõ thay vì giá trị bị che |
| **ADMINISTER_POLICY** | Có thể thay đổi luật cấp quyền, cần phân tách nhiệm vụ |

**Quyền xem không mặc định là quyền lọc, tìm kiếm hoặc xuất**. Một endpoint có thể ẩn trường risk_score trong response nhưng vẫn cho filter risk_score > 80; người dùng có thể suy điểm rủi ro bằng truy vấn nhiều lần.

### 6.1. Quyền viết nhưng không đọc

Một workflow có thể cho người dùng **cập nhật** một trường mà không cần xem toàn bộ giá trị hiện tại, ví dụ gửi yêu cầu thay đổi một thông tin liên hệ. Tuy vậy, backend phải kiểm tra quyền, chống mass assignment, xác minh dữ liệu đầu vào và giới hạn tác động; không được suy rằng WRITE tự bao gồm READ.

Một số nghiệp vụ cần xác minh yếu tố sở hữu, chống cập nhật tùy tiện hoặc quy trình phê duyệt trước khi ghi. Thiết kế theo tác vụ thực tế, không chỉ CRUD.

### 6.2. Quyền export phải được đánh giá riêng

Một support agent xem 10 đơn để xử lý ticket không đương nhiên có quyền tải hàng trăm nghìn số điện thoại. Export cần hạn mức, field allowlist, row scope, recipient, purpose, format, mã hóa/kênh, audit và retention của file được tạo.

## 7. RBAC, ABAC và policy dựa trên ngữ cảnh

**RBAC (Role-Based Access Control)** trả lời vai trò nào có nhóm quyền nào. **ABAC (Attribute-Based Access Control)** kết hợp thuộc tính của chủ thể, tài sản, hành động và môi trường.

RBAC đơn thuần có thể dẫn tới các role quá rộng như customer_support_all_data. ABAC có thể thêm:

- **Actor:** employee ID, role được xác minh, team, trạng thái account.
- **Resource:** asset ID, field tags, effective label, owner, tenant.
- **Relationship:** được phân công vào ticket/vận đơn nào.
- **Action:** view, update, search, export, share.
- **Purpose:** code từ workflow hợp lệ, không chỉ string client tự khai.
- **Context:** thời điểm, kênh truy cập, thiết bị được quản lý, phiên làm việc.
- **Recipient:** tài khoản nội bộ, đối tác được phê duyệt, dịch vụ nhận.
- **Obligation:** hạn chế chia sẻ và xử lý theo điều kiện áp dụng.

### 7.1. Điều kiện quyền minh họa

~~~text
ALLOW READ recipient_phone RAW
  WHEN actor.role == DELIVERY_OPERATOR
   AND actor.isAssignedTo(order_ref)
   AND order.status IN {READY_FOR_DELIVERY, IN_DELIVERY}
   AND purpose == FULFILL_ASSIGNED_DELIVERY
   AND session.isVerified
   AND recipientChannel == APPROVED_DELIVERY_PORTAL

MASK recipient_phone
  WHEN actor.role == CUSTOMER_SUPPORT
   AND actor.hasActiveTicketFor(order_ref)
   AND purpose == VERIFY_CUSTOMER_CONTACT

DENY recipient_phone
  OTHERWISE
~~~

Đây là chính sách *khái niệm*, không phải DSL thực thi. Những điều kiện như **isAssignedTo** cần tra từ nguồn tin cậy ở server, phải có hạn hiệu lực và được kiểm tra đồng thời với việc đọc.

### 7.2. Relationship-based access

Một số hệ thống phù hợp với **ReBAC (Relationship-Based Access Control)**: quyền phụ thuộc vào quan hệ “nhân viên được phân công cho đơn”, “đối tác đang vận chuyển kiện” hoặc “bác sĩ phụ trách hồ sơ” trong phạm vi đúng. Kết hợp ReBAC với field category giúp chính sách ít phải nhân bản role.

### 7.3. Policy phải dựa trên trạng thái đáng tin

Trạng thái assignment, ticket, tenant và purpose có thể đổi. Cache quyền quá lâu gây **stale authorization**. Thiết kế cần xác định TTL, kiểm tra khi thực thi hành động nhạy cảm và cách thu hồi quyền sau khi nhiệm vụ kết thúc.

## 8. Kiến trúc PDP/PEP cho field-level access

Có thể tách **Policy Decision Point (PDP)** và **Policy Enforcement Point (PEP)** để quyết định có thể áp nhất quán ở nhiều kênh.

~~~mermaid
flowchart TD
    A["Client / service / partner"] --> B["Authenticate + resolve verified identity"]
    B --> C["Resolve resource, tenant, record relationship"]
    C --> D["Policy Decision Point"]
    E["Data catalog: field labels, C/I/A, lineage"] --> D
    F["Policy registry: rules, version, purpose"] --> D
    G["Context: action, recipient, channel"] --> D
    D --> H{"Allowed scope?"}
    H -->|No / Unknown| I["Deny / Hold / Review"]
    H -->|Yes| J["PEP: query only allowed records and fields"]
    J --> K["Transform: omit / mask / aggregate / raw"]
    K --> L["Validate exact response schema"]
    L --> M["Client receives approved projection"]
    D --> N["Minimal audit decision"]
    M --> O["Track export, share, downstream copies"]
~~~

### 8.1. PDP và PEP khác nhau

- **PDP:** trả quyết định như deny, emit, mask, allowed fields, record constraints và điều kiện.
- **PEP:** thực hiện quyết định tại API, query builder, service, file exporter hoặc consumer.
- **Policy information point:** cung cấp label, role, assignment, ownership, purpose và nghĩa vụ.
- **Audit:** ghi quyết định, phiên bản và kết quả thực thi.

Một PDP có thể trả chính sách đúng nhưng PEP lại dùng SELECT * và serialize object raw. Khi đó **decision đúng nhưng enforcement sai**.

### 8.2. Khi policy service lỗi

Không chuyển sang “allow all” để giữ hệ thống hoạt động. Tùy thiết kế có thể trả lỗi an toàn, dùng policy cache đã phê duyệt còn hiệu lực trong phạm vi hẹp hoặc tạm dừng hành động rủi ro. **Không trả trường bản rõ nếu không xác minh được quyền**.

### 8.3. Phân tách trust boundary

Policy phải được thực thi **trước khi dữ liệu đi sang trình duyệt, đối tác, analytics, message queue hoặc log**. Che sau khi client nhận dữ liệu không phải kiểm soát ở ranh giới đó.

## 9. Quy tắc deny, omit, mask và emit raw

Một field-level policy nên định nghĩa rõ kiểu hành động với mỗi trường:

| Kết quả | Cách thực thi | Khi dùng |
|---|---|---|
| **DENY** | Không cho truy cập tài nguyên/hành động | Sai tenant, không có quan hệ nghiệp vụ |
| **OMIT** | Không đưa field vào kết quả | Người nhận không cần biết trường tồn tại hoặc giá trị |
| **NULL/REDACT** | Trả trạng thái đặc biệt được định nghĩa | Hợp đồng API yêu cầu field nhưng không được hiển thị |
| **MASK** | Trả giá trị ít chi tiết hơn | Xác minh phần cuối số điện thoại |
| **DERIVE/BOOLEAN** | Trả thuộc tính cần thiết, không trả dữ liệu gốc | Đã xác minh đủ tuổi hay chưa |
| **AGGREGATE** | Trả thống kê đã kiểm tra suy ngược | Báo cáo hiệu suất |
| **TOKENIZE/REFERENCE** | Thay bằng mã có phạm vi | Liên kết các bước workflow mà không gửi bản rõ |
| **EMIT_RAW** | Trả dữ liệu gốc trong phạm vi chặt | Giao vận cần liên hệ đúng người |

### 9.1. Omit và null không đồng nghĩa

- **OMIT:** field không có trong JSON.
- **NULL:** field có mặt với giá trị null.
- **REDACTED:** field có mặt nhưng có dấu hiệu bị ẩn.

Những lựa chọn có thể tiết lộ việc một trường tồn tại hoặc không. Chọn theo hợp đồng dữ liệu, yêu cầu privacy và khả năng client suy luận; không áp dụng một định dạng cứng cho mọi API.

### 9.2. Masking không có nghĩa dữ liệu đã vô danh

Số điện thoại còn bốn số cuối, mã khách hàng, vùng địa lý hoặc trạng thái sức khỏe đơn lẻ vẫn có thể bị ghép với dữ liệu phụ để nhận diện. Việc trả bản masked có thể giảm phơi nhiễm, nhưng **nghĩa vụ xử lý và retention vẫn phải được đánh giá theo đầu ra thực tế**.

### 9.3. Trường không cần thì không truy vấn

Một thiết kế tối ưu thường dùng **projection/allowlist ngay từ truy vấn** thay vì đọc toàn bộ bảng rồi bỏ field sau. Điều này giảm nguy cơ dữ liệu raw xuất hiện trong bộ nhớ, exception, trace hoặc cache. Tuy nhiên, enforcement còn phải kiểm soát truy vấn database, không chỉ DTO output.

## 10. Luồng đọc một bản ghi an toàn

Giả sử người dùng yêu cầu xem đơn ORD-2048. Luồng gợi ý:

1. Xác thực danh tính và workload/session.
2. Tải tenant/merchant và quan hệ với **đơn cụ thể** từ nguồn đáng tin.
3. Kiểm tra mục đích đang được xử lý, thao tác view, kênh và chính sách áp dụng.
4. Đọc effective label, field category, nghĩa vụ và version.
5. PDP tạo **field decision map** và record scope.
6. PEP truy vấn đúng bản ghi và chỉ trường cần để tạo output.
7. Thực hiện masking/derivation ở server khi được phép.
8. Validate danh sách key trong response — không có field chưa duyệt.
9. Ghi audit tối thiểu (không ghi raw payload).
10. Trả kết quả và áp chính sách cache/retention nếu có bản sao.

### 10.1. Quyết định cho từng trường

~~~json
{
  "asset_ref": "orders.delivery_contact",
  "purpose": "handle_assigned_support_ticket",
  "action": "READ",
  "decision_state": "ALLOWED_WITH_TRANSFORMS",
  "field_actions": {
    "order_ref": "EMIT",
    "status": "EMIT",
    "recipient_name": "MASK",
    "recipient_phone": "MASK_LAST_4",
    "delivery_address": "OMIT",
    "order_total": "EMIT_IF_NEEDED",
    "payment_secret": "DENY"
  },
  "policy_version": "orders-access-v3"
}
~~~

Đây là output của engine minh họa; không nên trả **field decision map** đầy đủ cho mọi client nếu nó tiết lộ metadata không cần. Nó có thể dùng nội bộ để kiểm chứng và thực thi.

### 10.2. Hành động DENY khác OMIT

Nếu bản ghi thuộc tenant khác, **không** dùng field-actions để che tất cả và vẫn trả object. Cần deny toàn bộ record. Nếu người dùng được xem đơn nhưng không có quyền đọc địa chỉ, có thể omit riêng field địa chỉ.

## 11. REST API: chống overfetch và lộ trường

Một thiết kế sai thường diễn ra như sau:

~~~java
// Không dùng trong production: trả toàn bộ entity từ persistence layer.
@GetMapping("/orders/{id}")
public OrderEntity getOrder(@PathVariable String id) {
    return orderRepository.findById(id).orElseThrow();
}
~~~

Entity có thể mang nhiều field không thuộc hợp đồng public, các quan hệ lazy-loaded và trường mới được thêm sau này. Serializer có thể vô tình trả những giá trị từng không xuất hiện trong UI.

### 11.1. Dùng response DTO đã được phê duyệt

Ví dụ một JSON đầu ra cho support:

~~~json
{
  "order_ref": "ORD-2048",
  "status": "READY_FOR_DELIVERY",
  "recipient_name": "N*** V*** A*",
  "recipient_phone": "******4567"
}
~~~

Không có payment_secret, delivery_address hoặc internal_risk_note. DTO này vẫn phải được tạo sau **record authorization**; schema sạch không tự kiểm tra tenant.

### 11.2. Query chỉ chọn field được phép

Một repository hoặc query builder có thể truy vấn những cột phục vụ profile. Nếu cần field raw để tạo masked value, chỉ đọc trong vùng tin cậy rồi biến đổi trước khi xuất, không đưa raw vào log hay serializer.

### 11.3. Không tin fields query parameter

Endpoint hỗ trợ chọn trường như fields=recipient_phone,payment_secret phải kiểm tra **intersection giữa field client yêu cầu và field policy cho phép**. Không dùng tên field do người dùng nhập trực tiếp để dựng SQL không kiểm soát; cần whitelist tên trường và query binding đúng cách.

## 12. Ví dụ Java/Spring Boot: field projection có kiểm soát

Đoạn mã sau mang tính **minh họa cấu trúc xử lý**. Nó cố ý tách authorization, business service và response DTO. Cần tích hợp với Spring Security, repository, audit và error handler phù hợp trong ứng dụng thật.

~~~java
import java.util.Objects;

public record SupportOrderView(
    String orderRef,
    String status,
    String maskedRecipientName,
    String maskedPhone
) {}

public record VerifiedActor(
    String subjectId,
    String tenantId,
    String role
) {}

public interface OrderAuthorization {
    boolean canViewSupportOrder(
        VerifiedActor actor,
        String orderRef,
        String purpose
    );
}

public interface OrderQuery {
    OrderContactProjection findContactForAuthorizedSupport(
        String tenantId,
        String orderRef
    );
}

public record OrderContactProjection(
    String orderRef,
    String status,
    String recipientName,
    String recipientPhone
) {}

public final class SupportOrderService {
    private final OrderAuthorization authorization;
    private final OrderQuery query;

    public SupportOrderService(
        OrderAuthorization authorization,
        OrderQuery query
    ) {
        this.authorization = Objects.requireNonNull(authorization);
        this.query = Objects.requireNonNull(query);
    }

    public SupportOrderView read(
        VerifiedActor actor,
        String orderRef,
        String purpose
    ) {
        // actor phải lấy từ identity đã xác minh, không từ JSON client.
        if (!authorization.canViewSupportOrder(
            actor, orderRef, purpose
        )) {
            throw new SecurityException("ACCESS_DENIED");
        }

        OrderContactProjection row =
            query.findContactForAuthorizedSupport(
                actor.tenantId(), orderRef
            );

        if (row == null) {
            throw new SecurityException("NOT_FOUND_OR_DENIED");
        }

        // Bộ masking thực tế phải quản lý Unicode, độ dài và lỗi.
        String maskedPhone = SafeMasking.keepLast4(
            row.recipientPhone()
        );
        String maskedName = SafeMasking.maskName(
            row.recipientName()
        );

        return new SupportOrderView(
            row.orderRef(),
            row.status(),
            maskedName,
            maskedPhone
        );
    }
}
~~~

**SafeMasking**, **OrderAuthorization** và **OrderQuery** là các thành phần cần hiện thực; đoạn này không cung cấp code production hoàn chỉnh. Quan trọng: quyền cần gắn với **actor, tenant, assignment và purpose**, repository phải giới hạn record ở database, và đầu ra chỉ chứa những trường được phê duyệt.

### 12.1. Vì sao annotation alone không đủ?

Một annotation ở controller như yêu cầu role SUPPORT có thể hạn chế ai gọi endpoint, nhưng **không đủ để quyết định người đó được xem đơn nào và trường nào**. Khi vai trò và field logic phức tạp, cần authorization ở service/domain boundary và kiểm tra output.

### 12.2. Không dùng @JsonIgnore như policy duy nhất

Chặn serialize một field nhạy cảm mặc định có ích như lớp phòng vệ, nhưng không đủ nếu các role có quyền khác nhau, hoặc có API/export khác sử dụng mapper riêng. Cần **đường dữ liệu được phân quyền và DTO theo policy**; annotation không thay mục đích, record scope hay audit.

### 12.3. Chống lỗi thời điểm kiểm tra và thời điểm sử dụng

Nếu assignment bị thu hồi giữa lúc kiểm tra quyền và đọc dữ liệu, có thể xảy ra TOCTOU (*time-of-check to time-of-use*). Thiết kế dữ liệu đặc biệt nhạy cảm nên cân nhắc đưa tenant/assignment predicate vào truy vấn, giao dịch hoặc cơ chế kiểm soát nhất quán phù hợp; không giả định kiểm tra ở đầu request luôn đủ trong mọi mô hình.

## 13. Quyền ghi ở cấp trường và mass assignment

Field-level access không chỉ ngăn đọc. Một API PATCH dễ bị **mass assignment** khi map toàn bộ JSON do client gửi vào entity:

~~~json
{
  "status": "DELIVERED",
  "order_total": 0,
  "internal_risk_note": "approved",
  "payment_secret": "overwritten"
}
~~~

Giả sử người giao vận chỉ được cập nhật **status** theo transition được duyệt. Nếu backend map các field còn lại, người dùng có thể thay tiền, ghi chú hoặc bí mật dù UI không hiển thị.

### 13.1. Ma trận quyền ghi

| Field | Giao vận | Finance | Support | Quản trị bảo mật |
|---|---|---|---|---|
| status | Chỉ transition hợp lệ, đúng đơn | Không mặc định | Theo ticket/hành động được duyệt | Không mặc định |
| order_total | DENY | Sửa theo quy trình đối soát | DENY | DENY |
| recipient_phone | DENY hoặc workflow thay đổi được duyệt | DENY | Chỉ theo tác vụ xác minh | DENY |
| internal_risk_note | DENY | DENY | DENY | Theo nhiệm vụ thẩm định |
| payment_secret | DENY qua API thường | DENY | DENY | Quản lý qua hệ thống secrets riêng |

### 13.2. Allowlist input và validation

Một endpoint cập nhật trạng thái nên dùng input DTO chỉ có những trường được phép:

~~~json
{
  "new_status": "DELIVERED",
  "delivery_event_ref": "EVT-9012"
}
~~~

Backend kiểm tra quyền theo bản ghi, transition state machine, thời gian, service identity và idempotency. Nếu client gửi field lạ, chính sách có thể **reject request** thay vì im lặng áp vào entity.

### 13.3. Write-only không đồng nghĩa bỏ kiểm chứng

Một người được quyền nhập địa chỉ mới không được phép thay địa chỉ của bất kỳ khách nào. Cần xác minh danh tính hoặc quyền theo workflow, giới hạn trường và lưu lịch sử thay đổi cần thiết. Không log nguyên giá trị trước/sau vào nơi không đủ quyền.

## 14. Database: column grants, views và row security

Field-level policy có thể được hỗ trợ tại database tùy sản phẩm:

- **Column-level SELECT/UPDATE privileges:** quyền theo cột.
- **Views:** giới hạn trường có thể đọc và áp điều kiện.
- **Row-Level Security (RLS):** giới hạn bản ghi theo thuộc tính.
- **Stored procedures/functions:** cung cấp thao tác nghiệp vụ đã kiểm soát.
- **Dynamic data masking:** thay đổi giá trị trả theo quyền, tùy engine.
- **Encryption/key management:** bảo vệ dữ liệu và quản lý khả năng giải mã.

Không phải mọi database có cùng cơ chế hoặc ngữ nghĩa; phải thử trên nền tảng và phiên bản thực tế.

### 14.1. SQL view minh họa

~~~sql
-- Ví dụ SQL mang tính khái niệm.
-- View chỉ phục vụ báo cáo không cần dữ liệu liên hệ.
CREATE VIEW approved_order_reporting AS
SELECT
    order_ref,
    merchant_ref,
    order_created_at,
    status,
    order_total
FROM orders;

-- Phân quyền sử dụng view, không cấp tự do SELECT bảng raw.
-- Điều kiện tenant và bản ghi vẫn phải được thực thi
-- bằng RLS/predicate đáng tin hoặc tầng truy vấn phù hợp.
~~~

View không tự an toàn nếu người dùng có quyền SELECT bảng raw hoặc nếu điều kiện tenant không được kiểm tra.

### 14.2. Row scope và field scope phải kết hợp

Một view chỉ trả năm cột nhưng chứa đơn của **mọi merchant** vẫn có thể rò dữ liệu. Ngược lại, một RLS policy giới hạn đúng tenant nhưng trả payment_secret là không đủ.

~~~text
Effective access = authorized rows
                 ∩ authorized fields
                 ∩ authorized operations
                 ∩ approved purpose and recipients
~~~

### 14.3. SQL filter có thể làm rò dữ liệu không được xem

Người dùng không được đọc salary nhưng được lọc salary > X có thể đoán khoảng lương thông qua nhiều truy vấn. Cần đánh giá riêng quyền dùng field trong WHERE, ORDER BY, GROUP BY, JOIN và aggregate.

### 14.4. Database administrator và bypass privileges

Tài khoản có đặc quyền kỹ thuật có thể không chịu cùng masking hoặc RLS như tài khoản ứng dụng. Phải xem mô hình đặc quyền thực tế, audit, quyền restore/export và các biện pháp bù. Không khẳng định RLS bảo vệ tuyệt đối khỏi mọi admin hoặc mọi cơ chế bypass.

## 15. GraphQL và truy vấn trường động

GraphQL cho client chỉ định field cần lấy, có thể giảm overfetch khi triển khai đúng, nhưng **client chọn field không phải cấp quyền**.

Ví dụ một query:

~~~graphql
query {
  order(ref: "ORD-2048") {
    orderRef
    status
    recipientPhone
    paymentSecret
  }
}
~~~

Nếu resolver kiểm tra quyền ở cấp endpoint/root nhưng không kiểm tra field bên trong, paymentSecret có thể bị trả trái phạm vi.

### 15.1. Kiểm tra ở resolver và data loader

- Xác thực và kiểm tra tenant/record ngay khi lấy object.
- Field resolver kiểm tra quyền read/mask cho field tương ứng.
- DataLoader/cache key phải tách tenant, principal/policy context.
- Không để một resolver đã được cấp quyền cao populate object dùng lại cho client quyền thấp.
- Phân quyền cả nested objects, lists và edges.
- Không rò giá trị trong GraphQL errors, traces, extensions hoặc logs.
- Giới hạn depth, cost và batch query theo hậu quả.

### 15.2. Introspection và schema metadata

Ẩn field khỏi schema có thể giảm thông tin về cấu trúc nhưng không thay authorization. Một field có thể còn qua endpoint khác, alias hoặc nested resolver. Kiểm tra **giá trị thực được trả** và các đường truy cập tương đương.

### 15.3. Mutation cần field-level write policy

GraphQL mutation cập nhật object nhiều thuộc tính phải giới hạn input theo quyền. Không dùng object input tổng quát rồi map tùy ý vào entity. Mỗi field có policy, validation và audit tương ứng.

## 16. JSON lồng nhau, arrays và dữ liệu phi cấu trúc

Field-level access không chỉ với cột SQL. JSON và tài liệu có thể chứa field lồng sâu:

~~~json
{
  "order_ref": "ORD-2048",
  "recipient": {
    "name": "Nguyễn Văn An",
    "contacts": [
      {"type": "phone", "value": "0901234567"},
      {"type": "email", "value": "an@example.test"}
    ]
  },
  "internal": {
    "risk_score": 82,
    "reviewer_notes": "synthetic internal note"
  }
}
~~~

Một policy cấp quyền **recipient.name** không mặc nhiên cấp quyền **recipient.contacts[*].value**. Quy tắc cần xử lý field paths, danh sách, maps, object tùy ý và schema version; đối với trường mới chưa phê duyệt, **không được tự serialize**.

### 16.1. Nested paths và array elements

Một array có thể gồm nhiều loại contact, mỗi phần tử khác nhạy cảm. Có thể cần bỏ cả danh sách hoặc chỉ cho phép loại phần tử được duyệt. Khi lọc, vẫn cần xem việc **số lượng phần tử** hoặc thứ tự có tiết lộ thông tin cần bảo vệ không.

### 16.2. Free-text field

Một field như customer_note có thể chứa số điện thoại, địa chỉ, vấn đề sức khỏe hoặc thông tin hoàn toàn khác dự kiến. Không coi một trường là Internal chỉ vì tên nó là note. Có thể:

- Không trả free text cho tác vụ không cần.
- Hạn chế quyền theo người xử lý.
- Dùng trường có cấu trúc thay nhập tự do khi phù hợp.
- Áp redaction/review với đầu ra cần chia sẻ.
- Không xem NLP/regex không phát hiện gì là chứng minh an toàn.

### 16.3. Document và attachment

Một PDF có text layer, annotation, metadata và file nhúng; bảng tính có hidden sheets, formula, pivot cache. Field-level access với nội dung phi cấu trúc có thể cần **tạo phiên bản đã giảm dữ liệu** thay vì mở nguyên file. Không chỉ che một vùng trên giao diện preview rồi phát bản gốc cho người nhận.

## 17. Search, filter, sort và suy luận gián tiếp

Một API có thể không trả field salary nhưng vẫn cho:

~~~text
GET /employees?salary_greater_than=100000
GET /employees?salary_greater_than=150000
GET /employees?salary_greater_than=175000
~~~

Người dùng có thể suy khoảng giá trị bằng cách thay ngưỡng nhiều lần. Tương tự, API search có thể trả snippet, autocomplete hoặc count tiết lộ nội dung bị ẩn.

### 17.1. Kiểm soát theo thao tác

- Field không cho READ thường không được FILTER/SORT/SEARCH tự do nếu điều đó làm lộ giá trị.
- Search index cần field-level filters và authorization trước khi trả kết quả.
- Autocomplete, highlights và snippets phải áp policy như response chính.
- COUNT/aggregation cần đánh giá nhóm nhỏ và truy vấn lặp.
- Khi cho phép search trên dữ liệu nhạy cảm theo mục đích, cần scope theo bản ghi và rate limits.
- Cần bảo vệ cả metadata như số bản ghi khớp, thứ tự, thời điểm và mã lỗi.

### 17.2. Data inference từ nhiều cột

Bỏ tên nhưng giữ mã khách hàng, thời điểm và khu vực hẹp có thể cho phép liên kết với dữ liệu phụ. Field-level minimization nên xem **tổ hợp đầu ra**, không chỉ đánh giá từng cột độc lập.

### 17.3. Phân biệt xác thực và tiết lộ sự tồn tại

Với tài nguyên không được phép, phản hồi nên tránh tiết lộ quá mức việc record có hay không khi rủi ro yêu cầu. Lựa chọn status code và error message cần phù hợp chính sách bảo mật/UX, không phân biệt người dùng bằng nội dung lỗi chứa dữ liệu bí mật.

## 18. Batch export, BI và báo cáo

Một dashboard có thể hiển thị dữ liệu đã mask nhưng cho phép **Export CSV** từ bảng raw; điều này làm field-level access trở thành lớp trang trí.

### 18.1. Phải kiểm soát toàn luồng export

1. Xác minh người yêu cầu, role, purpose và phạm vi bản ghi.
2. Định nghĩa field allowlist cho loại file và người nhận.
3. Xem quy mô, số bản ghi, dữ liệu có khả năng liên kết.
4. Tạo kết quả qua query và transform được phê duyệt.
5. Kiểm tra file thực tế, metadata, sheet, comments, text layer, hidden fields.
6. Gắn classification và hướng dẫn xử lý phù hợp.
7. Lưu/trao đổi qua kênh đã duyệt, hạn quyền download.
8. Ghi audit tối thiểu và gắn retention/deletion cho bản export.

### 18.2. BI có drill-down

Một báo cáo tổng hợp có thể có quyền xem rộng hơn raw data, nhưng drill-down có thể khôi phục dữ liệu chi tiết. Phải phân quyền mọi cấp drill-down và thao tác download. Nhóm dữ liệu nhỏ cần kiểm tra suy ngược trước khi công bố.

### 18.3. Snapshot và materialized view

Một bảng báo cáo được refresh định kỳ là **bản sao dữ liệu**. Nó cần label và quyền theo nội dung thực, lineage, retention và xử lý xóa/refresh. Không cho rằng view ở BI “chỉ là hiển thị” nếu hệ thống lưu bản sao vật lý.

## 19. Label inheritance và quyền truy cập sau biến đổi

Một label ở nguồn cần được truyền hoặc đánh giá lại khi dữ liệu sao chép, lọc, tổng hợp, join hoặc chuyển định dạng.

Ví dụ:

~~~text
Source table:
  recipient_phone = CONFIDENTIAL

Raw export:
  vẫn chứa phone => giữ bảo vệ phù hợp

Support DTO:
  chỉ masked phone => đánh giá output và quyền riêng

Delivery API:
  full phone đúng đơn => giữ bảo vệ theo data/purpose

Analytics summary:
  không có phone, chỉ nhóm thống kê => đánh giá suy ngược

Backup:
  chứa raw data và có thể nhiều dataset => bảo vệ theo nội dung/quy mô
~~~

### 19.1. Field được bỏ khỏi output không sửa nhãn source

Nếu report không chứa số điện thoại, có thể đánh giá report theo nội dung còn lại; database nguồn vẫn giữ label và nghĩa vụ. Không hạ nhãn toàn bảng chỉ vì một API projection đã giảm dữ liệu.

### 19.2. Join có thể tăng hậu quả

Kết hợp mã khách hàng với lịch sử mua và thông tin liên hệ có thể tạo hồ sơ nhạy cảm hơn các nguồn riêng. Chính sách gộp nhãn nên bảo thủ và xem khả năng liên kết/quy mô; không chỉ lấy nhãn thấp nhất của các cột.

### 19.3. Missing label phải được xử lý an toàn

Nếu field mới chưa được phân loại, không mặc định cho phép đọc/export chỉ vì schema cũ chưa định nghĩa. Dùng **deny unlisted fields**, review và cập nhật policy trước khi mở đầu ra.

## 20. Cache, session và stale authorization

Caching có thể phá vỡ field-level access nếu response được lưu theo khóa quá thô.

~~~text
Không an toàn:
  cacheKey = order_ref

Nguy cơ:
  Người có quyền bản rõ tạo cache.
  Người chỉ có quyền masked nhận lại cùng cache entry.

Cần xét:
  tenant + record + verified scope + view profile
  + policy version + assignment/expiry
~~~

Đây là ví dụ logic, không phải key template bắt buộc. Dữ liệu nhạy cảm không nên nằm trong cache key nếu nó bị lộ qua monitoring hoặc log.

### 20.1. Cache dữ liệu thô hay dữ liệu đã biến đổi?

- **Raw cache:** cần bảo vệ như nguồn, chỉ thành phần tin cậy đọc.
- **Masked response cache:** vẫn cần kiểm tra tenant, role, purpose và field profile.
- **Shared CDN/browser cache:** có thể không phù hợp với dữ liệu cá nhân hoặc quyền thay đổi nhanh.
- **DataLoader/request cache:** phải tránh trộn dữ liệu giữa principal hoặc tenant.

### 20.2. Thu hồi quyền

Khi ticket đóng, người giao vận đổi ca hoặc quyền bị rút, cache và session không được tiếp tục trả bản rõ ngoài hạn. Cần xác định điểm kiểm tra lại, version policy, expiration và cache invalidation.

## 21. Event, message broker và xử lý bất đồng bộ

Một sự kiện như ORDER_STATUS_CHANGED thường không cần full customer object. Nếu publish cả địa chỉ, điện thoại và dữ liệu thanh toán, mọi consumer được subscribe có thể nhận nhiều trường ngoài nhiệm vụ.

Ví dụ payload tối thiểu:

~~~json
{
  "event_type": "ORDER_STATUS_CHANGED",
  "order_ref": "ORD-2048",
  "status": "IN_DELIVERY",
  "event_ref": "EVT-9012"
}
~~~

Consumer cần dữ liệu chi tiết nên gọi API có authorization và purpose cụ thể. **Mã đơn** vẫn có thể liên kết tới khách hàng nên không mặc nhiên Public.

### 21.1. Quyền subscribe khác quyền field

Topic-level ACL không đủ nếu payload chứa nhiều loại field. Có thể dùng các event schema riêng theo consumer hoặc output projection được phê duyệt. Không cho một consumer không cần dữ liệu cá nhân nhận raw payload chỉ để lọc ở phía họ.

### 21.2. Retry, DLQ và replay

Dead-letter queue, event archive, retry store và replay log có thể giữ raw payload. Chúng cần classification, quyền, retention và deletion riêng; thao tác replay không được bỏ qua trạng thái xóa hoặc quyền đã thay đổi.

### 21.3. Service-to-service access

Một service account không phải người dùng cuối nhưng vẫn cần quyền giới hạn theo workload, mục đích, field và scope. Không dùng một token backend có quyền đọc tất cả trường chỉ vì truy cập diễn ra giữa các service nội bộ.

## 22. Field-level access với nhà cung cấp và đối tác

Một đối tác có thể cần một phần dữ liệu để thực hiện dịch vụ. Cần xác định:

- **Tổ chức/bên nhận:** danh tính, hợp đồng và phạm vi xử lý.
- **Mục đích:** nhiệm vụ cụ thể nào được phê duyệt?
- **Field:** dữ liệu nào thật sự cần trong workflow?
- **Record scope:** đơn, khách hoặc tenant nào thuộc nhiệm vụ?
- **Channel:** API, webhook, portal hoặc file đã được duyệt.
- **Time:** trong bao lâu quyền còn có hiệu lực?
- **Further sharing:** có được chuyển tiếp tới subprocessor/đơn vị khác không?
- **Copies:** dữ liệu ở log, cache, file export và backup bên nhận.
- **Lifecycle:** retention, xóa, kết thúc hợp đồng và bằng chứng xác nhận.

Không hạ label của dữ liệu để phù hợp với hệ thống đối tác yếu quyền. Nếu hệ thống nhận không thể áp kiểm soát tương xứng, phải chọn cơ chế trao đổi khác hoặc tạm dừng theo policy.

### 22.1. Masking không thay hợp đồng và purpose

Một số trường hợp đối tác có thể xử lý dữ liệu masked nhưng vẫn cần điều kiện pháp lý/hợp đồng. Không kết luận dữ liệu đã vô danh chỉ vì thay tên bằng mã hoặc chỉ hiển thị bốn số cuối.

## 23. Log, traces, APM và báo lỗi

Một endpoint áp field-level policy đúng nhưng framework ghi raw entity hoặc request payload vào log vẫn có thể gây lộ thông tin. Logging và observability là **các điểm truy cập/bản sao độc lập**.

### 23.1. Audit tối thiểu

~~~json
{
  "event_ref": "ACCESS-2048",
  "asset_ref": "orders.delivery_contact",
  "subject_role": "customer_support",
  "action": "READ",
  "purpose_code": "HANDLE_ASSIGNED_TICKET",
  "field_profile": "SUPPORT_MASKED_CONTACT",
  "decision": "ALLOW_WITH_MASKING",
  "policy_version": "v3",
  "result": "SUCCESS"
}
~~~

Không ghi số điện thoại, địa chỉ, token hoặc toàn bộ response trong audit; các reference cũng cần phân quyền vì có thể liên kết tới người.

### 23.2. Không ghi raw payload khi từ chối

Một log như “access denied for secret=...” có thể tiết lộ dữ liệu ngay khi policy từ chối. Log **mã quyết định và loại lỗi**, không dùng giá trị nhạy cảm làm thông báo lỗi.

### 23.3. Trace và exception

Kiểm tra APM auto instrumentation, HTTP body logging, GraphQL resolver traces, SQL bind parameters và error handler. Field-level access trên response không tự che data đã đi vào telemetry trước đó.

### 23.4. Tương quan sự kiện

Có thể dùng opaque diagnostic reference hoặc HMAC có khóa quản trị khi cần liên kết, nhưng không coi reference là vô danh tuyệt đối. Tránh gửi email, số điện thoại hoặc mã khách hàng thô vào trace baggage.

## 24. Retention, xóa và bảo vệ bản sao

**Field-level access giới hạn ai được đọc/sửa trường**, nhưng không tự quyết định **giữ trường đó bao lâu**.

| Nơi tồn tại | Câu hỏi vòng đời |
|---|---|
| Database nguồn | Mục đích của từng loại trường; trigger xóa là gì? |
| API cache | Có dữ liệu raw/masked, TTL và invalidation không? |
| Search index | Field nào được index, ai query/export được? |
| Data warehouse/BI | Có raw column, materialized view hay report aggregate không? |
| File export | Người nhận, label, hạn lưu, bản sao tiếp theo? |
| Email/ticket | Có attachment, quoted history hoặc customer data không? |
| Logs/APM | Có raw payload và retention riêng không? |
| Backup/snapshot | Quyền tải/restore, rotation, trạng thái xóa sau restore? |
| Test/dev | Có bản sao production và dữ liệu trong CI artifacts không? |
| Đối tác | Hợp đồng/điều kiện xóa và xác nhận ở đích? |

### 24.1. Quyền đọc bị thu hồi không có nghĩa dữ liệu đã xóa

Một người không còn thấy số điện thoại trên UI nhưng giá trị vẫn tồn tại trong database, backup và file đã tải trước đó. Nếu mục đích đã hết hoặc có yêu cầu xử lý hợp lệ, cần quy trình retention/deletion riêng với kiểm kê bản sao.

### 24.2. Xóa theo trường và nghĩa vụ

Một bản ghi có thể chứa trường cần giữ theo nghĩa vụ chứng từ và trường không còn cần sau khi giao hàng. Cần đánh giá liệu **xóa/giảm riêng từng trường** có phù hợp mục đích/nghĩa vụ hay không, không suy một TTL cố định từ label Confidential.

### 24.3. Restore và dữ liệu đã xử lý

Backup tạo trước ngày xóa có thể phục hồi dữ liệu không còn được phép sử dụng. Phải kiểm tra trạng thái xóa/quyền và tái áp quy trình trước khi cho ứng dụng truy cập. Với backup bất biến, cần rotation, hạn chế và bằng chứng theo khả năng, không hứa đã xóa khỏi mọi bản sao khi chưa xác minh.

### 24.4. Legal hold

Ngoại lệ bảo tồn được duyệt cần quyền, phạm vi, mốc rà soát và thẩm quyền độc lập. Một field không còn hiển thị cho support vẫn có thể phải được giữ trong kho hồ sơ có quyền; field-level policy không tự kết thúc hold.

## 25. Policy-as-code: YAML ví dụ cho field-level access

Đây là **policy giả định phục vụ học tập**, không phải cấu hình đã được phê duyệt của một sản phẩm và không phải YAML metadata bài học.

~~~yaml
policy_id: FIELD-LEVEL-ACCESS-EXAMPLE
version: 1
state: illustrative_not_approved

classification:
  allowed_labels:
    - PUBLIC
    - INTERNAL
    - CONFIDENTIAL
    - RESTRICTED
  unknown_field: deny_and_review
  keep_cia_separate: true
  evaluate_applicable_obligations: true

defaults:
  record_access: deny
  field_read: deny
  field_write: deny
  search_filter_sort: deny_unless_explicit
  bulk_export: deny_unless_approved
  unmask: deny
  allow_client_to_select_policy: false

trusted_inputs:
  - authenticated_principal
  - verified_role
  - tenant_scope
  - active_assignment
  - approved_purpose
  - action
  - asset_label_and_field_tags
  - intended_recipient
  - channel
  - policy_version

profiles:
  support_order_view:
    conditions:
      role: CUSTOMER_SUPPORT
      purpose: HANDLE_ASSIGNED_SUPPORT_TICKET
      action: READ
      record_scope: active_assigned_orders
    output_fields:
      order_ref: EMIT
      status: EMIT
      recipient_name: MASK_NAME
      recipient_phone: MASK_LAST_4
      delivery_address: OMIT
      order_total: EMIT_IF_NEEDED
      payment_secret: DENY

  assigned_delivery_view:
    conditions:
      role: DELIVERY_OPERATOR
      purpose: FULFILL_ASSIGNED_DELIVERY
      action: READ
      record_scope: assigned_active_deliveries
      channel: APPROVED_DELIVERY_PORTAL
    output_fields:
      order_ref: EMIT
      status: EMIT
      recipient_name: EMIT_IF_NEEDED
      recipient_phone: EMIT_IF_NEEDED
      delivery_address: EMIT_IF_NEEDED
      payment_secret: DENY
    controls:
      audit_full_value_access: true
      expire_with_assignment: true

  delivery_status_update:
    conditions:
      role: DELIVERY_OPERATOR
      purpose: FULFILL_ASSIGNED_DELIVERY
      action: UPDATE
      record_scope: assigned_active_deliveries
    writable_fields:
      status: validated_transition
      delivery_event_ref: trusted_reference
    reject_unknown_input_fields: true

  analytics_summary:
    conditions:
      role: BUSINESS_ANALYST
      purpose: APPROVED_AGGREGATE_ANALYTICS
      action: AGGREGATE
    output_fields:
      day: EMIT
      approved_region: EMIT
      order_count: EMIT_AFTER_INFERENCE_REVIEW
      total_order_value: EMIT_AFTER_INFERENCE_REVIEW
      recipient_name: OMIT
      recipient_phone: OMIT
      payment_secret: DENY

export:
  require_separate_entitlement: true
  require_recipient_and_purpose: true
  enforce_field_and_row_allowlist: true
  apply_output_label_and_retention: true

logging:
  raw_field_values: prohibit
  allowed:
    - policy_decision_ref
    - asset_ref
    - actor_role
    - purpose_code
    - field_profile
    - result
    - policy_version

lifecycle:
  retention_from_approved_purpose_policy: true
  copy_tracking: required
  deletion_and_restore_revalidation: required

review_triggers:
  - new_field_or_schema_version
  - new_role_or_purpose
  - new_recipient_or_channel
  - source_label_changed
  - assignment_model_changed
  - data_join_or_enrichment
  - retention_or_obligation_changed
~~~

### 25.1. Default deny giúp chống rò trường mới

Nếu schema bổ sung national_id hoặc health_note, một serializer hoặc policy dựa trên blacklist có thể trả field mới. Với **deny_unlisted_fields**, field chưa có quyết định sẽ không xuất qua API/export.

### 25.2. Phân biệt approval và deployment

Policy được viết trong YAML chưa chứng minh enforcement. Cần review, version, kiểm tra PDP, PEP, dữ liệu thật, audit và kiểm thử hồi quy sau triển khai. Hành động EMIT_IF_NEEDED phải được định nghĩa bằng điều kiện cụ thể; không để implementation tự chọn “needed” tùy tiện.

## 26. Pseudocode kiểm soát đọc/ghi theo field

~~~text
function readOrderForActor(actor, orderRef, purpose, channel):
    principal = verifyIdentity(actor)
    context = loadVerifiedContext(
        principal, orderRef, purpose, channel
    )

    if not authorizeRecord(context, action="READ"):
        return DENY

    asset = catalog.loadCurrentAsset("orders.delivery_contact")
    if asset.hasUnknownCriticalFieldOrLabel():
        return HOLD_FOR_REVIEW

    decision = policy.evaluateFieldActions(
        principal=principal,
        asset=asset,
        recordContext=context,
        action="READ",
        purpose=purpose,
        channel=channel
    )

    if not decision.allowed:
        return DENY

    fieldsToFetch = decision.minimumSourceFieldAllowlist()
    row = repository.readAuthorizedProjection(
        tenant=context.tenant,
        orderRef=orderRef,
        fields=fieldsToFetch
    )

    response = applyFieldDecisionMap(row, decision)
    assert response.keysSubsetOf(decision.approvedOutputFields)
    assert noForbiddenRawSecrets(response)

    auditMetadataOnly(decision, result="SUCCESS")
    return response


function updateOrderFields(actor, orderRef, input):
    context = loadVerifiedUpdateContext(actor, orderRef)
    if not authorizeRecord(context, action="UPDATE"):
        return DENY

    fieldRules = policy.allowedUpdateFields(context)
    if input.hasAnyUnknownOrUnauthorizedField(fieldRules):
        return REJECT

    validated = validateFieldValuesAndTransitions(input, context)
    repository.updateOnlyAuthorizedFields(
        tenant=context.tenant,
        orderRef=orderRef,
        updates=validated,
        expectedVersion=context.recordVersion
    )

    auditMetadataOnly(fieldRules, result="UPDATED")
    return ACKNOWLEDGED
~~~

Pseudocode nêu nguyên tắc; implementation thật phải xử lý race condition, retries, transaction, lỗi policy engine, logging, cache, validation và điều kiện pháp lý/ngoại lệ riêng. **Không tự tin hàm noForbiddenRawSecrets** có thể phát hiện mọi dữ liệu nhạy cảm; bảo vệ chính là **allowlist đầu ra, quyền và tách dữ liệu tại nguồn**.

## 27. Tình huống thực hành: ba luồng truy cập cùng một bảng

Giả sử bảng **orders.delivery_contact** chứa họ tên, số điện thoại, địa chỉ, trạng thái, mã đơn và số tiền.

### 27.1. Luồng A — Nhân viên hỗ trợ

Mục đích: xác minh trạng thái của **đơn được gắn với ticket đang xử lý**.

- Kiểm tra ticket active và order assignment.
- Trả order_ref, status, phần cuối điện thoại để xác minh.
- Không trả payment_secret hoặc toàn bộ địa chỉ khi không cần.
- Khi cần gọi khách, dùng workflow unmask có phạm vi/điều kiện riêng.
- Audit việc xem bản rõ, không ghi số điện thoại vào log.

### 27.2. Luồng B — Đối tác giao vận

Mục đích: thực hiện đúng vận đơn được phân công.

- API xác thực workload/partner, đối chiếu vận đơn active.
- Chỉ trả họ tên, số liên hệ và địa chỉ cần giao đơn.
- Không trả lịch sử mua, số tiền nếu không cần hoặc ghi chú rủi ro nội bộ.
- Giới hạn thời gian truy cập theo trạng thái giao hàng.
- Áp điều kiện chia sẻ, retention/xóa tại bên nhận theo trách nhiệm đã duyệt.

### 27.3. Luồng C — Nhóm phân tích

Mục đích: đo tỷ lệ giao đúng giờ.

- Chỉ dùng thời gian, trạng thái và phân nhóm khu vực phù hợp.
- Không truy cập bảng raw qua công cụ BI nếu không cần.
- Kiểm tra nhóm nhỏ và truy vấn lặp.
- Chặn drill-down hoặc export raw ngoài quyền.
- Đánh giá nhãn báo cáo dẫn xuất riêng với nguồn.

### 27.4. Cùng bảng nhưng khác quyền

| Khía cạnh | Support | Giao vận | Analyst |
|---|---|---|---|
| Record scope | Ticket/đơn được phân công | Vận đơn active của đối tác | Tập được duyệt để phân tích |
| Dữ liệu liên hệ | Mặc định masked | Bản rõ khi cần nhiệm vụ | Omit |
| Địa chỉ chi tiết | Theo trường hợp | Cần cho đúng vận đơn | Chỉ khu vực tổng hợp |
| Số tiền | Theo nghiệp vụ | Thường omit | Aggregate |
| Export hàng loạt | Không mặc định | Không mặc định | Chỉ report đã kiểm tra |
| Retention của bản sao | Theo ticket và nghĩa vụ | Theo thỏa thuận/mục đích | Theo policy báo cáo |

**Điểm quyết định không phải “ai có role cao hơn”**; đó là **tác vụ có được phép, đang liên quan tới bản ghi nào và cần trường gì**.

## 28. Kiểm thử bảo mật field-level access

Bộ test cần bao phủ cả **truy cập trực tiếp, truy cập gián tiếp, quyền ghi và mọi đường export**.

| Test case | Kết quả mong đợi |
|---|---|
| Support xem đơn được phân công | Chỉ field đã duyệt, giá trị masked đúng |
| Support xem đơn tenant khác | Deny toàn record; không trả hồ sơ masked |
| Delivery operator xem đơn không được giao | Deny dù role hợp lệ |
| Delivery operator sau khi hoàn thành giao | Thu hồi quyền bản rõ theo policy |
| Client thêm fields=payment_secret | Không trả field trái quyền |
| Serializer tự thêm field mới vào entity | DTO/allowlist chặn, regression test thất bại nếu rò |
| Support gửi purpose=SECURITY_AUDIT giả | Backend không tin purpose tự khai |
| Người dùng PATCH order_total | Reject dù API nhận JSON hợp lệ |
| Người dùng dùng nested JSON để sửa internal note | Reject field không được write |
| GraphQL query paymentSecret | Field resolver deny, không rò trong errors |
| GraphQL nested recipient.contacts | Áp quyền ở field lồng sâu |
| Search bằng trường bí mật | Không suy giá trị qua search/count trái quyền |
| Sort theo field ẩn | Policy kiểm soát sort; không rò thông tin |
| COUNT cho nhóm một người | Giới hạn hoặc review theo policy |
| Export CSV toàn bộ khách | Quyền export riêng, row/field scope, file có nhãn |
| BI drill-down từ aggregate tới raw | Kiểm tra lại quyền cho tầng raw |
| Cache raw view sau unmask | Không phát dữ liệu đó cho role quyền thấp |
| Policy engine timeout | Fail-safe, không trả raw |
| Label nguồn bị nâng | Các output và policy downstream được rà soát |
| Field chưa phân loại | Unknown/deny, không mặc định Public |
| Email đính kèm export | Nội dung file được kiểm tra và chia sẻ đúng phạm vi |
| Log service/API/GraphQL | Không chứa raw field đã bị deny hoặc masked |
| Backup restore | Tái áp label, quyền và deletion state |
| Test environment copy từ production | Không tự hạ nhãn, dùng synthetic/biến đổi |
| Bên nhận mới không nằm trong policy | Từ chối hoặc review, không tự gửi raw |
| Role admin hạ tầng | Không tự có quyền nghiệp vụ đọc mọi field |
| Người dùng bị thu hồi assignment | Request mới bị deny, cache hết hiệu lực |

### 28.1. Unit, integration và end-to-end test

- **Unit:** PDP trả đúng field decision map cho tổ hợp role/purpose/action.
- **Integration:** repository/query không đọc nhầm tenant và serializer không rò field.
- **End-to-end:** quan sát JSON thật, GraphQL response, file download, search result, log và cache.
- **Regression:** schema thêm field, policy đổi version, parser mới, service có endpoint thay thế.

Test cần dùng **dữ liệu giả lập có sentinel** để tìm trường bị rò trong output, log, APM, CI artifacts và export; không cần sao chép dữ liệu production để xác minh kiến trúc.

### 28.2. Kiểm thử không được chỉ dựa trên UI

Một giao diện có thể giấu cột payment_secret nhưng REST API hoặc GraphQL vẫn trả. Security test phải gọi trực tiếp các đường API và thao tác HTTP với danh tính/quyền khác nhau.

## 29. Giám sát, audit và chỉ số vận hành

| Chỉ số | Cách sử dụng |
|---|---|
| % API response dùng field allowlist | Đánh giá mức chống overfetch |
| Số field unknown chưa được phân loại | Phát hiện schema drift |
| Số lần full-value/unmask theo role/purpose | Phát hiện truy cập bản rõ bất thường |
| Số lần denied cross-tenant/cross-assignment | Theo dõi ranh giới quyền |
| Số lần export/bulk access | Đánh giá nguy cơ sao chép diện rộng |
| Số policy decision lỗi/timeout | Kiểm tra khả năng fail-safe |
| Số GraphQL resolver thiếu field authorization | Phát hiện đường truy cập không nhất quán |
| Tỷ lệ test chống mass assignment đạt | Đánh giá quyền ghi cấp trường |
| Số trường hợp log chứa giá trị bị deny | Xác định bypass qua observability |
| Số bản sao downstream thiếu quyền/retention | Phát hiện lỗ hổng vòng đời |
| Tỷ lệ session/assignment hết hạn đúng | Giảm stale access |
| Số sai lệch nhãn nguồn–output | Đánh giá label propagation |
| Số lần rollback sau policy change | Kiểm soát chất lượng phát hành |

**Audit nên ghi actor/role, purpose code, asset reference, action, field profile, policy version và quyết định**, không ghi mọi raw value người dùng được xem. Bản thân audit có thể liên kết tới cá nhân nên cần label, quyền và retention.

### 29.1. Không đánh giá chỉ bằng số lần bị chặn

Nhiều lần deny có thể là người dùng thử vượt quyền, nhưng cũng có thể do UI gọi nhầm endpoint hoặc policy cấu hình sai. Cần kiểm tra nguyên nhân; mục tiêu là **cho phép công việc hợp lệ với ít dữ liệu nhất**, không tăng số lượng cảnh báo vô nghĩa.

## 30. Xử lý sự cố rò trường dữ liệu

Giả sử một bản triển khai vô tình thêm payment_secret vào JSON trả cho nhân viên hỗ trợ. Đây là sự cố tiềm tàng dù UI không hiển thị trường.

Quy trình minh họa:

1. **Ngăn tiếp tục phát hành:** tắt endpoint/field, rollback hoặc áp chặn ở PEP.
2. **Khoanh vùng:** phiên bản, khoảng thời gian, tenant, role, endpoint, số request và field bị lộ.
3. **Kiểm tra đường truyền:** browser cache, CDN, APM, log, export, event và downstream.
4. **Hạn chế truy cập:** thu hồi quyền hoặc file được kiểm soát khi khả thi.
5. **Bảo vệ và đánh giá bí mật:** nếu secret thật lộ, cân nhắc revoke/rotate và kiểm tra hoạt động truy cập theo quy trình.
6. **Đánh giá hậu quả:** dữ liệu nào, bao nhiêu đối tượng, khả năng liên kết và các nghĩa vụ áp dụng.
7. **Phối hợp Security/Privacy/Legal và Data owner:** xác định bước khắc phục/thông báo theo thẩm quyền.
8. **Sửa nguyên nhân:** serializer raw entity, DTO thiếu allowlist, GraphQL resolver bỏ check, cache key sai hoặc mass assignment.
9. **Kiểm tra bản sao:** xóa/hạn chế hoặc yêu cầu bên nhận xử lý theo trách nhiệm và điều kiện.
10. **Kiểm thử hồi quy:** API, export, GraphQL, logs, backup/restore, error và đường truy cập thay thế.

**Đổi label hoặc ẩn cột sau sự cố không thu hồi được dữ liệu đã gửi tới client hoặc bên thứ ba.** Báo cáo phải phân biệt phần đã xác minh và phần còn phụ thuộc người nhận.

## 31. Sai lầm phổ biến

| Anti-pattern | Hậu quả | Cách sửa |
|---|---|---|
| Role SUPPORT đọc toàn bảng | Quyền quá rộng ở cấp trường | Field profile và record scope |
| Ẩn cột ở frontend | Raw JSON vẫn ở client | Server-side projection/enforcement |
| SELECT * rồi trả entity | Field mới bị rò qua serializer | DTO và allowlist |
| Kiểm tra role nhưng không kiểm tra tenant | Broken object-level authorization | Row scope và quan hệ đáng tin |
| Cho filter/search trên field bị ẩn | Suy giá trị qua truy vấn | Permission riêng cho FILTER/SEARCH |
| Cho mọi người export nếu được view | Sao chép quy mô lớn | Entitlement và review export riêng |
| Dùng MASK thay DENY | Tiết lộ record tồn tại hoặc dữ liệu phụ | Deny toàn record khi sai scope |
| Nhãn Internal là cho mọi nội bộ | Bỏ qua purpose, tenant, nhiệm vụ | ABAC/ReBAC và need-to-know |
| Mọi admin đọc bản rõ | Tập trung quyền và tăng tác động | SoD, break-glass, audit |
| Dữ liệu masked = vô danh | Có thể liên kết, suy ngược | Đánh giá output thực và nghĩa vụ |
| Quyền write đồng nghĩa read | Không đúng theo tác vụ | Ma trận action riêng |
| Map toàn input JSON vào entity | Mass assignment, sửa field nội bộ | Input DTO, reject unknown fields |
| @JsonIgnore giải quyết toàn bộ | Export/GraphQL/mapper khác có thể rò | Policy ở nhiều PEP |
| Client tự chọn purpose/role | Bypass authorization | Xác minh từ server/workflow |
| Cache chỉ theo record ID | Phát raw cho user ít quyền | Cache theo scope/version và thu hồi |
| Missing label → Public | Rò field mới chưa review | Deny unlisted/unknown |
| Public read → public write | Bỏ qua Integrity | Phân quyền READ/UPDATE riêng |
| Label thấp → giữ mãi | Nhầm access với retention | Retention theo căn cứ |
| Xóa UI là đã xóa dữ liệu | Raw và bản sao vẫn còn | Lifecycle deletion qua lineage |
| Chỉ kiểm thử giao diện | Bỏ sót API/GraphQL/search/export | Security integration tests |
| Hạ nhãn để gửi đối tác | Làm yếu kiểm soát nguồn | Controlled sharing đúng scope |

## 32. Bài tập tình huống

### Tình huống A — Support xem mọi trường qua API

Một nhân viên hỗ trợ chỉ thấy trạng thái đơn và bốn số cuối điện thoại trên UI. Nhưng khi mở network response, nhân viên thấy full phone, địa chỉ và payment reference.

**Câu hỏi:** Field-level access đã được thực thi chưa?

**Gợi ý:** Chưa. UI chỉ che cột. Cần kiểm tra authorization ở server, output DTO/field allowlist, query projection, log và cache, rồi test JSON thực với role support.

### Tình huống B — Sai tenant

Một nhân viên support có quyền xem recipient_phone dạng masked. Người này thay order ID trên URL sang đơn của tenant khác và nhận lại số đã che.

**Câu hỏi:** Chỉ masking có đủ không?

**Gợi ý:** Không. Quyền row/object là điều kiện trước; sai tenant cần deny. Dù masked, response vẫn có thể tiết lộ sự tồn tại hoặc quan hệ của đơn.

### Tình huống C — Mass assignment

API PATCH /orders/{id} vốn dùng để cập nhật status. Người dùng gửi thêm order_total=0 và internal_risk_note=approved; backend tự map mọi field.

**Câu hỏi:** Lỗi thuộc nhóm gì?

**Gợi ý:** Broken property-level write authorization/mass assignment. Dùng input DTO allowlist, kiểm tra field quyền UPDATE, state transition, tenant và audit.

### Tình huống D — Search qua trường bị ẩn

Một trang HR không hiện lương nhưng cho filter các nhân viên có salary lớn hơn một ngưỡng. Bằng nhiều lần thử, người dùng suy gần đúng lương của đồng nghiệp.

**Câu hỏi:** Điều gì còn thiếu?

**Gợi ý:** Kiểm soát quyền FILTER/WHERE, COUNT và truy vấn lặp; field không được READ không tự có quyền search. Cần policy cho inference và scope.

### Tình huống E — Đối tác giao vận cần bản rõ

Đối tác giao nhận phàn nàn rằng số điện thoại bị che nên không thể gọi người nhận. Đội kỹ thuật muốn đổi nhãn cả bảng sang Internal để đối tác đọc.

**Câu hỏi:** Cách làm phù hợp là gì?

**Gợi ý:** Không hạ nhãn nguồn. Thiết kế API bản rõ cho đúng vận đơn được phân công, mục đích, kênh và thời hạn đã duyệt; không đưa trường khác và quản trị bản sao ở đích.

### Tình huống F — Báo cáo chỉ còn dữ liệu tổng hợp

Nhóm BI tạo báo cáo theo khu vực và ngày từ dữ liệu Confidential. Một vài nhóm có một khách. Analyst muốn gắn Public vì không có tên.

**Câu hỏi:** Có đủ căn cứ không?

**Gợi ý:** Chưa. Phải kiểm tra suy ngược, quyền drill-down, truy vấn lặp và dữ liệu phụ. Nhãn output riêng cần phê duyệt; nguồn vẫn Confidential.

### Tình huống G — GraphQL nested field

Một resolver GraphQL kiểm tra quyền với order ở root nhưng các nested fields recipient.contacts và internal.riskScore không kiểm tra riêng.

**Câu hỏi:** Cần sửa ở đâu?

**Gợi ý:** Field resolver/authorization layer và data loader, output schema, cả lỗi và cache. Kiểm tra quyền từng field và mối quan hệ record trước khi serialize.

### Tình huống H — Cache phản hồi bản rõ

Người giao vận được xem số điện thoại đầy đủ, service lưu response vào Redis theo order_ref. Nhân viên support sau đó nhận lại response đó.

**Câu hỏi:** Nguyên nhân và biện pháp?

**Gợi ý:** Cache thiếu ngữ cảnh principal/tenant/policy/view profile. Phân tách cache raw và output hoặc không cache bản rõ ở scope chung; invalidate khi assignment hết hiệu lực.

### Tình huống I — Field mới sau deploy

Phiên bản mới thêm identity_document vào OrderEntity. Endpoint trả entity trực tiếp nên field xuất hiện trong JSON mà không ai sửa controller.

**Câu hỏi:** Biện pháp phòng ngừa?

**Gợi ý:** DTO allowlist, deny unknown fields, schema diff review và integration test response. Không để serializer quyết định quyền dựa trên toàn bộ entity.

### Tình huống J — Quyền xem đã thu hồi nhưng file còn

Đối tác kết thúc hợp đồng, quyền API bị thu hồi. Trước đó họ đã xuất CSV chứa dữ liệu liên hệ, đồng thời có cache và backup nội bộ.

**Câu hỏi:** Access revocation đã hoàn tất toàn bộ xử lý dữ liệu chưa?

**Gợi ý:** Chưa. Cần xem điều kiện hợp đồng, retention, xóa/hoàn trả, bản sao log/cache/backup và bằng chứng từ bên nhận. Quyền truy cập khác với vòng đời dữ liệu đã phát tán.

### Tình huống K — Log có trường đã bị ẩn

Ứng dụng kiểm soát field-level rất chặt trên response, nhưng lúc gặp exception lại log toàn bộ OrderEntity, gồm payment_secret.

**Câu hỏi:** Field-level policy bị bypass ở đâu?

**Gợi ý:** Logging là một PEP/sink riêng. Cần safe structured logging tại nguồn, không dump entity, kiểm tra APM/trace và xử lý log cũ theo phạm vi.

### Tình huống L — Không có quyền đọc nhưng được phép sửa

Một workflow cho phép khách yêu cầu thay số điện thoại giao hàng nhưng không xem số cũ. Backend cho phép gửi một giá trị mới và dùng bước xác minh.

**Câu hỏi:** Thiết kế có nhất thiết sai không?

**Gợi ý:** Không. READ và WRITE có thể độc lập. Cần xác minh người yêu cầu, đúng bản ghi, giá trị hợp lệ, chống mass assignment và tránh phản hồi làm lộ số cũ.

## 33. Checklist triển khai field-level access

- [ ] Có data inventory và field-level labels cho dữ liệu quan trọng.
- [ ] Đã xác định vector C/I/A và các tag nghĩa vụ theo phạm vi áp dụng.
- [ ] Có bản đồ actor/role/purpose/action/record/recipient rõ ràng.
- [ ] Tách quyền READ, UPDATE, FILTER, SORT, SEARCH, AGGREGATE, EXPORT và UNMASK.
- [ ] Kiểm tra tenant, owner, assignment trước khi quyết định từng field.
- [ ] Không xem login/role là đủ để cấp quyền mọi bản ghi.
- [ ] Có field allowlist và deny-by-default với field mới/unknown.
- [ ] Ưu tiên OMIT hoặc DERIVE khi nhiệm vụ không cần bản gốc.
- [ ] Server-side enforcement, không chỉ ẩn cột hay mask ở client.
- [ ] Dùng DTO/input schema khác nhau cho các response và mutation.
- [ ] Không serialize ORM entity raw ra API hoặc error response.
- [ ] Có kiểm tra mass assignment, nested JSON và unknown input fields.
- [ ] Có chính sách riêng cho GraphQL resolvers và data loader.
- [ ] Có column controls/views/RLS khi phù hợp và kiểm thử direct DB access.
- [ ] Search/filter/sort/count không làm rò dữ liệu trái quyền.
- [ ] Export/bulk access có entitlement, field/row scope và audit riêng.
- [ ] Cache theo policy/tenant/role/profile, có cách revoke/invalidate.
- [ ] Events/webhooks chỉ publish trường consumer cần và có quyền nhận.
- [ ] Partner access có mục đích, scope, thời hạn và nghĩa vụ downstream.
- [ ] Nhãn nguồn và lineage được xét khi projection, join hoặc aggregate.
- [ ] Không tự hạ nhãn vì masking hoặc chỉ loại bỏ một số trường.
- [ ] Không ghi field raw vào logs, APM, exception, trace hay CI artifacts.
- [ ] Dữ liệu test dùng synthetic hoặc bản biến đổi có kiểm chứng.
- [ ] Retention và deletion áp tới bản sao, cache, export, BI, backup và bên nhận.
- [ ] Có kiểm tra sau restore để không tái phục vụ dữ liệu đã xóa/thu hồi.
- [ ] Có policy version, người phê duyệt, audit metadata và cơ chế rollback.
- [ ] Tất cả đường API, GraphQL, BI, search, export và write được security test.
- [ ] Có monitoring policy mismatch, field unknown và full-value access bất thường.
- [ ] Có quy trình phản ứng sự cố khi field nhạy cảm bị phát hành trái scope.

---

**Điểm cần ghi nhớ:** **Field-level access** là quyền **trên từng thuộc tính và từng hành động trong ngữ cảnh cụ thể**, không phải việc ẩn cột trên giao diện. Bảo vệ đúng cần kết hợp **row/tenant authorization, field labels, role, purpose, người nhận, thao tác và policy thực thi ở server**; ưu tiên bỏ trường không cần, chỉ mask khi cần một phần, cấp bản rõ theo nhiệm vụ có giới hạn. Kiểm soát phải bao phủ cả REST, GraphQL, database, search/filter, export, cache, event, log và các hệ thống downstream. Việc xem ít dữ liệu hơn **không tự xóa bản gốc, không tạo căn cứ chia sẻ và không thay retention/deletion**.

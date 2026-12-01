# Least privilege: tối thiểu hóa quyền truy cập dữ liệu theo mục đích và nhiệm vụ

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích **least privilege** (đặc quyền tối thiểu) trong bối cảnh **minimization truy cập**, phân biệt với xác thực, phân loại dữ liệu, che dữ liệu và tối thiểu hóa thu thập/lưu trữ.
2. Thiết kế quyền dựa trên **chủ thể, tài sản, thao tác, mục đích, phạm vi bản ghi, trường, điều kiện và thời hạn**, thay vì chỉ phân quyền chung theo vai trò.
3. So sánh **RBAC, ABAC, ReBAC**, quyền theo tenant, ownership/assignment và policy theo mục đích; chọn cách kết hợp cho một hệ thống có dữ liệu nhạy cảm.
4. Thực thi giới hạn tại **API, service, database, data catalog, event, BI/export, CI/CD, log, backup và hệ thống đối tác** để tránh lộ dữ liệu qua đường vòng.
5. Áp dụng **field projection, record-level authorization, JIT access, temporary elevation, break-glass, separation of duties và access review** đúng ngữ cảnh.
6. Thiết kế quy trình cấp quyền, thay đổi/thu hồi quyền, kiểm toán và ứng phó khi quyền đã cấp vượt nhu cầu.
7. Viết chính sách, ví dụ Java/Spring Boot, SQL/pseudocode và kiểm thử chứng minh người hoặc workload **không thể đọc/sửa/xuất dữ liệu ngoài phạm vi**.

> **Nguyên tắc:** Một chủ thể chỉ được cấp **quyền cần thiết, trên dữ liệu cần thiết, để thực hiện nhiệm vụ được phép, trong thời gian cần thiết**. Việc một người đã đăng nhập, một service nằm trong mạng nội bộ hoặc một field được lưu trong cùng bảng **không tự chứng minh người đó/service đó được quyền truy cập**.

Bài thuộc chương **Minimization truy cập** của module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**. Module tập trung vào chính sách phân loại và tối thiểu hóa dữ liệu từ kiểm kê, gắn nhãn nhạy cảm đến mục đích và phạm vi chia sẻ; thực hành masking, hạn chế thu thập, retention, xóa và bảo vệ log, bản sao, dữ liệu kiểm thử trong toàn bộ vòng đời. Trong bối cảnh đó, least privilege là lớp kiểm soát **ai được dùng phần dữ liệu nào**, bổ sung cho quyết định **có cần thu/giữ dữ liệu không**.

## 1. Least privilege là gì?

**Least privilege** là nguyên tắc bảo mật yêu cầu mọi chủ thể — người dùng, nhân viên, quản trị viên, ứng dụng, dịch vụ, pipeline hoặc đối tác — chỉ nhận **những khả năng truy cập tối thiểu cần cho nhiệm vụ đã được phép**.

Trong quản trị dữ liệu, least privilege không dừng ở việc “chỉ admin được xem dữ liệu nhạy cảm”. Một nhân viên giao nhận có thể cần **địa chỉ của những đơn được phân công**, nhưng không cần địa chỉ của mọi khách, dữ liệu thanh toán, ghi chú hỗ trợ hoặc lịch sử mua hàng. Một báo cáo chỉ cần **số đơn theo vùng**, không cần quyền đọc bản rõ từng địa chỉ.

### 1.1. Tối thiểu hóa đặc quyền gồm những chiều nào?

| Chiều | Câu hỏi | Ví dụ giới hạn |
|---|---|---|
| **Subject** | Ai hoặc workload nào? | Delivery partner đã xác thực |
| **Object/asset** | Dữ liệu hoặc tài nguyên nào? | Đơn được giao, không phải toàn bộ bảng orders |
| **Action** | Được làm gì? | READ_DELIVERY_DESTINATION, không EXPORT_ALL |
| **Field** | Được thấy những thuộc tính nào? | Địa chỉ và kênh liên hệ cần thiết, không payment_reference |
| **Record scope** | Bản ghi nào? | order_id thuộc assignment đang hiệu lực |
| **Purpose** | Vì mục đích gì? | PHYSICAL_DELIVERY |
| **Context** | Trong trạng thái/điều kiện nào? | Đơn đang giao, nhiệm vụ chưa kết thúc |
| **Time** | Đến khi nào? | Hết quyền khi assignment đóng |
| **Environment** | Ở đâu? | Production workload được cấp quyền; không staging mặc định |
| **Volume/export** | Bao nhiêu và qua kênh nào? | Xem từng đơn cần thiết, không tải hàng loạt |

Một quyền được giới hạn theo vai trò nhưng không theo **record scope** vẫn có thể quá rộng. Một quyền chỉ cho xem bản ghi đúng người nhưng trả **mọi trường** vẫn có thể lộ dữ liệu không cần.

### 1.2. Least privilege khác những khái niệm gần nhau

| Khái niệm | Mục tiêu | Quan hệ với least privilege |
|---|---|---|
| **Authentication** | Xác định/kiểm chứng chủ thể | Biết ai truy cập, chưa quyết định họ được xem gì |
| **Authorization** | Quyết định một hành động có được phép | Là nơi thực thi các quy tắc đặc quyền tối thiểu |
| **Data classification** | Xác định loại/mức nhạy cảm | Cho biết mức bảo vệ cần xem xét, không tự cấp quyền |
| **Data labeling** | Ghi metadata cho tài sản/field | Cung cấp thuộc tính cho policy engine |
| **Collection minimization** | Không thu dữ liệu không cần | Giảm tổng lượng dữ liệu cần phân quyền |
| **Storage minimization** | Không giữ lâu hơn cần | Giảm thời gian dữ liệu có thể bị truy cập |
| **Masking/redaction** | Hạn chế giá trị được hiển thị | Là biện pháp thực hiện một quyết định truy cập |
| **Segregation of duties** | Tách các quyền tạo rủi ro khi kết hợp | Ngăn một chủ thể tự cấp và sử dụng đặc quyền |
| **Need-to-know** | Chỉ truy cập dữ liệu cần biết cho nhiệm vụ | Một biểu hiện quan trọng của least privilege |
| **Zero trust** | Không mặc định tin cậy chỉ vì mạng/vị trí | Hỗ trợ xác minh liên tục; không thay định nghĩa policy |

**Đăng nhập thành công** không đồng nghĩa **được xuất dữ liệu**. **Mã hóa dữ liệu** không chứng minh người có khóa được quyền sử dụng dữ liệu cho mọi mục đích.

## 2. Vì sao access minimization cần bảo vệ độc lập?

Ngay cả khi hệ thống chỉ thu đúng những trường cần thiết, trong cùng một tổ chức vẫn có thể có nhiều nhóm với **mục đích và phạm vi công việc khác nhau**.

Giả sử Order Service lưu:

~~~text
order_id
product_group
order_status
customer_email
recipient_phone
shipping_address
payment_reference
support_note
completed_at
~~~

Nếu nhân viên hỗ trợ được cấp quyền **SELECT * FROM orders**, họ có thể thấy địa chỉ, thanh toán và ghi chú không liên quan tới ticket; một báo cáo có quyền tương tự cũng có thể xuất dữ liệu chi tiết.

**Minimization truy cập** giải quyết phần còn lại: ai cần quyền gì **khi dữ liệu đã tồn tại hợp lệ**.

### 2.1. Hậu quả khi quyền quá rộng

- Người không phụ trách có thể xem thông tin liên hệ hoặc vị trí của khách.
- Tài khoản bị chiếm quyền có thể truy cập nhiều bản ghi hơn mục tiêu ban đầu.
- API cho phép người dùng sửa ID để xem đối tượng khác (**BOLA/IDOR**).
- Service account có thể xuất cả bảng chỉ vì cần một số trường báo cáo.
- BI/notebook có thể lưu bản rõ ở hệ thống có nhiều người dùng.
- Log, cache và backup có thể được truy cập qua những tài khoản không cần quyền dữ liệu nguồn.
- Đối tác được cấp quyền dài hạn sau khi nhiệm vụ đã kết thúc.
- Một tài khoản admin với quyền đọc, sửa policy và xóa audit có thể khó kiểm soát sự lạm dụng.

Không phải mọi trường hợp trên đều dẫn tới sự cố thật. Tuy nhiên, giới hạn quyền giúp giảm **tác động tiềm tàng** nếu có sai sót, lỗi code hoặc credential bị lộ.

### 2.2. Phân biệt quyền kỹ thuật và nhu cầu nghiệp vụ

Có khả năng kết nối database không có nghĩa cần quyền đọc toàn bộ bảng. Có thể chạy một tác vụ build không có nghĩa CI runner cần credential production. Có tài khoản quản trị hệ thống không có nghĩa luôn được đọc nội dung riêng tư của mọi khách.

Quyền phải được **phân rã theo tác vụ**; quyền admin nếu cần phải có cơ chế riêng với phạm vi, điều kiện và audit phù hợp.

## 3. Mô hình hóa quyền truy cập

Một mô hình quyết định tổng quát:

~~~text
decision = authorize(
    subject,
    object,
    action,
    purpose,
    recordScope,
    fieldSet,
    context,
    time
)
~~~

Đầu ra nên phân biệt:

- **DENY:** không cho phép hành động.
- **ALLOW:** cho phép thao tác trong phạm vi đã xác minh.
- **ALLOW_WITH_PROJECTION:** chỉ trả những field được phép.
- **ALLOW_MASKED/DERIVED:** chỉ trả giá trị được giảm chi tiết hoặc che theo policy.
- **REQUIRE_APPROVAL/JIT:** chưa cho phép ngay; cần workflow và điều kiện bổ sung.
- **ERROR/INDETERMINATE:** thiếu dữ kiện đáng tin cậy; phải xử lý theo quy tắc an toàn.

**ALLOW** không nên có nghĩa trả toàn bộ entity. Quyết định phải chỉ rõ dữ liệu và thao tác được phép.

### 3.1. Subject

Có thể là:

- Người dùng cuối truy cập hồ sơ của chính họ.
- Nhân viên hỗ trợ theo ticket được phân công.
- Nhân viên tài chính xử lý một giao dịch.
- Đối tác giao hàng xử lý một đơn.
- Workload báo cáo chỉ đọc aggregate.
- Job retention chỉ có quyền xóa những trường đủ điều kiện.
- Quản trị viên xử lý sự cố trong phạm vi được phê duyệt.
- Công cụ AI/automation nhận một tập context đã được duyệt.

Một **service account** cũng là một chủ thể cần quản trị. Không dùng tài khoản dùng chung không xác định được workload nếu có phương án định danh và phân quyền cụ thể hơn.

### 3.2. Object và action

Object có thể là row, field, file, document, ticket, event, report hoặc bản snapshot. Action có thể gồm **READ, CREATE, UPDATE, DELETE, SHARE, EXPORT, DERIVE, RESTORE, GRANT_ACCESS**.

Quyền **READ_ONE** khác **READ_BULK**. Quyền **VIEW_MASKED** khác **EXPORT_RAW**. Quyền **CREATE** không kéo theo **UPDATE_OWNER** hay **DELETE_AUDIT**.

### 3.3. Context

Điều kiện có thể bao gồm:

- Đơn có đang ở trạng thái giao không?
- Người đó có được phân công ticket hay order không?
- Tài khoản có đang bị tạm khóa/thu hồi không?
- Mục đích xử lý có đang được phê duyệt không?
- Bên nhận có nằm trong hợp đồng và phạm vi được xác định?
- Workload có đang ở môi trường đúng không?
- Quyền tạm thời có còn hiệu lực không?
- Yêu cầu bulk export có phê duyệt bổ sung chưa?

Context phải lấy từ **nguồn tin cậy phía server**, không chỉ từ các trường do client tự khai.

## 4. Các mô hình RBAC, ABAC và ReBAC

Không có một mô hình phân quyền nào tự động giải quyết tất cả trường hợp.

### 4.1. RBAC — Role-Based Access Control

**RBAC** cấp quyền dựa trên vai trò.

Ví dụ:

| Role | Quyền đề xuất |
|---|---|
| CUSTOMER | Xem một số dữ liệu đơn thuộc chính tài khoản của mình |
| DELIVERY_PARTNER | Đọc thông tin giao đúng các đơn được giao |
| SUPPORT_AGENT | Xem dữ liệu ticket được phân công |
| FINANCE_OPERATOR | Đối chiếu tham chiếu thanh toán theo nhiệm vụ |
| REPORTING_WORKLOAD | Đọc view/dataset tổng hợp |
| SECURITY_AUDITOR | Đọc metadata/audit được phép, không mặc định toàn bộ dữ liệu khách |

**Ưu điểm:** dễ hiểu, thuận lợi cho các nhiệm vụ ổn định.

**Giới hạn:** một role như **SUPPORT_AGENT** không trả lời nhân viên đó được xem **ticket nào**, trường nào, đến khi nào.

### 4.2. ABAC — Attribute-Based Access Control

**ABAC** đưa thuộc tính của chủ thể, dữ liệu, thao tác và môi trường vào quyết định.

Ví dụ:

~~~text
ALLOW READ shipping_address
IF subject.role == DELIVERY_PARTNER
AND subject.partner_id == order.assigned_partner_id
AND order.status IN [DISPATCHED, IN_DELIVERY]
AND purpose == PHYSICAL_DELIVERY
AND temporary_access.is_valid
~~~

Điều kiện chỉ mang tính minh họa. Một thiết kế thực tế phải xác định rõ trạng thái đơn, cách kiểm chứng assignment và giới hạn bên nhận.

**Ưu điểm:** linh hoạt theo bối cảnh, field và thời gian.

**Giới hạn:** nhiều điều kiện dễ khó kiểm toán nếu thiếu catalog, policy version, test và chủ sở hữu.

### 4.3. ReBAC — Relationship-Based Access Control

**ReBAC** dựa vào quan hệ: người dùng **sở hữu**, **được phân công**, **thuộc tổ chức** hoặc **tham gia** một tài nguyên.

Ví dụ:

~~~text
support_agent -> assigned_to -> ticket_42
delivery_partner -> assigned_to -> shipment_123
customer -> owns -> order_567
~~~

Một quan hệ **owns** cũng cần xác minh. Đừng tin giá trị owner_id do client tự gửi trong request khi dùng nó để quyết định cấp quyền.

### 4.4. Kết hợp các mô hình

Một chính sách tốt có thể dùng:

**RBAC (vai trò) + ReBAC (quan hệ) + ABAC (trạng thái/thời gian/nhãn) + purpose-based restriction**.

Ví dụ một delivery partner cần:

- Có vai trò phù hợp.
- Được phân công đơn.
- Đơn còn ở giai đoạn nhiệm vụ cần địa chỉ.
- Được phép thực hiện hành động READ_DELIVERY_DESTINATION.
- Chỉ nhận các field cần thiết.
- Không thực hiện bulk export hoặc đọc history ngoài nhiệm vụ.

Không cần chọn một từ viết tắt làm giải pháp duy nhất. Chất lượng nằm ở **tính đúng, khả năng kiểm chứng và thực thi**.

## 5. Deny by default và giới hạn quyền ngay từ thiết kế

### 5.1. Mặc định từ chối khi thiếu căn cứ

Một field mới chưa có label hoặc purpose rule không nên tự trở thành PUBLIC hay có thể export.

Quy tắc cơ sở:

~~~text
If actor identity cannot be verified -> DENY
If asset or field policy is missing -> DENY/REVIEW
If purpose is unapproved -> DENY
If record does not belong to actor's allowed scope -> DENY
If operation exceeds permission -> DENY
If temporary grant has expired -> DENY
If required authorization context is unavailable -> DENY_OR_SAFE_DEGRADED_MODE
~~~

Trong dịch vụ quan trọng, cần thiết kế xử lý lỗi sao cho không tạo downtime không cần thiết; nhưng không được **fail open** ở dữ liệu nhạy cảm chỉ để tránh lỗi policy service.

### 5.2. Quyền không kế thừa vô điều kiện

- Được xem order summary không có nghĩa được xem payment details.
- Được xem một ticket không có nghĩa được xuất mọi ticket.
- Được sửa trạng thái giao hàng không có nghĩa được sửa địa chỉ sau thời điểm khóa.
- Được đọc metadata nhãn không có nghĩa được đọc dữ liệu nguồn.
- Có quyền restore backup không có nghĩa được export hồ sơ khách cho phân tích.
- Có quyền quản trị CI không tự có quyền dùng secret production.

Quyền nên được biểu diễn thành **operation cụ thể**, tránh dùng duy nhất vai trò **ADMIN** ở mọi tầng.

### 5.3. Quyền read khác quyền export

Một màn hình cho phép xem 10 bản ghi không đồng nghĩa người đó cần quyền:

- Tải CSV hàng triệu bản ghi.
- Gọi API phân trang không giới hạn.
- Tải file attachment hàng loạt.
- Tạo export chạy nền và gửi link công khai.
- Chia sẻ dữ liệu sang bên thứ ba.
- Sao chép dữ liệu sang môi trường thử nghiệm.

**Bulk export** thường có tác động riêng, cần giới hạn query, phạm vi, lượng dữ liệu, kênh và phê duyệt phù hợp.

## 6. Ma trận least privilege cho hệ thống đơn hàng

Giả sử ứng dụng có các dữ liệu:

~~~text
orders(
  order_id,
  customer_id,
  product_group,
  order_status,
  customer_email,
  recipient_phone,
  shipping_address,
  payment_reference,
  support_note,
  created_at,
  completed_at
)
~~~

Các vai trò và tác vụ cần tách biệt.

| Chủ thể | Purpose | Bản ghi được phép | Field/biểu diễn cần | Không được mặc định |
|---|---|---|---|---|
| **Customer** | Xem đơn của mình | Đơn gắn tài khoản đã xác minh | Summary, địa điểm giao theo UX được duyệt | Đơn của khách khác |
| **Delivery Partner** | Giao được phân công | Đơn đang thuộc nhiệm vụ | Nơi nhận, kênh liên hệ khi cần | Payment, support_note, lịch sử khách |
| **Support Agent** | Xử lý ticket | Ticket/đơn thuộc assignment | Trạng thái và dữ liệu liên quan vụ việc | Toàn bộ DB hoặc thông tin không liên quan |
| **Finance Operator** | Đối chiếu thanh toán | Giao dịch trong phạm vi | Payment reference, số tiền/trạng thái nếu cần | Địa chỉ nhà, note tự do |
| **Analytics Workload** | Báo cáo theo vùng/kỳ | View/aggregate được duyệt | Region, period, count | Raw contact/location |
| **SRE/Operator** | Vận hành hạ tầng | Metadata kỹ thuật cần | Health, error codes, trace theo quyền | Raw PII trong log, secret bản rõ |
| **Retention Worker** | Xử lý vòng đời | Asset đủ điều kiện theo policy | Thao tác hạn chế/xóa | Đọc/xuất rộng tùy ý |
| **External Vendor** | Nhiệm vụ hợp đồng được duyệt | Đúng tập hợp đã giao | Contract hoặc field allowlist | Clone toàn bộ dữ liệu |

### 6.1. Data owner cần phê duyệt những gì?

- Danh mục và mức nhạy cảm của field.
- Mục đích sử dụng và sự cần thiết theo người nhận.
- Phạm vi bản ghi, điều kiện và thời gian truy cập.
- Cách che/bỏ/biến đổi đầu ra.
- Luồng xuất và retention sau khi nhận.
- Quy tắc cấp quyền khẩn cấp và kiểm chứng.

Các hàng trong bảng là **hướng thiết kế của ví dụ học tập**, không phải tuyên bố rằng những quyền đó được phép theo quy định ở một tổ chức cụ thể.

### 6.2. Một field, nhiều biểu diễn

Với customer_email, có thể có:

- **OMIT:** báo cáo không cần.
- **MASK:** nhân viên cần xác nhận một phần kênh liên hệ.
- **RAW:** dịch vụ gửi email được duyệt xử lý đúng mục đích.
- **REFERENCE:** một hệ thống chỉ cần mã liên kết tới dịch vụ thông báo.

**Ít dữ liệu hơn** thường tốt hơn **cấp quyền xem rồi che trên UI**. Quyết định projection phải được áp ở server trước khi trả response hoặc phát event.

## 7. Field-level và record-level access phải phối hợp

### 7.1. Field-level access

Field-level restriction giới hạn cột/thuộc tính của dữ liệu.

Ví dụ reporting service cần **product_group, order_day, count**, không cần email hoặc địa chỉ nguồn. Nếu toàn bộ entity được serialize, field label sẽ không có tác dụng nếu không có enforcement.

### 7.2. Record-level access

Record-level restriction giới hạn các bản ghi mà chủ thể có thể truy cập.

Một delivery partner dù được phép đọc shipping_address cũng không được lấy:

~~~text
GET /orders/another-partners-order/shipping-address
~~~

Đổi order_id trong URL hoặc body để xem dữ liệu người khác là một dạng nguy cơ **Broken Object Level Authorization (BOLA)/IDOR**.

### 7.3. Bốn tổ hợp cần kiểm soát

| | Bản ghi đúng scope | Bản ghi ngoài scope |
|---|---|---|
| **Field được phép** | Có thể cho phép theo purpose và trạng thái | **DENY** |
| **Field không được phép** | **DENY/OMIT/MASK** theo policy | **DENY** |

Nếu chỉ kiểm tra role và field nhưng không kiểm tra ownership/assignment, một user có thể truy cập **đúng field nhưng sai người**.

### 7.4. Không tin record scope do client tự khai

Request:

~~~json
{
  "order_id": "DEMO_ORDER_123",
  "purpose": "PHYSICAL_DELIVERY",
  "partner_id": "PARTNER_A"
}
~~~

Các giá trị do client gửi chỉ là **dữ liệu đầu vào**. Backend phải tra cứu assignment của **DEMO_ORDER_123**, xác thực danh tính partner và trạng thái tác vụ từ nguồn đáng tin cậy.

## 8. Purpose-based access và data necessity

Một chủ thể có thể có quyền kỹ thuật để đọc field nhưng chưa chắc **cần dùng field cho mục đích của request hiện tại**.

### 8.1. Ma trận purpose–field

| Field | PHYSICAL_DELIVERY | ORDER_NOTIFICATION | OPERATIONS_REPORT | INCIDENT_DIAGNOSTICS |
|---|---|---|---|---|
| shipping_address | Theo đơn được giao | Không cần | Derived zone only nếu cần | Không log raw |
| recipient_phone | Có điều kiện | Theo kênh được chọn nếu cần | Không cần | Không log raw |
| customer_email | Không mặc định cần | Theo nhiệm vụ | Không cần raw | Không log raw |
| payment_reference | Không cần | Thường không cần | Chỉ khi báo cáo đã duyệt | Không log raw |
| product_group | Có thể cần tùy nhiệm vụ | Có thể cần mô tả đơn | Có thể tổng hợp | Có thể dùng metadata tối thiểu |
| support_note | Không mặc định cần | Không cần | Không cần | Không log raw |

**Necessity** có thể là REQUIRED, CONDITIONAL, DERIVED_ONLY hoặc NOT_NECESSARY theo mục đích. Nhãn sensitivity không tự biến trường thành cần thiết.

### 8.2. Purpose không phải “mật khẩu” của quyền

Không chấp nhận client tự gửi:

~~~json
{
  "purpose": "AUDIT",
  "export_all_customers": true
}
~~~

rồi cấp quyền chỉ vì chuỗi purpose nghe hợp lệ. Purpose cần được liên kết tới **workflow, ứng dụng, nhiệm vụ và phê duyệt có thể xác minh**.

### 8.3. Hạn chế dùng lại sau khi nhiệm vụ kết thúc

Một nhân viên trước đây được phân công xử lý đơn không được tiếp tục truy cập mọi thông tin của khách sau khi assignment kết thúc, trừ khi có nhiệm vụ hoặc căn cứ khác đã xác định.

**Giữ dữ liệu hợp lệ** không đồng nghĩa **duy trì mọi quyền truy cập từng được cấp**.

## 9. Kết nối nhãn dữ liệu với least privilege

Data labeling giúp policy engine biết một field thuộc loại nào và cần bảo vệ thế nào.

### 9.1. Metadata tham khảo

~~~yaml
asset_id: commerce.orders.shipping_address
asset_type: FIELD
data_category: PERSONAL_LOCATION
classification: CONFIDENTIAL
data_owner: order_data_owner
label_review_state: NEEDS_REVIEW
purpose_rules:
  - purpose_id: PHYSICAL_DELIVERY
    necessity: CONDITIONAL
    allowed_actions: [READ_ASSIGNED_ORDER]
    allowed_subject_types: [FULFILLMENT_SERVICE, ASSIGNED_DELIVERY_PARTNER]
    record_scope: ASSIGNED_ACTIVE_ORDER
    allowed_representation: RAW_ONLY_WHEN_NEEDED
  - purpose_id: OPERATIONS_REPORT
    necessity: DERIVED_ONLY
    allowed_subject_types: [APPROVED_REPORTING_WORKLOAD]
    allowed_representation: APPROVED_DELIVERY_ZONE_AGGREGATE
    raw_field_export_allowed: false
  - purpose_id: INCIDENT_DIAGNOSTICS
    necessity: NOT_NECESSARY
    raw_field_export_allowed: false
access_policy_id: ORDER_ADDRESS_ACCESS_V1
retention_policy_id: ORDER_ADDRESS_RETENTION_V1
review_triggers:
  - NEW_CONSUMER
  - NEW_PURPOSE
  - ROLE_CHANGE
  - SCHEMA_CHANGE
  - CLASSIFICATION_CHANGE
  - CONTRACT_END
~~~

Đây là **schema minh họa**, không phải định nghĩa policy được thực thi tự động. **NEEDS_REVIEW** nghĩa là chưa được tự suy ra quyền. Các ID phải được gắn tới quy tắc và quyết định đã duyệt trong hệ thống thật.

### 9.2. Vì sao không chỉ dùng classification?

Hai field đều có thể CONFIDENTIAL:

- **shipping_address** cần cho giao đúng đơn.
- **payment_reference** cần cho đối chiếu thanh toán.

Nếu policy chỉ ghi “role nào được xem CONFIDENTIAL”, hai hệ thống có thể nhận dữ liệu của nhau ngoài mục đích. Cần xét **category, purpose, operation, field, record scope và recipient**.

### 9.3. Nhãn của dữ liệu dẫn xuất

Một BI dataset chứa **số đơn theo vùng/tuần** có thể được đánh giá mức khác so với địa chỉ gốc. Nhưng nếu mỗi vùng chỉ có một đơn hoặc dataset giữ order_id, kết quả vẫn có thể suy ra thông tin cá nhân.

**Không hạ nhãn và mở quyền** chỉ vì đã thực hiện hashing, masking hay aggregation mà chưa đánh giá bối cảnh.

## 10. Kiến trúc enforcement nhiều lớp

Least privilege không được đặt ở một nút UI duy nhất.

~~~mermaid
flowchart LR
    U["User/Workload"] --> ID["Identity + Authentication"]
    ID --> API["API Gateway / BFF"]
    API --> PEP["Policy Enforcement Point"]
    PEP --> PDP["Policy Decision: actor, purpose, resource, context"]
    PDP --> CAT["Data Catalog + Approved Labels"]
    PDP --> ASS["Ownership / Assignment Registry"]
    PDP --> PUR["Purpose + Access Policy"]
    PEP --> S["Domain Service"]
    S --> DB[("Scoped Database / View")]
    S --> EV["Minimal Event Contracts"]
    S --> LG[("Filtered Logs / Traces")]
    DB --> AGG["Controlled Aggregation"]
    AGG --> BI[("Approved Reporting Dataset")]
    DB --> BK[("Protected Backup")]
    S --> VEN["Assigned External Recipient"]
~~~

### 10.1. Policy Enforcement Point và Policy Decision Point

- **PEP**: vị trí chặn/giới hạn một hành động, ví dụ middleware, method authorization, database view hoặc export worker.
- **PDP**: thành phần đánh giá quyết định theo chính sách và dữ kiện đáng tin cậy.
- **PIP/attribute sources**: nguồn thuộc tính như identity, assignment, policy, owner, trạng thái đơn.
- **Catalog**: nơi mô tả category, classification, purpose và các quy tắc đã được duyệt.

Việc phân tách logic giúp kiểm tra được policy, nhưng **không bắt buộc** tổ chức phải dùng một sản phẩm hay một service trung tâm riêng. Một ứng dụng nhỏ vẫn có thể thực thi đúng bằng code rõ ràng và test.

### 10.2. Không coi mạng nội bộ là điều kiện đủ

Ngay cả khi service chạy cùng cluster hoặc VPC, cần xác thực workload và giới hạn quyền. Một pod hoặc tài khoản bị lộ không nên được đọc mọi bí mật và bảng dữ liệu.

### 10.3. Phòng vệ khi một lớp bị vượt qua

Một API có thể kiểm tra quyền theo đơn, đồng thời reporting DB role chỉ được SELECT từ view tổng hợp. Khi một developer vô tình thêm field vào DTO, **contract test hoặc quyền database** có thể giúp phát hiện/giảm rủi ro.

Không giả định một lớp luôn đủ, nhất là ở dữ liệu nhạy cảm hoặc bulk export.

## 11. Ví dụ thực thi tại API và Spring Boot

### 11.1. Không serialize entity trực tiếp

Anti-pattern:

~~~java
// Minh họa điều cần tránh khi endpoint chỉ có tác vụ "xem tóm tắt".
@GetMapping("/orders/{id}")
public OrderEntity getOrder(@PathVariable String id) {
    return orderRepository.findById(id).orElseThrow();
}
~~~

Lỗi thiết kế tiềm ẩn:

- Chưa thể hiện **authorization** theo order ownership/assignment.
- Trả trực tiếp entity có thể lộ field không cần khi schema thay đổi.
- Không phân biệt view cho khách, hỗ trợ, đối tác hay báo cáo.
- Nếu chỉ kiểm tra role CUSTOMER, vẫn có thể mắc BOLA với ID của người khác.

### 11.2. DTO theo mục đích

~~~java
record OrderSummaryResponse(
    String orderId,
    String status,
    String productGroup
) {}

record AssignedDeliveryResponse(
    String orderId,
    String destination,
    String contactChannel
) {}
~~~

DTO giảm những field có thể được trả, nhưng **chưa tự giải quyết record-level authorization**. Cần kết hợp chính sách kiểm tra.

### 11.3. Service được phân quyền theo assignment

~~~java
// Pseudocode Java/Spring-style minh họa.
// Chưa bao gồm repository implementation, transaction, exception handling.
public AssignedDeliveryResponse readAssignedDelivery(
        AuthenticatedActor actor,
        String orderId) {

    Order order = orderRepository.findById(orderId)
        .orElseThrow(NotFoundException::new);

    boolean authorized =
        actor.isDeliveryWorkload()
        && assignmentService.isAssignedAndActive(actor.subjectId(), orderId)
        && order.isInDeliveryPhase()
        && purposePolicy.permits(
            actor, "PHYSICAL_DELIVERY",
            "READ_DELIVERY_DESTINATION", order);

    if (!authorized) {
        throw new AccessDeniedException("Not authorized");
    }

    return new AssignedDeliveryResponse(
        order.id(),
        order.deliveryDestinationForAssignedParty(),
        order.necessaryContactChannel()
    );
}
~~~

Đây là **pseudocode**, không dùng nguyên văn như code production. Trong thực tế cần xử lý truy vấn, scope đa tenant, dữ liệu race giữa check và use, logging không rò nội dung và các trường hợp trạng thái đơn thay đổi.

### 11.4. Cân nhắc tránh tải dữ liệu không cần

Trong ví dụ trên, repository đọc toàn bộ Order object rồi mới tạo DTO. Ở hệ thống nhạy cảm, có thể thiết kế query trả **chỉ trường được phép và bản ghi đã scoped**.

Ví dụ:

~~~text
lookupAssignedDelivery(
    authenticatedPartnerId,
    requestedOrderId,
    currentActiveAssignment,
    approvedFieldProjection
)
~~~

Hạn chế dữ liệu ngay tại query có thể giảm việc bản rõ lan vào bộ nhớ, debug log hoặc mappers không cần thiết.

### 11.5. Method security và quyền nghiệp vụ

Spring Security có thể kiểm tra vai trò/quyền tại endpoint hoặc method. Tuy nhiên một annotation như **hasRole('SUPPORT')** không đủ nếu cần biết **ticket nào được phân công** hoặc field nào được xem.

Cần kết hợp method guard với kiểm tra nghiệp vụ ở service/query và test qua các đường truy cập khác.

### 11.6. Response lỗi cũng phải hạn chế dữ liệu

Không trả:

~~~json
{
  "error": "Access denied",
  "requested_order": {
    "id": "DEMO_ORDER",
    "customer_email": "test@example.invalid",
    "shipping_address": "DEMO_ADDRESS"
  }
}
~~~

Thông báo lỗi không nên chứa bản rõ mà người gọi **không có quyền xem**. Việc trả 403/404 cũng cần thiết kế nhất quán để không tiết lộ sự tồn tại của tài nguyên ngoài phạm vi khi điều đó là rủi ro.

## 12. Thực thi tại database

### 12.1. Column privilege và view

Ví dụ schema:

~~~sql
CREATE TABLE orders (
    order_id VARCHAR(64) PRIMARY KEY,
    product_group VARCHAR(80) NOT NULL,
    order_status VARCHAR(32) NOT NULL,
    customer_email VARCHAR(254),
    shipping_address TEXT,
    payment_reference VARCHAR(128)
);
~~~

Reporting workload chỉ cần tổng hợp:

~~~sql
CREATE VIEW order_reporting_summary AS
SELECT product_group, order_status, COUNT(*) AS order_count
FROM orders
GROUP BY product_group, order_status;
~~~

Ý định phân quyền (cú pháp cụ thể thay đổi theo hệ DB):

~~~sql
-- Pseudocode SQL minh họa: role, schema và quyền
-- phải được cấu hình theo hệ quản trị dữ liệu thực tế.
REVOKE ALL ON orders FROM reporting_role;
GRANT SELECT ON order_reporting_summary TO reporting_role;
~~~

Một view tổng hợp **không tự đủ an toàn** nếu reporting_role vẫn có quyền đọc bảng nguồn qua role khác, có thể đổi định nghĩa view hoặc quyền owner cho phép bypass.

### 12.2. Row-Level Security (RLS)

RLS có thể ràng buộc bản ghi theo tenant hoặc assignment khi database hỗ trợ. Tuy nhiên:

- Cần kiểm tra owner/admin role có thể **bypass** chính sách không.
- Thuộc tính tenant/actor phải đến từ danh tính đáng tin cậy.
- Tránh dùng một session variable mà client có thể tự đặt để chọn tenant khác.
- Với connection pool, thuộc tính context phải được **reset và scoped đúng transaction** để không rò giữa request.
- Kiểm tra cả SELECT, UPDATE, DELETE, INSERT, view và function.
- Test nhiều tenant, role, service account và đường direct SQL.

Không khẳng định **bật RLS** là đã giải quyết field-level protection hoặc mục đích xử lý; thường vẫn cần view/projection và policy nghiệp vụ.

### 12.3. Read-only khác với ít dữ liệu

Cấp role **SELECT** toàn bộ bảng không gây sửa dữ liệu nhưng vẫn có thể cho phép trích xuất dữ liệu nhạy cảm. Least privilege gồm **bề rộng và số lượng dữ liệu**, không chỉ phân biệt đọc/ghi.

### 12.4. Query ngăn BOLA ngay tại tầng dữ liệu

Một query có thể lấy bản ghi với điều kiện **order_id + owner/tenant/assignment** trong cùng thao tác, thay vì đọc toàn bộ rồi kiểm tra muộn.

Nhưng nếu assignment có thể thay đổi đồng thời, cần cân nhắc transaction, isolation và tính nhất quán của quyết định truy cập.

## 13. Event-driven architecture và access minimization

### 13.1. Không phát toàn bộ entity cho mọi consumer

Anti-pattern:

~~~json
{
  "event_type": "OrderCreated",
  "order": {
    "order_id": "DEMO_ORDER",
    "customer_email": "test@example.invalid",
    "shipping_address": "DEMO_ADDRESS",
    "payment_reference": "DEMO_PAYMENT",
    "support_note": "DEMO_NOTE"
  }
}
~~~

Nếu inventory consumer chỉ cần biết có đơn mới, payload quá rộng.

Phiên bản theo nhiệm vụ:

~~~json
{
  "event_type": "OrderCreated",
  "schema_version": 2,
  "order_reference": "DEMO_ORDER",
  "state": "CREATED"
}
~~~

### 13.2. Event consumer cũng cần quyền

Ngay cả event tối thiểu vẫn có thể nhạy cảm khi chứa định danh có thể liên kết. Cần:

- Topic/subscription permission theo workload.
- Consumer identity riêng, không chia sẻ credential chung.
- Chỉ publish field được duyệt cho mục đích event.
- Giới hạn replay và quyền đọc lịch sử.
- Quản lý DLQ, retries và event archive như những bản sao dữ liệu.
- Kiểm tra schema evolution để trường mới không tự xuất.

**Encryption in transit** không giải quyết việc consumer được nhận dữ liệu vượt nhu cầu.

### 13.3. Chặn rò qua fan-out

Một message được phát cho mười consumer khiến dữ liệu xuất hiện ở mười bề mặt xử lý, có thể kéo theo log và backup riêng. Vì vậy **data minimization ở payload** và **least privilege ở subscription** phải phối hợp.

## 14. Least privilege cho service account và workload

Quyền của con người và quyền của hệ thống đều cần được quản trị.

### 14.1. Scope tối thiểu theo workload

| Workload | Quyền cần xem | Quyền nên tránh theo nhiệm vụ đã nêu |
|---|---|---|
| **Notification Service** | Đọc kênh liên hệ cần cho thông báo được phép | Toàn bộ hồ sơ thanh toán và địa chỉ |
| **Fulfillment Service** | Đọc/sửa dữ liệu giao của đơn đang xử lý | Xuất mọi lịch sử người dùng |
| **Reporting Job** | Đọc view/dataset tổng hợp | SELECT trực tiếp raw customer table |
| **Retention Worker** | Đánh giá và xử lý dữ liệu đủ điều kiện theo policy | Đọc/xuất tùy ý mọi dữ liệu |
| **CI Build Runner** | Đọc source và dependency phục vụ build | Secret production không liên quan |
| **Deployment Runner** | Triển khai artifact vào môi trường xác định | Quyền admin toàn tổ chức |
| **Backup Agent** | Đọc dữ liệu phục vụ sao lưu theo chính sách | Export dùng lại cho analytics |
| **Monitor** | Chỉ số kỹ thuật và health | Raw PII, token, password |

### 14.2. Không dùng credential cố định quá rộng khi có phương án tốt hơn

Có thể dùng workload identity, token ngắn hạn hoặc cơ chế cấp quyền động nếu hạ tầng hỗ trợ. Dù dùng cách nào cần:

- Xác thực nguồn cấp và đối tượng nhận.
- Giới hạn scope và thời hạn.
- Quản lý secret bằng hệ chuyên trách khi phù hợp.
- Không commit credential vào source code.
- Không in token vào CI log, trace hoặc error response.
- Có quy trình rotate/revoke và kiểm thử thu hồi.
- Giới hạn môi trường production/test để tránh cấp chéo.

**Token ngắn hạn** giảm cửa sổ lạm dụng nhưng không tự khắc phục permission scope quá rộng.

### 14.3. OAuth scope không phải toàn bộ kiểm tra quyền

Một access token có scope **orders.read** có thể cho phép gọi API đọc đơn, nhưng backend vẫn phải kiểm tra **order nào và field nào** được phép. Không dùng một scope chung để bỏ qua kiểm tra tenant, assignment và purpose.

### 14.4. CI/CD và untrusted code

Một job chạy code từ pull request hoặc nguồn không tin cậy không nên tự được cấp secret/release permission giống job phát hành production. Cần tách runner, credential scope, artifact, repo permission và đường triển khai tùy rủi ro.

Một secret đã bị lộ qua CI không được coi là an toàn chỉ vì pipeline sau đó đã dừng. Cần đánh giá **revoke/rotate**, log và bản sao theo quy trình.

## 15. Quyền theo thời gian: JIT, JEA và temporary elevation

### 15.1. Just-in-Time (JIT) access

**JIT access** cấp quyền trong khoảng thời gian cần cho tác vụ, thay vì giữ quyền thường trực.

Ví dụ một SRE cần quyền đọc metadata production để chẩn đoán lỗi trong một khoảng giới hạn. Quyền có thể được cấp sau review, tự hết hạn và có audit.

### 15.2. Just Enough Administration (JEA)

Ý tưởng JEA là cung cấp **đúng thao tác quản trị cần thiết**, thay vì toàn bộ quyền superuser.

Ví dụ:

- Cho phép chạy một công cụ xem trạng thái backup.
- Không cấp quyền tải bản backup chứa dữ liệu khách.
- Cho phép retry job xóa thất bại.
- Không cho phép thay đổi chính sách retention nếu không có thẩm quyền.

### 15.3. Temporary elevation phải có tiêu chí

| Thuộc tính | Mục đích |
|---|---|
| requester | Ai yêu cầu? |
| approver | Ai có thẩm quyền duyệt? |
| purpose/ticket | Nhiệm vụ cụ thể |
| scope | Tài nguyên, field, tenant, operation |
| start/end | Thời điểm có hiệu lực và hết hạn |
| conditions | Môi trường hoặc kiểm soát bổ sung |
| logging/evidence | Bằng chứng cấp và sử dụng |
| revocation | Cách thu hồi trước hạn |
| post-review | Xem quyền đã dùng có đúng phạm vi không |

**JIT không có nghĩa ai cũng được tự cấp quyền admin trong một giờ.** Quyết định phải dựa trên identity, purpose và quy trình phê duyệt phù hợp.

## 16. Break-glass và truy cập khẩn cấp

Đôi khi sự cố nghiêm trọng khiến quy trình thông thường không đáp ứng kịp. **Break-glass** là cơ chế ngoại lệ có kiểm soát để phục vụ khôi phục hoặc xử lý khẩn cấp, không phải role admin vĩnh viễn.

### 16.1. Nguyên tắc

1. Xác định loại tình huống được phép kích hoạt.
2. Tách credential/đường cấp quyền khẩn cấp khỏi luồng thông thường.
3. Giới hạn tài nguyên, thao tác và thời gian nếu có thể.
4. Ghi lý do và bằng chứng sử dụng.
5. Cảnh báo và review sau sự kiện.
6. Thu hồi quyền/rotate credential khi cần.
7. Không cho dùng break-glass để truy cập dữ liệu chỉ vì thiếu phê duyệt thông thường.

### 16.2. Quyền khẩn cấp vẫn cần giảm dữ liệu

Nếu cần khôi phục dịch vụ, admin có thể chỉ cần health, trạng thái replication và thông tin cấu hình; không mặc định cần tải toàn bộ hồ sơ khách.

**Truy cập khẩn cấp** không xóa bỏ mục đích, trách nhiệm hoặc nghĩa vụ bảo vệ dữ liệu.

## 17. Separation of duties và ngăn quyền nguy hiểm khi kết hợp

Một người có quyền:

- Tự tạo yêu cầu cấp quyền.
- Tự phê duyệt yêu cầu.
- Tự xuất dữ liệu.
- Tự xóa audit log.

sẽ tạo rủi ro cao vì không có cơ chế kiểm soát độc lập.

### 17.1. Ví dụ tách vai trò

| Hành động | Vai trò đề xuất | Kiểm soát độc lập |
|---|---|---|
| Đề xuất chia sẻ dataset | Business Requester | Data Owner review |
| Phê duyệt purpose và field | Data Owner + vai trò chuyên môn khi cần | Decision history |
| Tạo role/grant | IAM/Platform Operator | Không tự chứng minh quyền dữ liệu |
| Thực thi export | Approved Export Service | Allowlist, scope, audit |
| Review access log | Security/Audit phù hợp | Quyền chỉ đọc/giới hạn |
| Thay retention policy | Data Governance Owner | Versioning, approval và test |
| Chạy purge | Lifecycle Workload | Không tự hạ hold hay đổi policy |

Không cần thiết kế thủ tục nhiều tầng cho mọi thao tác nhỏ; hãy phân tách phù hợp với **tác động và khả năng lạm dụng**.

### 17.2. Quyền sửa policy nguy hiểm không kém quyền đọc dữ liệu

Một actor không có SELECT trực tiếp nhưng có thể sửa policy để cấp quyền cho mình vẫn có thể gián tiếp lấy dữ liệu. Cần bảo vệ cả **quyền quản trị IAM, catalog, policy và approval workflow**.

## 18. Truy cập dữ liệu trong BI, analytics và export

BI thường làm phát sinh **quyền rộng theo tập dữ liệu**, nhất là khi người phân tích muốn tự do viết SQL.

### 18.1. Đọc aggregate thay vì bản rõ

Giả sử chỉ cần số đơn theo nhóm và tuần:

~~~sql
SELECT
    product_group,
    DATE_TRUNC('week', completed_at) AS report_week,
    COUNT(*) AS order_count
FROM approved_reporting_source
GROUP BY product_group, DATE_TRUNC('week', completed_at);
~~~

Cú pháp DATE_TRUNC và các quyền phụ thuộc database. Workload báo cáo nên được cấp quyền vào **dataset/view được duyệt**, không mặc định đọc bảng có email và địa chỉ gốc.

### 18.2. Bảo vệ derived dataset

Dù là aggregate, cần đánh giá:

- Nhóm có quá nhỏ và dễ suy ra cá nhân không?
- Có order_id/user_id hoặc vùng quá chi tiết không?
- Dataset có thể JOIN để nhận diện lại không?
- Có quyền drill-down quay lại bản rõ không?
- Có thể tải file hàng loạt hay share link ra ngoài không?

Một báo cáo được xem qua dashboard không đồng nghĩa người xem cần quyền tải dữ liệu nguồn.

### 18.3. Giới hạn notebook và tài khoản phân tích

Notebook có thể chứa query, output cell, file CSV và token; quyền đọc source khác quyền xuất kết quả. Nên có:

- Dataset quyền tối thiểu.
- Workspace/role theo nhóm.
- Không lưu credential trong notebook.
- Quyền tạo export và chia sẻ file được quản lý riêng.
- Retention và xóa output/artifact theo purpose.
- Review khi thêm nguồn, purpose hoặc người nhận mới.

## 19. Log, trace và dữ liệu kiểm toán

Least privilege áp dụng cả **người ghi** và **người đọc log**.

### 19.1. Giảm nội dung tại nguồn

Mặc định log có thể chỉ cần:

~~~json
{
  "event_type": "ORDER_ACCESS_DECISION",
  "actor_reference": "DEMO_ACTOR",
  "resource_reference": "DEMO_ORDER",
  "action": "READ_DELIVERY_DESTINATION",
  "decision": "DENY",
  "reason_code": "OUT_OF_ASSIGNMENT",
  "occurred_at": "2026-01-01T09:00:00Z"
}
~~~

Không cần địa chỉ, email, token, request body raw hoặc nội dung ticket để ghi rằng một yêu cầu bị từ chối.

### 19.2. Audit metadata vẫn có khả năng nhạy cảm

Actor reference, resource reference và thời điểm có thể liên kết hành vi cá nhân. Vì vậy audit cũng cần:

- Policy về ai được đọc và vì sao.
- Retention theo nghĩa vụ/mục đích.
- Kiểm soát export.
- Bảo vệ tính toàn vẹn.
- Phân quyền sửa/xóa khác với quyền đọc.
- Hạn chế xem log của tenant/người khác khi không cần.

### 19.3. Không đưa dữ liệu bị từ chối vào log

Một request bị chặn có thể vẫn chứa thông tin nhạy cảm. Không ghi toàn bộ request body chỉ để phân tích lý do DENY. Dùng **mã lý do, scope và identifier tối thiểu** đủ cho kiểm toán.

### 19.4. Ngăn log trở thành đường vòng

Nếu UI/API che địa chỉ nhưng APM hay reverse proxy cho nhân viên xem raw request/response, least privilege ở tầng ứng dụng đã bị phá vỡ. Phải xem toàn bộ các sink, log forwarding và tài khoản quan sát.

## 20. Backup, restore và dữ liệu kiểm thử

### 20.1. Quyền backup khác quyền xem dữ liệu

Backup operator cần khả năng sao lưu/khôi phục theo nhiệm vụ. Điều đó không tự trao quyền đọc, giải nén và phân tích mọi hồ sơ khách.

Một số kiểm soát:

- Role backup/restore tách biệt.
- Hạn chế quyền tải snapshot.
- Mã hóa và quản trị khóa đúng scope.
- Quyền tạo môi trường restore được phê duyệt.
- Hạn chế việc dùng backup để tạo test dataset.
- Audit restore và review dữ liệu được phục hồi.

### 20.2. Restore phải tôn trọng chính sách hiện hành

Backup cũ có thể chứa dữ liệu đã bị xóa hoặc bị thu hồi quyền sau thời điểm backup. Khi restore cần **reconcile quyết định deletion/restriction và quyền hiện hành** trước khi dữ liệu được phục vụ lại.

Không xem tính hợp lệ của snapshot là căn cứ mở lại mọi quyền truy cập trước đây.

### 20.3. Non-production không mặc nhiên được đọc production PII

Developer thường cần dữ liệu để kiểm thử. Ưu tiên **synthetic fixtures** mô phỏng cấu trúc và trường hợp biên. Nếu ngoại lệ dùng production-derived data được duyệt, phải giới hạn:

- Field, số bản ghi và nguồn.
- Người và workload được truy cập.
- Môi trường, mạng và thời hạn.
- Chuyển đổi/masking và rủi ro liên kết còn lại.
- Log, artifact, notebook và backup của môi trường test.
- Hành động xóa sau khi kết thúc nhiệm vụ.

Một bản sao test vẫn là tài sản cần phân loại và kiểm soát, không tự trở thành PUBLIC.

## 21. Đối tác và dịch vụ bên ngoài

### 21.1. Chia sẻ tối thiểu theo nhiệm vụ

Đối tác giao hàng có thể cần địa chỉ cho **những đơn thực sự được giao**. Không cần:

- Toàn bộ hồ sơ khách.
- Lịch sử địa chỉ nhiều năm.
- Dữ liệu thanh toán hoặc support note.
- Dữ liệu từ đơn của đối tác khác.
- Quyền tiếp tục truy cập sau khi hợp đồng/tác vụ kết thúc.

### 21.2. Hợp đồng không thay kiểm soát kỹ thuật

Một thỏa thuận bảo mật có thể là điều kiện cần, nhưng vẫn phải thiết kế:

- API scope theo partner/assignment.
- Field allowlist và representation cần thiết.
- Token/certificate riêng theo bên nhận.
- Quyền đọc/hết hạn và revoke.
- Chống truy vấn hàng loạt ngoài mục đích.
- Audit có giới hạn dữ liệu.
- Chính sách lưu/xóa, trả lại và bản sao tại bên nhận theo nghĩa vụ.

Không giả định TLS hay network allowlist đủ để bảo vệ **trường dữ liệu không được phép nhận**.

### 21.3. Định danh workload AI như một recipient

Công cụ AI, coding assistant hoặc external model provider có thể nhận prompt, file, logs hay context. Phải xác định:

- Công cụ được nhận loại dữ liệu nào?
- Có cần bản rõ hay chỉ trích đoạn đã loại dữ liệu nhạy cảm?
- Ai có quyền gọi và cung cấp context?
- Dữ liệu có được lưu hoặc dùng lại theo cấu hình/hợp đồng nào?
- Có quyền truy xuất toàn bộ repository hay chỉ file đang được phép?
- Output và các bản dẫn xuất có thể tiết lộ dữ liệu gì?

Không khẳng định một công cụ cụ thể luôn giữ hoặc luôn xóa dữ liệu nếu chưa xác minh đúng cấu hình. Least privilege ở AI bao gồm **quyền đọc context, quyền gọi tool và phạm vi kết quả được xuất**.

## 22. Vòng đời quyền: cấp, sửa, rà soát và thu hồi

### 22.1. Quy trình cấp quyền

~~~mermaid
flowchart TD
    A["Yêu cầu truy cập"] --> B["Xác minh identity, nhiệm vụ, asset, action"]
    B --> C{"Có purpose/necessity và policy phù hợp?"}
    C -- "Không" --> D["DENY hoặc yêu cầu bổ sung"]
    C -- "Có" --> E["Xác định scope: field, record, time, recipient"]
    E --> F{"Cần phê duyệt bổ sung?"}
    F -- "Có" --> G["Owner/approver xét theo rủi ro"]
    G --> H{"Phê duyệt?"}
    H -- "Không" --> D
    H -- "Có" --> I["Cấp quyền tối thiểu có expiry"]
    F -- "Không" --> I
    I --> J["Enforce + audit + monitor"]
    J --> K["Review khi role, assignment, purpose thay đổi"]
    K --> L{"Nhu cầu còn hiệu lực?"}
    L -- "Có" --> J
    L -- "Không" --> M["Revoke + verify"]
~~~

### 22.2. Nhân viên chuyển vai trò

Khi nhân viên rời nhóm hỗ trợ, quyền ticket cũ cần được đánh giá/thu hồi. Không nên chỉ **thêm role mới** mà giữ toàn bộ quyền cũ, tạo hiện tượng **privilege accumulation/privilege creep**.

### 22.3. Khi nhiệm vụ kết thúc

Các trigger thu hồi:

- Đơn đã giao xong và assignment đóng.
- Ticket được chuyển cho nhân viên khác.
- Hợp đồng đối tác kết thúc.
- Dự án/ca trực hoàn tất.
- Quyền JIT hết thời gian.
- Owner hoặc policy thay đổi.
- Tài khoản bị khóa, rời tổ chức.
- Dữ liệu được tái phân loại nhạy cảm hơn.
- Mục đích xử lý không còn hiệu lực.

**Access expiry** khác **data deletion**. Thu hồi quyền không xóa những bản export đã tồn tại; phải có quy trình quản lý bản sao và retention riêng.

### 22.4. Access review định kỳ và theo sự kiện

Review nên trả lời:

- Vai trò nào còn có quyền không còn dùng?
- Ai có quyền bulk export hoặc raw sensitive access?
- Tài khoản dịch vụ cũ có token đang hoạt động không?
- Có quyền chéo tenant hoặc quyền admin dùng thường trực?
- Quyền trong BI, log, object storage và backup có khớp nhiệm vụ không?
- Access cấp khẩn cấp đã thu hồi và review chưa?
- Có quyền được kế thừa từ nhóm lồng nhau mà owner không biết không?

Không chỉ xem danh sách role; cần đánh giá **effective permissions**, bao gồm nhóm, quyền gián tiếp, wildcard và quyền cấp qua service.

## 23. Phát hiện và xử lý quyền vượt nhu cầu

### 23.1. Dấu hiệu overprivilege

- Tài khoản đọc một tập dữ liệu không phục vụ chức năng của nó.
- Service được cấp quyền wildcard trên mọi database.
- Role support có thể SELECT raw payment table.
- Đối tác có thể xem đơn chưa được phân công.
- CI runner có production secret dù chỉ chạy unit test.
- Analyst có thể export raw contact khi chỉ cần aggregate.
- Quyền admin còn mở sau khi phiên hỗ trợ kết thúc.
- Tài khoản không hoạt động vẫn có quyền cao.
- Một role chứa cả **GRANT_ACCESS** và **APPROVE_OWN_GRANT** không có kiểm soát.

### 23.2. Xử lý

1. Xác minh quyền thực tế và nguồn cấp quyền.
2. Ước lượng tài sản, hành động, thời hạn và người nhận bị ảnh hưởng.
3. Giảm/thu hồi quyền không cần theo quy trình an toàn.
4. Xem lịch sử truy cập/export để đánh giá phạm vi sử dụng.
5. Nếu có dấu hiệu dữ liệu bị dùng/lộ sai, kích hoạt quy trình sự cố và nghĩa vụ có liên quan.
6. Sửa policy, nhóm, role hoặc cách cấp quyền.
7. Kiểm tra lại đường trực tiếp và gián tiếp.
8. Ghi evidence và owner, không lưu bản rõ dữ liệu nhạy cảm không cần trong ticket.

### 23.3. Không kết luận đã an toàn chỉ vì revoke token

Token hoặc quyền còn có thể tồn tại ở session, cache authorization, service khác hoặc file export đã tải trước đó. Cần đánh giá **thu hồi ở các điểm thực thi và bản sao** với cơ chế/độ trễ của hệ thống thực.

## 24. Kiểm thử least privilege

Các test phải có cả **allow case** lẫn **deny case**, vì chỉ kiểm tra vai trò hợp lệ có thể bỏ sót quyền chéo.

### 24.1. Đúng vai trò, sai bản ghi

~~~text
GIVEN partner_A has DELIVERY_PARTNER role
AND partner_A is assigned to order_A only
WHEN partner_A requests order_B.shipping_address
THEN access is denied
AND raw address does not appear in response or logs
~~~

### 24.2. Đúng bản ghi, sai field

~~~text
GIVEN partner_A is assigned to order_A
WHEN partner_A requests order_A.payment_reference
THEN the field is denied or omitted by policy
AND only permitted delivery fields are returned
~~~

### 24.3. Đúng field, sai purpose

~~~text
GIVEN reporting_service is approved for OPERATIONS_REPORT
WHEN reporting_service requests raw customer_email
THEN the request is denied
AND the service can access approved aggregates only
~~~

### 24.4. Quyền hết hạn

~~~text
GIVEN a temporary production role expires at T
WHEN the role is used after T
THEN the privileged action is denied
AND no cached authorization continues granting it
~~~

### 24.5. Hủy assignment

~~~text
GIVEN support_agent was assigned ticket_A
WHEN ticket_A is reassigned
THEN support_agent's previous access is revoked
AND reads through API, search index and exports are restricted
~~~

### 24.6. Tenant isolation

~~~text
GIVEN customer_A belongs to tenant_A
WHEN customer_A requests a resource under tenant_B
THEN the request is denied across GET, UPDATE, DELETE and EXPORT
~~~

### 24.7. Mass assignment và sửa policy

~~~text
GIVEN an ordinary user submits an update
WHEN payload contains "role=ADMIN" or "policy_override=true"
THEN server does not apply those protected fields
AND unauthorized privilege escalation is denied
~~~

### 24.8. Database/view bypass

~~~text
GIVEN reporting_role has access to order_reporting_summary
WHEN reporting_role attempts SELECT on raw orders table
THEN direct access is denied

GIVEN privileged database operations are needed
WHEN a non-approved service account requests them
THEN access is denied
~~~

### 24.9. Log và error path

~~~text
GIVEN test request includes controlled fake sensitive markers
WHEN allow/deny/error paths execute
THEN raw markers do not appear in approved log sinks
AND error responses do not expose restricted fields
~~~

### 24.10. Backup/test và restore

~~~text
GIVEN a developer has access to synthetic test data
WHEN the developer requests production backup
THEN the request is denied unless separately authorized

GIVEN a backup is restored
WHEN application access resumes
THEN current role, assignment and deletion restrictions are enforced
~~~

### 24.11. Thay schema/field mới

~~~text
GIVEN an API adds field "recipient_personal_note"
WHEN a consumer uses the existing permission scope
THEN the new field is not automatically exported
AND label, purpose and access review are required
~~~

### 24.12. Export số lượng lớn

~~~text
GIVEN actor can view one assigned order
WHEN actor requests bulk export of all orders
THEN view permission does not authorize export
AND the request follows a separate approved policy
~~~

Các ví dụ trên là **đặc tả kiểm thử**; chỉ kết luận PASS khi chạy trên code, database, token, pipeline và quyền thực. Nên dùng dữ liệu giả và test principal có quyền kiểm soát, không dùng tài khoản hay thông tin khách production thật cho kiểm thử không được phê duyệt.

## 25. Chỉ số theo dõi access minimization

| Chỉ số | Điều cần biết |
|---|---|
| **Privileged account count** | Có bao nhiêu người/workload sở hữu quyền cao? |
| **Standing privileged access** | Bao nhiêu quyền cao còn hiệu lực thường trực? |
| **Excess permission findings** | Số quyền vượt nhu cầu được xác minh |
| **Access review coverage** | Bao nhiêu role/service/tài sản đã được owner review? |
| **Time to revoke** | Từ khi nhiệm vụ/role kết thúc đến khi thu hồi hoàn tất |
| **JIT access usage** | Tỷ lệ tác vụ đặc quyền dùng quyền tạm thay quyền thường trực |
| **Break-glass review completion** | Có review các lần dùng quyền khẩn cấp không? |
| **BOLA/IDOR test pass rate** | Tỷ lệ đường truy cập kiểm tra scope bản ghi đạt |
| **Field projection coverage** | Tỷ lệ API/event/export có allowlist theo purpose |
| **Unexpected raw field exports** | Bao nhiêu đường xuất chứa dữ liệu ngoài nhiệm vụ? |
| **Service account wildcard grants** | Bao nhiêu workload có quyền quá rộng |
| **Dormant accounts with privileges** | Quyền còn tồn tại ở tài khoản không hoạt động |
| **Cross-tenant access findings** | Có trường hợp sai phạm vi tenant không? |
| **Log/BI/backup access exceptions** | Các đường vòng còn thiếu kiểm soát |
| **Policy decision errors** | Tỷ lệ thiếu context, fail-open hoặc inconsistency |
| **Effective permission drift** | Quyền thực thay đổi do group nesting/policy update |

### 25.1. Chỉ số phải có ngữ cảnh

Số lần **DENY** cao không tự chứng minh bảo mật tốt; có thể do client lỗi hoặc policy sai. Số lần DENY thấp cũng không chứng minh thiếu lạm dụng.

Cần kết hợp:

- Kiểm thử allow/deny.
- Review effective grants.
- Giới hạn dữ liệu thực trả về.
- Quyền theo bản ghi và field.
- Bằng chứng thu hồi.
- Dữ liệu quan sát từ các đường SQL/export/log, trong phạm vi audit phù hợp.

### 25.2. Không chỉ tối ưu số lượng role

Một hệ thống có ít role nhưng mỗi role đọc toàn bộ dữ liệu có thể kém an toàn hơn một hệ thống có nhiều permission rõ theo nhiệm vụ. Mục tiêu là **đúng phạm vi**, không phải ít dòng policy bằng mọi giá.

## 26. Tình huống xuyên suốt: Order Platform và quyền truy cập quá rộng

Giả sử hệ thống thương mại điện tử có:

- Customer API.
- Order Service và Orders Database.
- Delivery Integration.
- Support Portal.
- Payment Adapter.
- BI/reporting.
- CI/CD, logs, backup và staging.
- Đối tác giao hàng bên ngoài.

### 26.1. Tình trạng ban đầu

Nhóm vận hành đang dùng một role **ORDER_READER** cho cả hỗ trợ, giao nhận và báo cáo. Role có **SELECT toàn bộ bảng orders**. API trả nguyên OrderEntity; BI chạy SQL trực tiếp; đối tác truyền order_id tùy ý; log middleware ghi request body.

Hậu quả tiềm năng:

1. Đối tác có thể đọc đơn ngoài assignment nếu API không kiểm tra.
2. Hỗ trợ thấy payment_reference và địa chỉ của ticket không liên quan.
3. BI giữ địa chỉ/email bản rõ dù chỉ cần tổng hợp.
4. Log chứa nhiều dữ liệu từ request.
5. Một credential ORDER_READER bị lộ có thể ảnh hưởng nhiều bản ghi.
6. Nếu role mới được thêm cho một nhu cầu nhỏ, dữ liệu có thể bị chia sẻ vượt phạm vi.

### 26.2. Thiết kế mục tiêu

| Thành phần | Quyền sau cải tiến |
|---|---|
| Customer API | Ownership check, DTO theo chức năng và tenant |
| Support Portal | Ticket assignment + field projection theo case |
| Delivery Integration | Assigned active shipment, dữ liệu giao cần thiết, token riêng |
| Payment Adapter | Transaction scope và reference cần thiết |
| BI | Read-only view/aggregate đã review, không đọc raw contacts |
| CI/CD | Permission theo job và môi trường, không cấp production secret không cần |
| Log/Trace | Metadata kỹ thuật, hạn chế raw payload và người xem |
| Backup | Quyền sao lưu/restore tách khỏi quyền query/extract dữ liệu |
| Staging | Synthetic fixtures, không sao chép production mặc định |

### 26.3. Ma trận đối chiếu trước/sau

| Câu hỏi | Trước | Sau |
|---|---|---|
| Ai được đọc bảng orders? | Role chung nhiều nhóm | Role/workload theo mục đích, view/query scoped |
| Đối tác đọc những đơn nào? | Gửi ID tùy ý | Assignment được xác minh phía server |
| API trả những field nào? | Serialize toàn entity | DTO/field projection theo purpose |
| BI nhận dữ liệu gì? | Cột nguồn rộng | Aggregate/vùng đã duyệt |
| Admin có quyền bao lâu? | Standing privilege | JIT hoặc scope có expiry khi phù hợp |
| Thay quyền thế nào? | Cấp thủ công ít audit | Approval/owner/version và access review |
| Kiểm thử điều gì? | Chỉ happy path | Deny wrong row/field/tenant/purpose và đường vòng |

### 26.4. Quy trình triển khai theo giai đoạn

1. **Inventory:** liệt kê role, service account, API, bảng, view, event, logs, BI, backup, đối tác.
2. **Phân loại:** field/category và mức bảo vệ; xác định owner.
3. **Ma trận purpose/necessity:** ai cần trường nào để đạt kết quả.
4. **Effective access review:** xem quyền thật qua nhóm, token, DB và exports.
5. **Thiết kế policy:** role + assignment + context + purpose.
6. **Tách DTO/query/contract:** giảm dữ liệu ở nguồn.
7. **Triển khai enforcement:** API, database, message broker, storage, BI.
8. **Kiểm thử deny:** BOLA, wrong field, tenant, expired grant, mass assignment, bulk export.
9. **Thu hồi quyền cũ:** giảm wildcard, admin thường trực và service account dùng chung.
10. **Quan sát và re-review:** audit phù hợp, revoke lag, schema/purpose change.

### 26.5. Phản ứng khi phát hiện quyền rộng đã được dùng

Nếu log cho thấy một service đã xuất raw email hoặc địa chỉ ngoài nhiệm vụ, phải kiểm tra **dữ liệu nào, người nhận nào, thời gian và bản sao**. Thu hồi quyền và sửa API chỉ là một phần; có thể cần xử lý data leak/incident, retention, xóa hoặc thu hồi dữ liệu ở bên nhận theo chính sách và nghĩa vụ áp dụng.

## 27. Sai lầm thường gặp với Least privilege

| Sai lầm | Vì sao không đủ | Hướng xử lý |
|---|---|---|
| “Đã xác thực thì được xem” | Identity không xác định phạm vi dữ liệu | Authorization theo resource, field, purpose |
| “Có role SUPPORT là xem mọi ticket” | Thiếu assignment/record scope | ReBAC hoặc ownership check |
| “Đã che trên UI” | API, SQL, export vẫn có bản rõ | Server-side projection và DB controls |
| “Read-only là ít quyền” | Vẫn có thể đọc/xuất toàn bộ PII | Giới hạn field, row, volume, recipient |
| “Mọi service nội bộ đều đáng tin” | Workload bị chiếm quyền có thể truy dữ liệu rộng | Service identity và scope tối thiểu |
| “JWT scope orders.read cho mọi order” | Scope chung không giải quyết BOLA | Kiểm tra mỗi tài nguyên |
| “Mã hóa là đủ” | Bên có quyền giải mã vẫn có thể truy cập quá mức | Purpose authorization và minimization |
| “Chỉ cần nhãn CONFIDENTIAL” | Nhãn không tự chặn quyền | Policy enforcement và test |
| “Đối tác được cấp API key là đọc mọi đơn” | Không hạn chế record/task | Partner assignment + field allowlist |
| “Export cũng là read” | Quy mô và tác động lớn hơn xem một bản ghi | Policy bulk riêng, scope và approval |
| “Có thể giữ quyền cũ khi chuyển nhóm” | Tích lũy đặc quyền | Revoke theo lifecycle |
| “Admin cần quyền vĩnh viễn cho nhanh” | Tăng thời gian lạm dụng | JIT/JEA và break-glass có kiểm soát |
| “Tự duyệt quyền của mình” | Xung đột lợi ích | Separation of duties |
| “RLS là đủ cho mọi chuyện” | Không tự kiểm soát field, purpose, admin bypass | Kết hợp view, service policy, test |
| “Dùng shared service account cho tiện” | Không truy trách nhiệm và scope | Workload identity riêng, token giới hạn |
| “Grant được rồi không cần review” | Purpose/assignment và schema đổi | Access review định kỳ và theo trigger |
| “Không cần test denied case” | Bỏ sót BOLA/IDOR | Negative tests theo field/record/tenant |
| “Log chỉ là dữ liệu kỹ thuật” | Có thể chứa PII/secret | Log allowlist, quyền và retention |
| “Staging có thể dùng dữ liệu thật vì nội bộ” | Mở rộng người và bản sao | Synthetic data/ngoại lệ hẹp |
| “Backup operator cần toàn bộ dữ liệu đọc được” | Restore khác phân tích nội dung | Role restore, encryption, access review |
| “Thu hồi token là xóa mọi bản sao” | Export/file đã tồn tại | Data map, retention và xử lý bản sao |
| “Mới thêm field thì role cũ tự thấy” | Schema evolution có thể làm lộ PII | Field review và allowlist |
| “AI assistant là cùng tổ chức nên đọc mọi repo” | Context/tool quyền có thể vượt nhiệm vụ | Đánh giá recipient, scope, dữ liệu gửi |
| “Quyền đã phê duyệt nghĩa là enforcement xong” | Policy có thể chưa áp hoặc bị bypass | Kiểm thử đường thực và evidence |

## 28. Bài tập thực hành: thiết kế least privilege cho dữ liệu đơn hàng

Một hệ thống có các nhóm:

- Khách hàng xem đơn của mình.
- Nhân viên hỗ trợ xử lý ticket được phân công.
- Đối tác giao hàng thực hiện các đơn được giao.
- Bộ phận tài chính đối chiếu thanh toán.
- Workload BI thống kê số đơn theo vùng.
- SRE vận hành API và backup.
- CI/CD triển khai code.
- Một công cụ AI hỗ trợ tóm tắt ticket theo mục đích được xét riêng.

Hiện tại tất cả các nhóm cùng có **orders.read**; một số dịch vụ còn quyền **orders.export**. Database dùng chung role có SELECT trên mọi cột. Event OrderUpdated phát nguyên OrderEntity. Nhân viên nghỉ việc vẫn có quyền đối với dashboard cũ.

### 28.1. Yêu cầu

1. Viết **purpose statement** và kết quả cần đạt cho ít nhất sáu nhóm.
2. Tạo ma trận quyền theo **actor, resource, action, record scope, field set và thời hạn**.
3. Phân biệt quyền **VIEW_SUMMARY, READ_CONTACT, UPDATE_STATUS, READ_PAYMENT_REF, EXPORT_AGGREGATE, BULK_EXPORT**.
4. Nêu ít nhất ba nguy cơ BOLA/IDOR hoặc cross-tenant access.
5. Thiết kế DTO/response cho customer, delivery partner và support agent.
6. Đề xuất DB view/role cho BI, tránh SELECT raw bảng.
7. Nêu cách cấp token cho CI và workload sao cho không dùng chung credential quá rộng.
8. Thiết kế JIT cho một tác vụ SRE, thời hạn và audit tương ứng.
9. Xác định quyền cần thu hồi khi assignment, hợp đồng hoặc vai trò nhân viên đổi.
10. Viết tối thiểu năm kiểm thử deny case và hai allow case.
11. Nêu nơi có thể bypass quyền API qua log, cache, event, backup hoặc export.
12. Thiết kế chỉ số và evidence để xác nhận cải thiện sau triển khai.

### 28.2. Gợi ý ma trận quyền

| Subject | Action | Scope | Field cần | Thời điểm |
|---|---|---|---|---|
| Customer | READ_OWN_ORDER | Các đơn thuộc customer đã xác minh | Summary và dữ liệu hiển thị theo chức năng | Khi tài khoản/cơ sở truy cập còn hợp lệ |
| Delivery Partner | READ_ASSIGNED_DELIVERY | Đơn đang được phân công | Địa chỉ và liên hệ khi cần | Trong nhiệm vụ |
| Support Agent | READ_ASSIGNED_TICKET | Ticket được phân công | Dữ liệu liên quan case | Khi assignment còn hiệu lực |
| Finance | RECONCILE_PAYMENT | Giao dịch được phép | Payment ref/trạng thái cần | Trong nhiệm vụ |
| Reporting Workload | EXPORT_APPROVED_AGGREGATE | View/dataset được duyệt | Vùng, kỳ và chỉ số | Theo job được phép |
| SRE | VIEW_OPERATIONAL_HEALTH | Hệ thống được giao | Health, metrics, safe audit | Theo ca/nhiệm vụ/JIT |
| CI Runner | BUILD_OR_DEPLOY_SCOPED_ARTIFACT | Repo/job/môi trường được phép | Source/credential cần thiết riêng | Trong job |
| AI Support Tool | SUMMARIZE_APPROVED_TICKET | Ticket thuộc case đã duyệt | Context tối thiểu, đã lọc | Theo purpose và policy riêng |

Bảng là **gợi ý**, không tự cấp quyền cho các nhóm này trong hệ thống thật.

### 28.3. Kiểm thử mẫu

~~~text
GIVEN delivery_partner_A is assigned only order_A
WHEN delivery_partner_A requests order_B.shipping_address
THEN access is denied

GIVEN support_agent_B handles ticket_B
WHEN support_agent_B requests payment_reference unrelated to ticket_B
THEN access is denied or field omitted by policy

GIVEN reporting_service needs weekly regional aggregates
WHEN reporting_service requests raw customer_email
THEN access is denied and only approved aggregate is returned

GIVEN an SRE temporary elevation expired
WHEN SRE attempts privileged backup download
THEN access is denied and an audit event is recorded

GIVEN a new field appears in OrderResponse
WHEN an existing partner client calls the API
THEN the new field is absent until independently reviewed and approved
~~~

### 28.4. Bằng chứng mong muốn

- Data inventory và classification/field label được duyệt.
- Ma trận purpose–actor–field–record–operation.
- Policy version, decision owner và approval phù hợp.
- Effective grants ở IAM, database, object store, event broker, BI.
- Code/API contract và kết quả kiểm thử BOLA, masking, export.
- Token/grant lifetime và kết quả revoke.
- Kết quả kiểm tra log/trace, backup, staging và AI data flow.
- Audit access và các ngoại lệ đã được giải trình.
- Báo cáo quyền cũ bị thu hồi, kiểm tra lại các bản sao.

Bài tập hoàn thành khi có **kiểm soát thực thi và bằng chứng**, không chỉ sơ đồ role.

## 29. Checklist triển khai Least privilege

- [ ] Mỗi chủ thể gồm người và workload đều có định danh kiểm chứng được.
- [ ] Có inventory tài nguyên/field, loại dữ liệu, classification, purpose và owner.
- [ ] Quyền tách theo **action**: đọc, sửa, xóa, export, chia sẻ, grant, restore.
- [ ] Kiểm tra cả **field scope và record scope**, không chỉ role.
- [ ] Phân quyền theo tenant, ownership hoặc assignment được xác minh phía server.
- [ ] Purpose và necessity được kiểm tra theo tác vụ, không tin chuỗi tự khai từ client.
- [ ] Unknown field/label/policy không tự được xuất hoặc thành PUBLIC.
- [ ] API response, DTO, event và export có field allowlist.
- [ ] Có kiểm tra BOLA/IDOR, cross-tenant và mass assignment.
- [ ] DB role, view, RLS khi dùng và service account được thiết kế hạn chế, có test bypass.
- [ ] Reporting/BI chỉ đọc dataset cần thiết, không mặc định raw customer tables.
- [ ] Service token, CI/CD secret và workload identity có scope/môi trường/thời hạn phù hợp.
- [ ] Truy cập đặc quyền có JIT/JEA hoặc kiểm soát tương ứng khi phù hợp.
- [ ] Break-glass có điều kiện, cảnh báo, audit, giới hạn và review sau sử dụng.
- [ ] Người đề xuất không tự phê duyệt quyền rủi ro cao khi cần separation of duties.
- [ ] Role/group membership được review theo nhiệm vụ và thay đổi tổ chức.
- [ ] Assignment/hợp đồng/kênh truy cập hết hiệu lực thì quyền được thu hồi có kiểm chứng.
- [ ] Đối tác chỉ nhận dữ liệu cần cho nhiệm vụ, đúng bản ghi và thời hạn.
- [ ] Log/trace/error không chứa raw dữ liệu bị từ chối; người xem log có quyền riêng.
- [ ] Backup/restore không biến thành quyền đọc dữ liệu cho mục đích khác.
- [ ] Non-production ưu tiên synthetic, ngoại lệ dữ liệu thật có phê duyệt, hạn và cleanup.
- [ ] AI/tool context được giới hạn theo mục đích, field, người nhận và quyền thực tế.
- [ ] Schema/purpose/recipient/classification change kích hoạt review quyền.
- [ ] Có kiểm thử **allow và deny** ở API, DB, event, export, log và restore.
- [ ] Có audit, metric, owner và evidence cho quyền cao cùng ngoại lệ.
- [ ] Access revocation được phân biệt với deletion; bản sao vẫn theo retention/xóa riêng.
- [ ] Quyền thực tế, bao gồm group nesting, wildcard và service token, được rà soát.
- [ ] Các quyết định được kiểm chứng khi triển khai chứ không chỉ lưu trong policy document.

**Ghi nhớ:** **Least privilege** trong **minimization truy cập** là cấp **đúng chủ thể, đúng trường và bản ghi, đúng thao tác, đúng mục đích, đúng thời điểm**. Một role hoặc nhãn độ nhạy đơn lẻ không đủ; cần kết hợp **RBAC/ABAC/ReBAC, quyền theo nhiệm vụ, field projection, kiểm soát ở API và database, quyền workload/đối tác, JIT/revocation và kiểm thử deny**. Khi kết hợp với **giới hạn thu thập, retention, masking, phân loại và xử lý bản sao**, hệ thống giảm được cả **lượng dữ liệu có thể bị truy cập sai** lẫn **thời gian và phạm vi tác động** của một quyền cấp quá mức.

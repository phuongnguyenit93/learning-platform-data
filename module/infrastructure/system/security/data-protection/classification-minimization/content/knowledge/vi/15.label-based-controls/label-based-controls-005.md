# Sharing policy theo label

## 1. Sharing policy theo label giải quyết vấn đề gì?

**Sharing policy theo label** là tập quy tắc quyết định **dữ liệu mang nhãn phân loại nào được chia sẻ, với ai, cho mục đích gì, bằng kênh nào, trong phạm vi và thời hạn nào**, đồng thời yêu cầu các kiểm soát tương ứng trước, trong và sau khi chia sẻ. Nó biến một nhãn như **INTERNAL**, **CONFIDENTIAL** hoặc **RESTRICTED** từ thông tin mô tả thành **điều kiện bảo vệ có thể thực thi và kiểm chứng**.

Ví dụ, một tài liệu chứa địa chỉ giao hàng được gắn nhãn CONFIDENTIAL. Nhãn đó không có nghĩa mọi nhân viên nội bộ được quyền tải bản đầy đủ, cũng không có nghĩa tất cả hoạt động chia sẻ bị cấm. Nhân viên giao nhận được phân công có thể cần địa chỉ của **đúng đơn đang giao**; đội BI có thể chỉ cần thống kê tỉnh/tháng; đối tác vận chuyển có thể chỉ cần thông tin liên hệ trong thời gian thực hiện đơn. Sharing policy phải phân biệt những tình huống này, thay vì chỉ áp dụng một nút “Share”.

Bài **“Sharing policy theo label”** thuộc chương **Kiểm soát theo label** của module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**. Module hướng đến thiết kế chính sách phân loại và tối thiểu hóa dữ liệu từ kiểm kê, gắn nhãn nhạy cảm đến xác định mục đích sử dụng, phạm vi chia sẻ; ứng dụng masking, hạn chế thu thập, retention, xóa dữ liệu và bảo vệ log, bản sao, dữ liệu kiểm thử trong toàn bộ vòng đời. Vì vậy, chính sách chia sẻ phải bao quát **cả nội dung được gửi lẫn các bản sao và hệ thống tiếp nhận**.

Sau bài học, người học có thể:

1. Phân biệt **nhãn bảo vệ**, **nhóm dữ liệu**, **căn cứ/điều kiện xử lý**, **phê duyệt chia sẻ** và **quyết định cấp quyền kỹ thuật**.
2. Lập ma trận chia sẻ theo nhãn, mục đích, vai trò người nhận, hành động và loại kênh.
3. Thiết kế chính sách **deny by default/fail closed** khi thiếu nhãn, quyền, mục đích hoặc thông tin bên nhận.
4. Triển khai kiểm tra theo nhãn kết hợp RBAC/ABAC, field scope, record scope, hạn mức export và điều kiện phê duyệt.
5. Đánh giá và gắn nhãn lại bản dẫn xuất sau tổng hợp, redaction, masking hoặc chia sẻ tới đối tác.
6. Kiểm soát liên kết tải, API, email, message, BI, AI, log, cache, staging, backup, retention và xóa dữ liệu.
7. Đo chất lượng thực thi qua kiểm thử phủ định, audit, rà soát quyền và bằng chứng kết thúc chia sẻ.

## 2. Hiểu đúng: label là đầu vào, không phải toàn bộ quyết định

Một yêu cầu chia sẻ có ít nhất ba lớp câu hỏi:

| Lớp | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Classification – phân loại** | Nếu dữ liệu bị lộ, bị sửa hoặc dùng sai, mức tác động là gì? | Hồ sơ giao hàng: CONFIDENTIAL |
| **Processing permission – điều kiện xử lý** | Hoạt động chia sẻ có mục đích cần thiết và đáp ứng điều kiện áp dụng không? | Chia sẻ cho đối tác thực hiện đơn đã được đánh giá |
| **Authorization – cấp quyền cụ thể** | Danh tính này được xem trường và bản ghi nào, qua kênh nào, lúc này? | Đối tác chỉ tra cứu đơn được giao khi còn hiệu lực |

**Nhãn CONFIDENTIAL không tự cấp quyền**, cũng không tạo căn cứ xử lý pháp lý. Ngược lại, một mục đích được phép xử lý không cho phép bỏ qua mức bảo vệ của dữ liệu. Phê duyệt của data owner là điểm trách nhiệm nội bộ trong **phạm vi được giao**, không thay thế những nghĩa vụ theo luật, hợp đồng hoặc quyền của chủ thể dữ liệu khi áp dụng.

Đặc biệt, phải tách:

- **Classification label:** PUBLIC, INTERNAL, CONFIDENTIAL, RESTRICTED theo taxonomy được tổ chức phê duyệt.
- **Category tags:** personal_contact, payment_data, health_context, authentication_secret hoặc nhóm pháp lý cần rà soát.
- **Purpose ID:** fulfill_shipment, resolve_customer_case, monthly_operations_reporting.
- **Recipient trust/domain:** cùng tenant, cùng tổ chức, đối tác đã đánh giá, bên nhận chưa được định danh, công chúng.
- **Requested action:** view, query, copy, download, export, forward, publish, share_link, train_model hoặc create_derivative.
- **Conditions/obligations:** masking, encryption, approval, watermark, TTL, hạn mức, audit, cấm chia sẻ tiếp, yêu cầu xóa.

Một message có thể mang nhãn INTERNAL nhưng chứa category tag `secret` do người dùng vô tình dán token vào. Chính sách bảo vệ secret **vẫn phải áp dụng**; không được chỉ nhìn nhãn tổng thể rồi mở quyền chia sẻ.

## 3. Thang nhãn và ma trận chia sẻ tham khảo

Tên nhãn và quy tắc dưới đây là **mô hình nội bộ minh họa**, không phải quy định phổ quát hay chuẩn pháp lý bắt buộc. Mỗi tổ chức cần xác định tác động, mức sàn, người phê duyệt và các nghĩa vụ riêng.

| Nhãn | Ý nghĩa minh họa | Chia sẻ mặc định |
| --- | --- | --- |
| **PUBLIC – Công khai** | Nội dung đã được duyệt công bố với phạm vi tương ứng | Có thể công bố đúng **phiên bản** được duyệt; bảo vệ quyền xuất bản/tính toàn vẹn |
| **INTERNAL – Nội bộ** | Nội dung chưa dành để công bố, tác động tiết lộ tương đối hạn chế | Chỉ đối tượng nội bộ có nhu cầu công việc và quyền phù hợp |
| **CONFIDENTIAL – Mật** | Thông tin cá nhân/nghiệp vụ có thể gây thiệt hại đáng kể khi tiết lộ | Chỉ người nhận được định danh, mục đích và trường/bản ghi cần thiết; hạn chế export |
| **RESTRICTED – Hạn chế nghiêm ngặt** | Xâm phạm có thể gây thiệt hại rất nghiêm trọng | Chia sẻ tối thiểu, phê duyệt theo thẩm quyền, kênh được bảo vệ và giám sát chặt |
| **UNKNOWN/REVIEW_REQUIRED** | Chưa có nhãn tin cậy hoặc đang chờ phân loại | Không coi là PUBLIC; hạn chế chia sẻ theo mặc định an toàn, chuyển review |

**PUBLIC không đồng nghĩa ai cũng có quyền sửa** hoặc công bố một phiên bản mới. Một file công khai cần bảo vệ toàn vẹn và lịch sử phát hành. **INTERNAL cũng không đồng nghĩa tất cả nhân viên đều có quyền đọc**: không ít quy trình nội bộ vẫn phải giới hạn theo phòng ban, nhiệm vụ và tenant.

### 3.1. Ma trận hành động theo nhãn

| Hành động | PUBLIC đã duyệt | INTERNAL | CONFIDENTIAL | RESTRICTED |
| --- | --- | --- | --- | --- |
| **Xem trong ứng dụng** | Theo chính sách xuất bản | Kiểm tra đăng nhập/nhóm | Kiểm tra mục đích, vai trò, bản ghi | Quyền đặc biệt và phạm vi hẹp |
| **Tìm kiếm/snippet** | Chỉ nội dung công khai của đúng version | Tôn trọng ACL | Kết quả theo record/field scope, không lộ snippet | Index/preview được bảo vệ tương ứng hoặc không lập index |
| **Download/copy** | Theo quyền phát hành | Chỉ người có quyền | Giới hạn vai trò, mục đích và khả năng tải | Có thể yêu cầu phê duyệt riêng, audit và điều kiện bắt buộc |
| **Email/forward nội bộ** | Đúng nội dung được công bố | Người nhận theo nhu cầu | Xác minh danh sách người nhận, giảm dữ liệu | Chỉ qua kênh/luồng được phê duyệt |
| **Chia sẻ ngoài tổ chức** | Đúng bản phát hành | Chưa mặc định được phép | Phải đánh giá bên nhận, purpose, điều kiện và bảo vệ | Chuyển cấp/phê duyệt nghiêm theo chính sách; có thể không cho phép |
| **Link công khai/đăng Internet** | Đúng phiên bản đã duyệt | Không mặc định | Không mặc định | Không mặc định |
| **Export hàng loạt** | Xét điều kiện phát hành | Hạn mức và quyền | Quyền export riêng, giảm trường/dòng, audit | Hạn chế mạnh hoặc không hỗ trợ tùy policy |
| **Gửi sang AI/BI/SaaS** | Vẫn phải xem điều kiện sử dụng | Đánh giá bên nhận/mục đích | Chỉ bản dữ liệu cần thiết và được phép xử lý | Thẩm định đặc biệt; không chuyển nếu không đủ điều kiện |

Các ô trên là **hướng ra quyết định**, không phải câu lệnh ALLOW tuyệt đối. Ví dụ, quyền xem một tài liệu PUBLIC trên trang web khác với quyền xuất bản bản nháp chưa được phê duyệt của cùng tài liệu. Một dữ liệu thuộc nhóm cần điều kiện đặc biệt có thể bị hạn chế dù chỉ mang nhãn INTERNAL do phân loại chưa hoàn chỉnh.

## 4. Mô hình quyết định chia sẻ: ai, dữ liệu nào, để làm gì, tới đâu?

Một policy đủ cụ thể nên mô tả những chiều sau:

| Chiều | Thuộc tính cần xác định | Ví dụ |
| --- | --- | --- |
| **Subject/principal** | User/service identity, vai trò, tenant, đơn vị, trạng thái xác thực | support-agent thuộc tenant A |
| **Resource** | Asset ID, version, classification, category, field/record tags | customer_case.attachment, CONFIDENTIAL |
| **Purpose** | Mục đích đã duyệt, sự cần thiết và quyền được cấp cho mục đích ấy | resolve_assigned_case |
| **Action** | View, download, export, share, publish, copy, transform | tải một attachment |
| **Recipient** | Người nhận cụ thể, tổ chức/đối tác, danh tính dịch vụ, khả năng chia sẻ tiếp | partner-delivery-01 |
| **Destination** | Workspace, API, bucket, email domain, vùng lưu, tenant | approved-partner-workspace |
| **Channel** | API bảo vệ, link có thời hạn, transfer job, email, broker, BI | controlled-transfer-api |
| **Data minimization** | Trường, số dòng, độ chi tiết, phương thức tổng hợp/redaction | chỉ mã đơn và trạng thái giao |
| **Time** | Thời hạn quyền, retention, TTL file tạm và mốc xóa | trong thời gian giải quyết đơn |
| **Conditions** | Phê duyệt, điều kiện pháp lý đã xác minh, encryption, audit, DLP | owner approval và kiểm tra quyền |

Chính sách quyết định **ALLOW/DENY/REVIEW** dựa trên nhiều thuộc tính; nhãn là một trong các điều kiện quan trọng. Các thuộc tính tin cậy phải đến từ **IAM, data catalog, policy registry và nguồn nghiệp vụ đã xác minh**. Không dựa vào việc client tự gửi `classification=PUBLIC`, `purpose=fulfillment` hoặc `tenant_id=A` mà không kiểm tra.

### 4.1. Cách xác định “chia sẻ” để không bỏ sót

**Chia sẻ trực tiếp:** người dùng tải tệp, gửi email, cấp link, cung cấp API cho đối tác. **Chia sẻ gián tiếp:** ETL sao chép bảng sang BI, tạo preview/search index, chuyển message sang subscriber, gửi prompt và tệp tới nhà cung cấp AI, hoặc lưu trong log mà một đội khác được truy cập.

Một thao tác **cho xem trên UI** không giống quyền **download**, **forward**, **bulk export** hay **đào tạo mô hình**. Sharing policy cần phân quyền hành động riêng biệt; người có thể xem một đơn được phân công không tự được tải toàn bộ đơn trong tenant.

### 4.2. Ranh giới nội bộ vẫn quan trọng

“Cùng công ty” không đồng nghĩa “cùng mục đích”. Đội CSKH có thể cần nội dung từng khiếu nại, đội vận hành chỉ cần số ticket theo nhóm, còn đội phát triển có thể chỉ cần event ID và mã lỗi. Nhãn Confidential phải kết hợp **need-to-know**, phân quyền theo bản ghi và giới hạn mục đích ngay cả khi người nhận đều là nhân viên.

## 5. Quy tắc nền để xây sharing policy

### 5.1. Deny by default và fail closed

Khi không tìm thấy nhãn được xác minh, policy hết hiệu lực, danh tính không rõ hoặc hệ thống kiểm tra bị lỗi, **không tự cho chia sẻ ra ngoài**. Có thể áp dụng mức bảo vệ tạm, đặt REVIEW_REQUIRED và xử lý qua hàng đợi có owner, TTL và quy trình chuyển cấp.

Không nên giữ toàn bộ hệ thống ngừng vô hạn vì một dịch vụ catalog chậm. Thiết kế cần **cache policy có thời hạn và ràng buộc phiên bản**, cơ chế từ chối/chờ an toàn, fallback phù hợp với nghiệp vụ đã duyệt và cảnh báo vận hành. Nhưng fallback không được biến mất policy thành `allow_all`.

### 5.2. Need-to-know và purpose limitation

Chỉ chia sẻ dữ liệu phục vụ kết quả nghiệp vụ cụ thể. Nếu một bộ phận chỉ cần số lượng đơn theo tỉnh/tháng, không nên cấp họ tên, số điện thoại và địa chỉ của từng khách hàng. Mục đích mới hoặc sử dụng thứ cấp cần được đánh giá riêng, kể cả khi trước đó cùng dữ liệu đã được chia sẻ cho một mục đích khác.

### 5.3. Không tự hạ nhãn

Một file chuyển từ kho RESTRICTED sang workspace mặc định INTERNAL vẫn phải được bảo vệ theo nhãn nguồn **cho tới khi có bằng chứng biến đổi và phê duyệt hạ nhãn cho bản dẫn xuất cụ thể**. Xóa tên trong bản preview hay ẩn một cột trên UI không đồng nghĩa nội dung nguồn đã giảm mức nhạy cảm.

### 5.4. Có nghĩa vụ cụ thể khi ALLOW

ALLOW không nên là một cờ trần. Một quyết định chia sẻ có thể đi kèm **obligations**: chỉ dùng kênh được bảo vệ, giới hạn người nhận, giảm trường, khóa link khi hết hạn, cấm chia sẻ tiếp, audit tải, áp retention và thu hồi quyền khi dự án kết thúc. Nếu một điều kiện bắt buộc chưa được xác minh, **chưa kích hoạt chia sẻ**.

### 5.5. Policy được duyệt khác đánh giá tuân thủ pháp lý

Những điều kiện xử lý, hợp đồng, thông báo, quyền của cá nhân hoặc nghĩa vụ chuyển dữ liệu theo luật áp dụng cần bộ phận có thẩm quyền xác minh. **Sharing policy nội bộ không tự tạo căn cứ pháp lý**; một nhãn PUBLIC cũng không làm cho mọi hình thức tái sử dụng thông tin cá nhân thành hợp lệ.

## 6. Luồng ra quyết định và điểm thực thi

~~~mermaid
flowchart TD
    A[Người dùng/dịch vụ yêu cầu chia sẻ] --> B[Xác thực subject và định danh recipient]
    B --> C[Tra catalog, approved label, category và version]
    C --> D{Nhãn/nguồn tin cậy và policy còn hiệu lực?}
    D -->|Không| HOLD[Chặn hoặc REVIEW_REQUIRED có kiểm soát]
    D -->|Có| E[Kiểm tra purpose, authority và điều kiện xử lý]
    E --> F{Đủ mục đích, quyền và điều kiện bắt buộc?}
    F -->|Không| DENY[Từ chối; audit tối thiểu]
    F -->|Có| G[Kiểm tra field/record scope và destination]
    G --> H{Đúng label, recipient, action và channel?}
    H -->|Không| DENY
    H -->|Cần phê duyệt bổ sung| REVIEW[Review và xác minh điều kiện]
    REVIEW --> G
    H -->|Có| I[Giảm dữ liệu và thực thi obligations]
    I --> J[Kiểm tra payload, quyền, link và policy]
    J --> K{Bằng chứng kiểm tra PASS?}
    K -->|Không| HOLD
    K -->|Có| L[Chia sẻ đúng phiên bản, phạm vi và thời hạn]
    L --> M[Audit, giám sát, thu hồi, retention và xóa]
~~~

### Bước 1 – Xác định asset và nhãn tin cậy

Tra data catalog hoặc inventory để lấy **asset ID, data owner, classification, category tags, source lineage và phiên bản**. Nếu tệp mới có default label nhưng chưa qua review, trạng thái ấy phải được phân biệt với nhãn đã phê duyệt. Một trường nhạy cảm xuất hiện bất ngờ trong payload có thể đòi hỏi nâng mức bảo vệ hoặc chặn luồng.

### Bước 2 – Xác thực người yêu cầu và người nhận

Đối chiếu user/service identity với hệ thống IAM, vai trò, tenant, trạng thái công việc, nhóm được phân công và quyền của bên nhận. Với email, cần xét **địa chỉ thực, danh sách nhận, nhóm mail, forwarding rules** và khả năng chuyển tiếp. Với đối tác, cần định danh tổ chức nhận và dịch vụ thực tế chứ không chỉ tên thương mại hiển thị.

### Bước 3 – Kiểm tra purpose và phạm vi xử lý

Xác nhận use case đã được duyệt, mức dữ liệu tối thiểu và điều kiện áp dụng. Chẳng hạn, nghiệp vụ “giao hàng” chỉ yêu cầu một tập trường và khoảng thời gian; không tự cho phép sử dụng lịch sử mua hàng cho quảng cáo.

### Bước 4 – Đánh giá kênh và nơi nhận

Ngay cả khi recipient hợp lệ, việc dùng **link công khai không hết hạn**, bucket sai quyền hoặc ứng dụng bên thứ ba chưa được xem xét vẫn có thể vi phạm policy. Kiểm tra encryption, khả năng tải hàng loạt, nơi dữ liệu được lưu, retention và việc chia sẻ tiếp.

### Bước 5 – Thực thi trước khi truyền

Hệ thống nên lọc dữ liệu **ở nguồn/server trước khi gửi**, thay vì gửi toàn bộ payload rồi yêu cầu bên nhận “đừng xem phần thừa”. Nếu dùng bản redacted hoặc aggregated, đánh giá lại chính bản xuất, kể cả metadata nhúng và khả năng suy luận.

### Bước 6 – Giám sát hậu chia sẻ

Lưu sự kiện **ai, thao tác gì, asset/version nào, policy nào, người nhận nào, lúc nào, quyết định nào**; tránh ghi toàn bộ nội dung nhạy cảm vào audit. Theo dõi hạn quyền/link, export, bản sao downstream, sự thay đổi mục đích và yêu cầu thu hồi/xóa.

## 7. Policy-as-code: biểu diễn một chính sách cụ thể

Một policy record nên liên kết được **nhãn, người nhận, purpose, action, scope, obligations và bằng chứng**. Mẫu YAML dưới đây dùng dữ liệu giả định; không phải schema chuẩn của một công cụ hay quyết định pháp lý tự động.

~~~yaml
policy_id: shipment-contact-sharing-v2
status: APPROVED_POLICY
data_asset: order.shipment_contact
owner_role: order-data-owner
classification:
  minimum_label: CONFIDENTIAL
  category_tags:
    - personal_contact
  source_classification_ref: order-data-catalog
approved_purpose: fulfill_assigned_shipment
producers:
  - trusted-order-service
recipients:
  - recipient_id: approved-delivery-partner
    trust_domain: contracted-partner
    allowed_identity_type: authenticated-service
    onward_sharing: prohibited_unless_separately_approved
allowed_actions:
  - retrieve_contact_for_assigned_shipment
allowed_fields:
  - shipment_ref
  - recipient_name
  - delivery_address
  - contact_phone
prohibited_fields:
  - payment_card
  - purchase_history
  - unrelated_customer_notes
record_scope: assigned_active_shipments_only
allowed_channels:
  - protected-partner-api
disallowed_channels:
  - public_link
  - personal_email
controls:
  - verify_service_identity
  - enforce_tenant_and_assignment
  - filter_fields_at_source
  - encrypt_approved_transport
  - limit_bulk_retrieval
  - no_sensitive_payload_in_logs
  - revoke_access_when_assignment_ends
  - record_minimal_audit_event
retention_rule_ref: approved-partner-delivery-retention
deletion_workflow_ref: partner-shipment-data-deletion
required_reviews:
  - approved-owner-sharing-record
  - verified-legal-and-privacy-conditions
review_triggers:
  - new_recipient
  - new_field
  - new_purpose
  - new_storage_region
  - changed_retention
  - bulk_export_added
~~~

Trong triển khai thật, các tham chiếu `approved-owner-sharing-record`, `verified-legal-and-privacy-conditions` và `approved-partner-delivery-retention` phải liên kết với **bản ghi đã được xác minh và còn hiệu lực**. Chỉ ghi chuỗi vào YAML **không chứng minh** bên nhận đã được phê duyệt, hợp đồng đã ký hoặc điều kiện xử lý đã được đáp ứng.

### 7.1. Nguồn quyết định tin cậy

- **Policy administration point (PAP):** nơi quản trị, version và phê duyệt policy.
- **Policy decision point (PDP):** thành phần đánh giá yêu cầu trên các thuộc tính tin cậy và trả quyết định.
- **Policy enforcement point (PEP):** nơi thực thi, như API gateway, application service, object storage proxy hoặc export service.
- **Attribute source:** IAM, inventory, data catalog, approval ledger, hệ thống phân công đơn và dữ liệu trạng thái nghiệp vụ.

Không nhất thiết phải triển khai thành bốn sản phẩm độc lập; đây là **phân tách trách nhiệm**. Mỗi đường truy cập nhạy cảm đều phải có điểm thực thi, kể cả job nền, công cụ quản trị, bản export và đường download trực tiếp.

## 8. Pseudocode kiểm tra sharing policy

Đoạn mã sau mô tả **luồng ra quyết định minh họa**. Nó không phải triển khai production và không thay thế quá trình đánh giá điều kiện xử lý bởi người có thẩm quyền.

~~~python
def evaluate_share(request, asset, principal, policy, trusted_services):
    # Không cho phép khi thông tin nền hoặc danh tính chưa đáng tin.
    if not principal.authenticated:
        return "DENY", ["unauthenticated"]
    if not asset.has_verified_classification:
        return "REVIEW_REQUIRED", ["unverified_label"]
    if not policy.active or policy.asset_id != asset.asset_id:
        return "DENY", ["no_active_policy"]
    if not trusted_services.is_approved_purpose(request.purpose_id, asset):
        return "DENY", ["purpose_not_approved"]
    if not trusted_services.conditions_valid(asset, request.purpose_id):
        return "DENY", ["processing_conditions_not_met"]
    if not trusted_services.is_approved_recipient(
        request.recipient_id, request.channel
    ):
        return "DENY", ["recipient_or_channel_denied"]

    if request.action not in policy.allowed_actions:
        return "DENY", ["action_denied"]
    if not trusted_services.principal_allowed(principal, request, asset):
        return "DENY", ["principal_denied"]
    if not trusted_services.record_scope_allowed(principal, request, asset):
        return "DENY", ["record_scope_denied"]
    if not trusted_services.fields_allowed(request.requested_fields, policy):
        return "DENY", ["field_scope_denied"]
    if not trusted_services.label_destination_allowed(
        asset.approved_label, asset.category_tags,
        request.recipient_id, request.channel, policy
    ):
        return "DENY", ["label_policy_denied"]

    # ALLOW đi kèm những việc PEP phải thực thi trước/sau khi gửi.
    return "ALLOW", [
        "filter_payload_to_approved_fields",
        "verify_assignment_at_delivery_time",
        "apply_transport_and_download_controls",
        "record_metadata_only_audit",
        "enforce_retention_and_revocation",
    ]

def share_data(request, context):
    decision, obligations = evaluate_share(
        request, context.asset, context.principal,
        context.policy, context.trusted_services
    )
    if decision != "ALLOW":
        context.audit_decision(decision, request.reference_only())
        raise PermissionError("Sharing not permitted")

    payload = context.read_only_authorized_records(request)
    filtered = context.project_approved_fields(payload, request)
    context.verify_obligations_before_send(obligations, filtered, request)
    return context.send_via_approved_channel(filtered, request)
~~~

**Điểm quan trọng:** `request.purpose_id`, `recipient_id` hoặc `requested_fields` chỉ là **đề nghị**. Server phải xác minh các giá trị bằng danh tính, hệ thống phân quyền và policy thật. `context.read_only_authorized_records` phải giới hạn bản ghi tại nguồn; không được truy vấn tất cả rồi dựa vào UI để lọc.

Pseudocode chưa mô tả đầy đủ giới hạn số lượng, kích thước, quyền khi link được chuyển tiếp, kiểm tra freshness, sự thay đổi assignment giữa kiểm tra và gửi, giao dịch lỗi một phần, idempotency và xử lý phân tán. Với nghiệp vụ có rủi ro cao, các điều kiện **phải được kiểm tra lại tại thời điểm sử dụng thực tế**, không chỉ một lần khi người dùng mở giao diện.

### 8.1. Quyết định có điều kiện không phải quyền đã kích hoạt

Một yêu cầu có thể được data owner **phê duyệt có điều kiện**: “chỉ được chia sẻ sau khi DLP và kiểm tra ACL PASS”. Khi điều kiện còn chờ, không trả ALLOW cho đường chia sẻ. Hệ thống có thể có trạng thái `PENDING_REVIEW`, `APPROVED_CONDITIONAL`, `ACTIVE`, `REVOKED`, `EXPIRED` trong approval ledger, nhưng quyền chỉ hoạt động khi **mọi điều kiện bắt buộc đã được xác minh**.

## 9. Các kênh chia sẻ và kiểm soát riêng

| Kênh | Nguy cơ đặc thù | Điều kiện cần thiết kế |
| --- | --- | --- |
| **UI web/mobile** | IDOR, truy cập sai tenant, hiển thị trường thừa | Kiểm tra phía server theo người, bản ghi và mục đích |
| **API/GraphQL** | Client truy vấn rộng, nested field hoặc export ngầm | Field-level authorization, record filter, rate/bulk limits |
| **Object storage/presigned link** | Link bị forward, bucket public, phiên bản cũ tồn tại | Kiểm tra quyền khi cấp link, TTL, phạm vi method, revoke nếu cần |
| **Email/attachment** | Auto-forward, sai người nhận, bản sao trên hộp thư | Kiểm tra domain/người nhận, DLP, file giảm dữ liệu, quy trình ngoại lệ |
| **Messaging/queue/stream** | Fan-out sang subscriber mới, DLQ lưu payload thô | Topic ACL, schema + label propagation, consumer/purpose và retention |
| **Collaboration workspace** | Link “anyone with the link”, quyền kế thừa theo nhóm | Rà soát guest/group, link policy, nhãn tài liệu và version |
| **BI/data warehouse** | Bản sao raw dữ liệu nhạy cảm và quyền tải CSV | Tổng hợp tại nguồn, role theo báo cáo, giới hạn export, xóa |
| **AI/RAG/search** | Prompt chứa dữ liệu gốc, index/snippet vượt ACL, bản tóm tắt lộ | Truy xuất theo quyền, giảm input, kiểm soát bên nhận/output/retention |
| **SaaS/đối tác** | Subprocessor, lưu ở vùng khác, chia sẻ tiếp | Định danh, hợp đồng, điều kiện xử lý, quyền, thời hạn và xác nhận xóa |
| **Thiết bị cá nhân/USB** | Bản sao ngoài hệ thống trung tâm | Chính sách endpoint/thiết bị, hạn chế download, giám sát theo rủi ro |

### 9.1. Một link tải có thời hạn không giải quyết mọi vấn đề

Link ký số (presigned URL) chỉ bảo vệ theo đặc tính của cơ chế phát link. Nếu người nhận có thể forward link trong thời gian còn hiệu lực, bên thứ ba có thể truy cập mà không qua kiểm tra người dùng ban đầu. Với RESTRICTED, có thể cần **proxy kiểm tra danh tính trên mỗi lần tải**, quyền token ràng buộc người nhận hoặc khả năng thu hồi. Không coi URL khó đoán là đủ để bảo vệ dữ liệu nhạy cảm.

### 9.2. ACL của search và preview phải theo nguồn

Nếu một tài liệu CONFIDENTIAL được lập index, hệ thống tìm kiếm phải không trả **tên file nhạy cảm, snippet, thumbnail hay metadata** cho người không được đọc tài liệu gốc. Thay đổi quyền tài liệu phải lan tới index và cache. Việc search không trả full-text nhưng vẫn lộ subject hoặc tiêu đề hồ sơ có thể là sự cố chia sẻ metadata.

### 9.3. Một event trên broker có thể là chia sẻ cho nhiều hệ thống

Producer gửi một event chứa số điện thoại lên topic mà nhiều consumer đã subscribe. Dù producer chỉ định một mục đích, các consumer khác có thể nhận bản sao. Cần kiểm soát **consumer ACL, event schema/field scope, category tag, retention và DLQ**, chứ không chỉ gắn label trong header. Khi có consumer mới, phải đánh giá mục đích và quyền thay vì cho phép mặc định vì nó đang ở cùng cluster.

## 10. Tối thiểu hóa và xử lý bản dẫn xuất trước khi chia sẻ

Sharing policy nên ưu tiên **không chia sẻ dữ liệu không cần thiết**, thay vì luôn chuyển nguyên bản rồi dựa hoàn toàn vào mã hóa. Các lựa chọn gồm:

| Phương án | Khi nào phù hợp | Rủi ro còn lại |
| --- | --- | --- |
| **Không truyền** | Consumer không thật sự cần dữ liệu để đạt kết quả | Cần bảo đảm luồng nghiệp vụ vẫn hoạt động |
| **Tham chiếu opaque** | Consumer có thể tra cứu tại nguồn có quyền | Tham chiếu còn có thể liên kết; cần availability và TTL |
| **Field projection/DTO** | Consumer chỉ cần một số trường rõ ràng | Kiểm tra cả trường phát sinh, lỗi serialization và nested objects |
| **Record filtering** | Người nhận chỉ cần đơn/ticket được phân công | Không tin tenant/record ID tự khai, test IDOR |
| **Masking ở đầu ra** | Người xem chỉ cần một phần giá trị | Bản gốc vẫn có thể nằm ở nguồn hoặc downstream |
| **Redaction trên bản phát hành** | Cần xuất tài liệu đã loại nội dung nhạy cảm | Kiểm tra text layer, metadata, comment, file nhúng |
| **Pseudonymization** | Cần liên kết hồ sơ nhưng không cần định danh trực tiếp | Khóa ánh xạ và dữ liệu còn có thể nhận dạng |
| **Tổng hợp/thống kê** | BI chỉ cần chỉ số | Nhóm nhỏ, bộ lọc lặp và ghép nguồn có thể tái nhận dạng |
| **Anonymization được đánh giá** | Không còn nhu cầu liên hệ tới cá nhân | Phải xét khả năng tái nhận dạng hợp lý, không chỉ xóa tên |

### 10.1. Reclassification của bản dẫn xuất

Một file RESTRICTED không tự chuyển thành PUBLIC sau khi che vài ký tự hoặc đổi định dạng. Muốn phát hành bản dẫn xuất ở nhãn thấp hơn cần:

1. Xác định **phiên bản nguồn, nội dung cần loại và người nhận đích**.
2. Thực hiện phép biến đổi đúng mục đích: redaction, tổng hợp, lọc trường hoặc giảm độ chi tiết.
3. Kiểm tra **dữ liệu còn lại, metadata nhúng, liên kết và khả năng tái nhận dạng**.
4. Có quyết định hạ nhãn/phát hành của người hoặc quy tắc được ủy quyền phù hợp.
5. Gắn nhãn cho **bản xuất cụ thể**, giữ lineage và không hạ nhãn bản gốc.
6. Áp quyền, kênh, retention và xóa cho bản xuất; đánh giá lại khi nguồn hoặc phép biến đổi thay đổi.

Đặc biệt, **pseudonymization không mặc nhiên là anonymization**, và mã hóa dữ liệu trong khi truyền không thay đổi độ nhạy cảm của payload khi bên nhận có thể giải mã.

## 11. Chia sẻ với đối tác: chính sách phải vượt ra ngoài ACL

Một người nhận bên ngoài có thể đáp ứng authentication nhưng vẫn không được phép xử lý một mục đích khác. Trước khi gửi dữ liệu CONFIDENTIAL hoặc RESTRICTED cho đối tác, cần hồ sơ rõ:

| Nội dung kiểm tra | Câu hỏi bắt buộc |
| --- | --- |
| **Danh tính và vai trò bên nhận** | Tổ chức và hệ thống nào tiếp nhận? Họ xử lý vì ai và trong vai trò gì theo bối cảnh? |
| **Mục đích và necessity** | Vì sao cần chia sẻ? Có thể giảm trường, giảm số người hoặc chỉ trả một kết quả? |
| **Điều kiện/căn cứ xử lý** | Bộ phận có thẩm quyền đã xác minh nghĩa vụ áp dụng và điều kiện liên quan chưa? |
| **Phạm vi** | Field, record, người dùng, khu vực, thời gian, nghiệp vụ nào được cho phép? |
| **Kênh và nơi lưu** | API, SaaS, cloud region, hỗ trợ/backup của đối tác ở đâu? |
| **Bảo mật** | Identity, encryption, khóa, quyền, audit, quản lý sự cố và kiểm soát nhân sự như thế nào? |
| **Chia sẻ tiếp** | Có subprocessor hoặc bên nhận cấp hai? Ai được phê duyệt thay đổi? |
| **Thời hạn và kết thúc** | Giữ bao lâu, xóa/hoàn trả khi kết thúc, cách nhận bằng chứng? |
| **Thay đổi** | Khi bên nhận đổi hạ tầng, vùng, mục đích hay trường dữ liệu thì ai rà soát? |

Một hợp đồng không tự chứng minh hệ thống đã lọc dữ liệu đúng scope; một bài test kỹ thuật PASS không thay thế điều kiện hợp đồng hoặc pháp lý. Cần cả **quyết định được duyệt lẫn bằng chứng thực thi**.

### 11.1. Có thể thiết kế hai lớp thay vì gửi dữ liệu thô

Ví dụ đối tác giao nhận chỉ cần liên hệ người nhận khi đơn đang giao. Hệ thống có thể gửi **mã đơn và tham chiếu liên hệ** tới API, sau đó giải quyết liên hệ tại nguồn bằng service identity, assignment và TTL. Khi đơn hoàn tất, quyền tra cứu bị thu hồi.

Phương án này giảm dữ liệu cá nhân nằm trong broker và kho của đối tác, nhưng cần đánh giá **độ sẵn sàng, offline delivery và retry**; nếu đối tác thực sự cần bản snapshot tối thiểu, chia sẻ đúng trường và thời hạn có thể phù hợp hơn. Kết quả phụ thuộc thiết kế nghiệp vụ, không có một lựa chọn duy nhất luôn tốt nhất.

## 12. Sharing policy và vòng đời của bản sao

Quyết định chia sẻ tạo ra dữ liệu tại **nơi nhận** và thường cả những điểm trung gian. Data map cần theo dõi:

~~~mermaid
flowchart LR
    SRC[(Dữ liệu nguồn có label)] --> POLICY[PEP: kiểm tra sharing policy]
    REG[Catalog, IAM, approval registry] --> POLICY
    POLICY --> TRANSFORM[Giảm trường, redaction hoặc tổng hợp]
    TRANSFORM --> CHAN[Kênh được phê duyệt]
    CHAN --> DEST[(Kho của bên nhận)]
    POLICY --> AUDIT[(Audit tối thiểu)]
    TRANSFORM --> TEMP[(File/queue/cache tạm có TTL)]
    DEST --> DERIVED[(BI/index/bản dẫn xuất)]
    SRC --> BACKUP[(Backup nguồn có kiểm soát)]
    DEST --> END[Thu hồi quyền, retention và xóa]
    DERIVED --> END
    TEMP --> END
    BACKUP --> END
~~~

### 12.1. Mỗi bản sao có nghĩa vụ riêng

| Điểm lưu | Rủi ro | Chính sách cần có |
| --- | --- | --- |
| **Nguồn chính** | Truy cập hoặc sửa trái phép | ACL theo nhãn, tenant, record, field và purpose |
| **File export tạm** | File tồn tại sau khi tác vụ kết thúc | TTL, quyền tải, giới hạn link, dọn cả đường lỗi |
| **Email hoặc file tải về** | Khó thu hồi bản sao sau khi gửi | Giới hạn phát hành, xác định người nhận, đánh giá rủi ro trước gửi |
| **Queue/DLQ** | Message có payload thô, tồn tại lâu trong retry | TTL, người xem debug, redrive và xử lý message cũ |
| **Search/BI/AI** | Snippet hoặc kết quả dẫn xuất lộ thông tin nguồn | ACL, scope, tính cần thiết, retention và xóa |
| **Log/tracing** | Ghi body hoặc header nhạy cảm | Metadata audit tối thiểu, kiểm soát quyền và thời gian giữ |
| **Backup/DR** | Khôi phục bản cũ đã bị xóa hoặc quyền cũ | Lịch hết hạn, quyền restore, áp lại sự kiện xóa/thu hồi |
| **Staging/test** | Bản production bị gắn nhãn thấp hơn | Synthetic data theo mặc định, ngoại lệ có kiểm soát |
| **Bên nhận ngoài** | Bản sao và chia sẻ tiếp ngoài kiểm soát trực tiếp | Hạn sử dụng, nghĩa vụ bảo vệ, bằng chứng xóa và phối hợp sự cố |

### 12.2. Retention không chỉ phụ thuộc label

Không thể kết luận CONFIDENTIAL phải giữ một năm và RESTRICTED phải giữ sáu tháng chỉ từ tên nhãn. **Thời hạn lưu phụ thuộc mục đích, loại hồ sơ, nghĩa vụ áp dụng và nhu cầu khôi phục được duyệt**, còn nhãn quyết định mức kiểm soát trong thời gian tồn tại. Broker có thể giữ event ngắn cho retry, trong khi nguồn giao dịch giữ hồ sơ theo lịch hợp lệ khác.

### 12.3. Thu hồi và xóa sau chia sẻ

Khi mục đích kết thúc, quyền bị thu hồi, hoặc có yêu cầu xóa hợp lệ:

1. Xác định asset/version, đối tượng được chia sẻ, bản dẫn xuất và toàn bộ bên nhận qua data map.
2. Dừng luồng mới, thu hồi quyền/link/token ở nơi có thể thực hiện.
3. Xử lý bản nguồn, cache, index, export, queue và các bản dẫn xuất theo quy trình được phê duyệt.
4. Điều phối việc xóa/hoàn trả hoặc giới hạn lưu giữ tại bên nhận theo thỏa thuận và nghĩa vụ áp dụng.
5. Với backup bất biến, áp lịch hết hạn, kiểm soát quyền restore và **không để dữ liệu đã xóa bị hồi sinh ngoài phạm vi**.
6. Ghi bằng chứng của từng điểm, phần chưa hoàn tất và ngoại lệ hợp lệ; không tuyên bố xóa toàn bộ nếu chưa kiểm chứng.

Quyền truy cập bị thu hồi **không bảo đảm xóa được bản tải về trước đó**. Do đó sharing policy cần xem xét khả năng thu hồi trước khi cấp download/export, nhất là đối với nhóm dữ liệu nhạy cảm cao.

## 13. Kiểm thử end-to-end và xử lý lỗi

Một policy đẹp trên giấy chưa chứng minh hệ thống an toàn. Cần kiểm tra **đường hợp lệ, đường bị từ chối và đường lỗi** tại từng ranh giới.

| Kịch bản | Kỳ vọng |
| --- | --- |
| User có quyền xem đơn được phân công | Chỉ nhận trường và đơn hợp lệ, không có payload ngoài scope |
| User đổi ID để đọc đơn tenant khác | Bị chặn bởi record/tenant authorization tại server |
| Client tự đổi header label thành PUBLIC | Không thể vượt nguồn phân loại đáng tin |
| File thiếu nhãn hoặc catalog không truy cập được | Không tự phát hành; chặn/review theo policy |
| Policy hoặc owner approval hết hạn | Không kích hoạt quyền dựa trên quyết định cũ |
| Đối tác mới được thêm vào danh sách recipient | Bắt buộc kiểm tra purpose, quyền, điều kiện và thẩm quyền |
| Thêm trường email vào DTO vốn chỉ có mã đơn | Contract test phát hiện hoặc yêu cầu đánh giá lại nhãn |
| Export CSV hàng loạt bằng quyền xem từng bản ghi | Bị chặn nếu chưa có quyền export và hạn mức phù hợp |
| Link tải được forward ra ngoài | Kiểm tra ràng buộc recipient, TTL và khả năng thu hồi theo thiết kế |
| Tài liệu CONFIDENTIAL có snippet ở search | Người không có quyền không thấy snippet, title hoặc thumbnail nhạy cảm |
| Bản redacted còn text layer hoặc EXIF | Không phê duyệt phát hành; phải sửa và kiểm thử lại |
| Đầu ra BI có nhóm thống kê rất nhỏ | Không mặc nhiên hạ nhãn; review khả năng suy luận |
| Consumer đọc message từ DLQ sau khi bị thu hồi | Redrive/consume kiểm tra policy hiện hành, không bypass |
| Lỗi API hoặc transfer job | Log chỉ chứa mã tham chiếu và trạng thái cần thiết, không raw payload |
| File tạm tồn tại sau timeout | Cleanup/lifecycle xử lý theo TTL đã duyệt |
| Restore backup trước khi thay nhãn/xóa | Áp lại quyền mới, trạng thái thu hồi và sự kiện xóa trước khi mở |
| Staging có snapshot dữ liệu thật | Bị phát hiện; chỉ dùng khi có ngoại lệ hợp lệ và kiểm soát tương ứng |

### 13.1. Kiểm tra thứ tự áp dụng chính sách

Đặc biệt quan trọng là **check-then-use gap**: nếu quyền phân công đơn kết thúc sau khi API kiểm tra nhưng trước khi file được tải, hệ thống phải xác định chính sách cần kiểm tra lại ở điểm tải. Với link download có thời hạn dài, độ trễ thu hồi có thể là lỗ hổng có ý nghĩa. Với RESTRICTED, cân nhắc kiểm tra danh tính tại **thời điểm truy xuất** thay vì chỉ khi cấp link.

### 13.2. Không log payload nhạy cảm để chứng minh policy

Audit nên ghi request ID, asset/version, policy version, danh tính/recipient reference, purpose, hành động, quyết định và mã lý do. Không ghi tên khách hàng, số điện thoại, tài liệu hoặc token chỉ để có bằng chứng. Bản thân các ID và nhãn có thể liên kết tới cá nhân; quyền xem và thời hạn giữ audit vẫn phải được đánh giá.

## 14. Vận hành sharing policy: owner, review, exception

| Vai trò | Trách nhiệm |
| --- | --- |
| **Data owner** | Quyết định ranh giới chia sẻ đối với tài sản, phê duyệt trong phạm vi thẩm quyền |
| **Data steward** | Duy trì nhãn, category, inventory, lineage, danh sách luồng và bằng chứng |
| **Business/Product owner** | Chứng minh mục đích, necessity, kết quả, dữ liệu tối thiểu và yêu cầu vận hành |
| **Security** | Thiết kế kiểm soát, DLP, IAM, kênh chia sẻ, xử lý ngoại lệ và sự cố theo thẩm quyền |
| **Privacy/Legal/Compliance** | Xác minh điều kiện/căn cứ xử lý, nghĩa vụ chia sẻ, hợp đồng và các giới hạn áp dụng |
| **Engineering/Platform** | Triển khai PAP/PDP/PEP, field/record scope, TTL, audit, test và đồng bộ bản sao |
| **Bên nhận/đối tác** | Sử dụng đúng phạm vi, bảo vệ, không chia sẻ tiếp trái phép, xử lý retention/xóa |
| **Người chấp nhận rủi ro được ủy quyền** | Chấp nhận hoặc từ chối phần rủi ro còn lại theo quy chế riêng; không thay nghĩa vụ bắt buộc |

### 14.1. Trường hợp phải review lại

- Nhãn hoặc category của dữ liệu đổi; phát hiện secret hoặc dữ liệu nhạy cảm bị bỏ sót.
- Chuyển tài sản sang môi trường có default label thấp hơn.
- Thêm trường, bản ghi, version, thao tác bulk export hoặc khả năng public link.
- Đổi người nhận, tenant, vai trò, đối tác, vị trí xử lý hoặc nhà cung cấp AI.
- Có mục đích mới, yêu cầu dùng dữ liệu dẫn xuất, thay căn cứ/điều kiện xử lý.
- Thay retention, quyền xóa, backup, search index, log hoặc cách khôi phục.
- Phát hiện đường chia sẻ không qua PEP, lỗi phân quyền hoặc bản sao ngoài inventory.

### 14.2. Ngoại lệ phải giới hạn được

Một ngoại lệ có thể được phép nếu chính sách tổ chức và nghĩa vụ áp dụng cho phép, nhưng phải có **mục đích, phạm vi, người duyệt đúng thẩm quyền, biện pháp bù trừ, thời hạn và kiểm tra hậu kiểm**. Không dùng “khẩn cấp” hoặc “CEO yêu cầu” như một giá trị tự động cho phép vượt mọi rào chắn. Khi một điều kiện pháp lý bắt buộc không đạt, data owner không thể dùng phê duyệt nội bộ để bỏ qua.

### 14.3. Chỉ số quản trị

| Chỉ số | Cách đo gợi ý | Giới hạn |
| --- | --- | --- |
| **Policy coverage** | Luồng chia sẻ đã định danh và có policy / luồng tìm thấy trong phạm vi | Các luồng shadow/export thủ công có thể nằm ngoài mẫu số |
| **Thực thi đúng nhãn** | Bài test ALLOW/DENY đúng theo policy / bài kiểm thử đại diện | Cần test cả quyền thực tế và bản dẫn xuất |
| **Export bị chặn đúng** | Các thử nghiệm vượt scope bị từ chối / tổng thử nghiệm vượt scope | Không đồng nghĩa đã phát hiện mọi đường xuất |
| **Số link quá hạn vẫn truy cập được** | Link thực tế còn tải được sau khi hết hạn/thu hồi | Ưu tiên sửa vì quyền thực tế lệch policy |
| **Thời gian lan truyền thay đổi nhãn** | Từ đổi nhãn tới khi ACL/search/consumer cập nhật | Cửa sổ sai lệch có thể gây lộ dữ liệu |
| **Số ngoại lệ quá hạn** | Ngoại lệ đã hết hiệu lực nhưng vẫn được thực thi | Cần khắc phục và thu hồi quyền |
| **Độ phủ xóa bản nhận** | Điểm downstream có bằng chứng xử lý / điểm cần xử lý | Ghi riêng backup hợp lệ chưa hết hạn |
| **Tỷ lệ yêu cầu được giảm dữ liệu** | Số trường, bản ghi, người nhận hoặc bản sao bị loại sau review | Phải kiểm tra nghiệp vụ vẫn đạt kết quả |

**Không tối ưu đơn thuần số lần từ chối chia sẻ.** Một policy từ chối mọi thứ có thể khiến nhân viên tìm đường vòng. Mục tiêu đúng là **cho phép nhu cầu hợp lệ trong phạm vi tối thiểu, chặn nhu cầu không được phép và chứng minh biện pháp thực sự hoạt động**.

## 15. Bài tập tình huống: chia sẻ dữ liệu đơn hàng và hỗ trợ

**Bối cảnh.** Một nền tảng thương mại điện tử có các tài sản sau:

- **A – Hồ sơ đơn hàng**: tên, điện thoại, địa chỉ, mã đơn, trạng thái, giá trị đơn, ghi chú khách hàng; nhãn CONFIDENTIAL.
- **B – Ticket hỗ trợ**: mô tả tự do, ảnh đính kèm, số điện thoại và đôi khi có ảnh giấy tờ; nhãn mặc định INTERNAL, chưa review hết attachment.
- **C – Báo cáo BI**: số đơn theo tỉnh/tháng, một số nhóm chỉ có một hoặc hai đơn; nhóm muốn gắn nhãn PUBLIC.
- **D – File kế hoạch kinh doanh**: bản nội bộ RESTRICTED nhưng được copy sang workspace Marketing mặc định INTERNAL.

Các yêu cầu chia sẻ:

1. Delivery Partner muốn nhận toàn bộ A qua webhook để giao những đơn đã được phân công.
2. Đội Marketing muốn export tất cả ticket B sang SaaS AI để tạo tệp phân khúc khách hàng.
3. Người quản lý muốn gửi C cho đối tác bên ngoài qua link “Anyone with link”, không có ngày hết hạn.
4. Nhân viên Marketing muốn tải D và gửi tới email cá nhân để làm việc tại nhà.

### 15.1. Câu hỏi thực hành

1. Với từng yêu cầu, nêu **nhãn, mục đích, bên nhận, action, dữ liệu cần thiết, điều kiện còn thiếu và quyết định khởi đầu**.
2. Vì sao nhãn INTERNAL của B và workspace Marketing không đủ để cho phép các luồng 2 và 4?
3. Đề xuất phương án **giảm trường hoặc dùng tham chiếu** cho Delivery Partner.
4. Xác định kiểm tra cần thiết trước khi công bố C; vì sao bảng tổng hợp có thể vẫn nhạy cảm?
5. Viết ít nhất năm **negative tests** để chứng minh chính sách chia sẻ hoạt động.
6. Mô tả những điểm dữ liệu phải xử lý khi chấm dứt hợp đồng với Delivery Partner và khi một người yêu cầu xóa dữ liệu hợp lệ.

### 15.2. Đáp án định hướng

**Yêu cầu 1:** không gửi toàn bộ A vì đối tác chỉ cần dữ liệu của **đơn được phân công** và trường phục vụ giao nhận. Có thể gửi mã đơn/tham chiếu và cho tra cứu những trường cần thiết qua API có quyền, hoặc DTO tối thiểu theo thiết kế vận hành được duyệt. Kiểm tra service identity, assignment, tenant, mục đích, bên nhận, retention và giới hạn chia sẻ tiếp.

**Yêu cầu 2:** mục đích phân khúc marketing khác giải quyết yêu cầu hỗ trợ. Nội dung ticket có thể chứa dữ liệu đặc biệt hoặc secret, còn attachment chưa được kiểm tra; nhãn mặc định INTERNAL **không chứng minh an toàn hoặc quyền tái sử dụng**. Từ chối chuyển raw dataset khi chưa xác minh điều kiện xử lý, thẩm quyền, sự cần thiết, trường dữ liệu và nhà cung cấp. Nếu có nhu cầu phân tích hợp lệ, xem xét chỉ dùng thống kê đã giảm dữ liệu.

**Yêu cầu 3:** C dù chỉ chứa số đếm vẫn cần kiểm tra nhóm nhỏ, bộ lọc kết hợp và khả năng suy luận đơn hàng/cá nhân; cần quyết định nhãn của bản dẫn xuất và điều kiện công bố. Link không hạn là rủi ro; cân nhắc kênh xác thực, giới hạn người nhận và thời hạn phù hợp.

**Yêu cầu 4:** file D vẫn kế thừa nhãn RESTRICTED từ nguồn; mặc định INTERNAL của nơi nhận không làm yếu nhãn. Gửi vào email cá nhân có thể vượt quyền và làm phát sinh bản sao ngoài kiểm soát, nên phải từ chối hoặc cung cấp phương án làm việc bảo vệ tương đương theo chính sách.

**Kiểm thử:** client giả label PUBLIC, consumer khác tenant, webhook gửi trường payment/card không cần, user cố export ticket bulk bằng quyền xem, link tải bị forward, index hiển thị snippet sau nâng nhãn, đối tác bị thu hồi nhưng vẫn tra cứu được, log lỗi chứa số điện thoại, restore backup làm hồi sinh dữ liệu đã xóa.

**Kết thúc chia sẻ:** thu hồi thông tin xác thực/quyền kết nối, ngừng webhook, xử lý bản lưu của đối tác và subprocessor theo điều kiện đã duyệt; xác minh cache, queue/DLQ, export, log, BI/index và các bản sao khác. Với backup có nghĩa vụ giữ, ghi lịch hết hạn và biện pháp khi khôi phục; không tuyên bố đã xóa mọi bản nếu chưa có bằng chứng.

## 16. Checklist triển khai Sharing policy theo label

- [ ] Có taxonomy, category tags và tiêu chí bảo vệ theo tác động được phê duyệt.
- [ ] Đã định nghĩa **sharing** gồm view, copy, download, forward, public link, API, export, AI/BI và chia sẻ tiếp.
- [ ] Có asset ID, owner, approved label, version, purpose và lineage đáng tin.
- [ ] Thiếu nhãn, policy, danh tính hoặc điều kiện bắt buộc không trở thành ALLOW mặc định.
- [ ] Đã phân biệt nhãn, điều kiện/căn cứ xử lý, phê duyệt và quyền kỹ thuật.
- [ ] Principal, recipient, tenant, purpose, action, channel và destination được kiểm tra từ nguồn có thẩm quyền.
- [ ] Có field scope, record scope, hạn mức và biện pháp giảm dữ liệu trước khi truyền.
- [ ] Category đặc biệt như secret hoặc dữ liệu cá nhân nhạy cảm kích hoạt kiểm soát phù hợp dù nhãn tổng thể thấp.
- [ ] Việc hạ nhãn chỉ cho bản dẫn xuất đã kiểm tra và được phê duyệt đúng quyền.
- [ ] Có điểm thực thi policy ở API, file download, export, search, message và đường quản trị.
- [ ] Link chia sẻ có giới hạn quyền/thời hạn, xem xét khả năng forward và thu hồi.
- [ ] Đối tác/SaaS/AI được xác minh về mục đích, vai trò, nơi xử lý, retention và chia sẻ tiếp.
- [ ] Header/metadata, log và tracing không chứa nội dung nhạy cảm thừa.
- [ ] Cache, file tạm, queue/DLQ, index, BI, test và backup được kiểm kê và có owner.
- [ ] Retention dựa trên mục đích và nghĩa vụ; không suy trực tiếp thời hạn từ nhãn.
- [ ] Có quy trình thu hồi, xóa và xử lý bản dẫn xuất/đối tác, bao gồm kịch bản restore.
- [ ] Có test phủ định về label giả, sai tenant, field thừa, policy hết hạn, link forward, index và DLQ replay.
- [ ] Quyết định và obligations được lưu với policy version, asset version, người nhận và bằng chứng.
- [ ] Có quy trình ngoại lệ đúng thẩm quyền, thời hạn và kiểm tra hậu kiểm.
- [ ] Thay nhãn, mục đích, bên nhận, nơi lưu hoặc bản dữ liệu kích hoạt rà soát.

**Ghi nhớ:** sharing policy theo label không phải bảng quy đổi đơn giản “PUBLIC được gửi, RESTRICTED bị cấm”. Nó là **cơ chế quyết định và thực thi chia sẻ theo ngữ cảnh**: nhãn cho biết mức bảo vệ, còn purpose, người nhận, hành động, trường/bản ghi, kênh và điều kiện áp dụng quyết định phạm vi hợp lệ. Một chính sách tốt vừa hỗ trợ chia sẻ cần thiết vừa giảm trường, hạn chế bản sao, bảo vệ log và môi trường test, theo dõi retention/xóa, đồng thời có bằng chứng rằng quyền thực tế luôn khớp với quyết định được duyệt.

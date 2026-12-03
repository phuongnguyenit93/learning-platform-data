# Giới hạn quyền theo tài nguyên trong Least Privilege

## 1. Quyền tối thiểu phải gắn với tài nguyên cụ thể

**Least privilege (đặc quyền tối thiểu)** yêu cầu mỗi chủ thể chỉ được thực hiện những hành động cần thiết trên **những tài nguyên cần thiết**, trong **khoảng thời gian và điều kiện phù hợp**. Chỉ đặt tên vai trò `viewer`, `editor` hoặc `admin` chưa đủ: cần xác định vai trò đó được xem, sửa hoặc quản lý **đối tượng nào**.

Ví dụ, trong hệ thống quản lý hóa đơn nhiều doanh nghiệp (multi-tenant), người dùng Alice được xem hóa đơn của doanh nghiệp A. Alice có đăng nhập hợp lệ và có vai trò `invoice_viewer`, nhưng điều đó **không cho phép** Alice xem hóa đơn của doanh nghiệp B. Khi API kiểm tra vai trò mà không kiểm tra hóa đơn được yêu cầu thuộc phạm vi của người gọi, hệ thống có nguy cơ **Broken Object Level Authorization (BOLA)**, thường cũng được nhắc đến dưới tên **IDOR** trong các tình huống truy cập đối tượng qua mã định danh.

Giới hạn theo tài nguyên là phần quan trọng của module **Secure Design Principles**: xác định ranh giới tin cậy, giảm bề mặt tấn công, cấu hình quyền theo hướng mặc định từ chối, bổ sung phòng vệ chiều sâu và kiểm tra quyết định kiến trúc trước triển khai. Bài này tập trung vào **cách xác định, thực thi và chứng minh phạm vi quyền đối với từng tài nguyên**.

**Mục tiêu sau bài học:**

- Phân biệt quyền theo vai trò với quyền theo **tài nguyên, hành động và ngữ cảnh**.
- Thiết kế kiểm tra truy cập đối tượng qua các ranh giới tin cậy, bao gồm API, cơ sở dữ liệu và dịch vụ nền.
- Chỉ ra các lỗ hổng do quyền quá rộng, dữ liệu tenant giả mạo, quyền kế thừa sai và đường truy cập bị bỏ sót.
- Viết yêu cầu kiểm chứng được, lựa chọn control và xây dựng test cho những tình huống vượt quyền.

## 2. Mô hình quyết định quyền: ai, làm gì, với tài nguyên nào?

Một quyết định phân quyền cần xét tối thiểu bốn yếu tố:

| Yếu tố | Câu hỏi | Ví dụ |
|---|---|---|
| **Subject / principal** | Ai thực hiện hành động? Danh tính đã được xác minh ra sao? | Alice, một job export, service account `report-worker` |
| **Action** | Chủ thể muốn làm gì? | `invoice:read`, `invoice:update`, `invoice:export`, `user:grant-role` |
| **Resource** | Đối tượng cụ thể và phạm vi sở hữu là gì? | Hóa đơn `inv-381` thuộc tenant A, dự án P, thư mục báo cáo F |
| **Context / conditions** | Quyền có điều kiện gì không? | Thành viên tenant còn hiệu lực, thời gian truy cập, trạng thái hóa đơn, mục đích được phép |

Có thể biểu diễn một yêu cầu kiểm tra như sau:

```text
authorize(subject, action, resource, context) -> ALLOW | DENY

Ví dụ:
authorize(Alice, invoice:read, invoice_A_381, membership_A) -> ALLOW
authorize(Alice, invoice:read, invoice_B_729, membership_A) -> DENY
authorize(report_worker, invoice:delete, invoice_A_381, job_A) -> DENY
```

Mô hình **mặc định từ chối (default deny)** yêu cầu chỉ cho phép khi có quy tắc cấp quyền hợp lệ. Nếu thiếu đối tượng, không xác định được quan hệ sở hữu hoặc không tính được policy do lỗi hệ thống, không được suy ra quyền `ALLOW`.

### 2.1. Phân biệt xác thực với phân quyền đối tượng

**Authentication** trả lời “đây là ai?”. **Authorization** trả lời “người đó có được làm hành động này trên tài nguyên này không?”. Token hợp lệ chứng minh một tập thông tin danh tính theo cơ chế xác minh; không tự chứng minh người dùng có quyền trên mọi `invoiceId` mà họ gửi.

Chẳng hạn, API `GET /invoices/{invoiceId}` có thể xác thực thành công nhưng vẫn phải xác định quyền trên **hóa đơn tương ứng**. ID là dữ liệu định vị đối tượng, không phải bằng chứng sở hữu; ID dạng UUID khó đoán cũng không thay thế kiểm tra quyền.

### 2.2. “Phạm vi” là một phần của quyền, không chỉ là bộ lọc giao diện

Quyền có thể được giới hạn theo:

- **Một đối tượng:** được đọc hóa đơn `inv-381`, không tự có quyền trên `inv-382`.
- **Một tập đối tượng:** được đọc mọi hóa đơn thuộc dự án P nhưng không thuộc dự án Q.
- **Một tổ chức/tenant:** được truy cập các đối tượng được phép trong tenant A; không tự có quyền ở tenant B.
- **Một quan hệ:** được xem tệp mà người dùng được chia sẻ, nhưng không được sửa hoặc chia sẻ tiếp.
- **Một tập hành động:** được đọc và xuất báo cáo, không được xóa hoặc cấp quyền.
- **Một khoảng thời gian/trạng thái:** quyền truy cập tạm thời hết hiệu lực sau hạn; hóa đơn đã khóa chỉ được xem.

Đưa điều kiện quyền vào phần hiển thị của UI là chưa đủ. Người dùng có thể gọi API trực tiếp hoặc giả mạo request; việc **ẩn nút “Xóa” không thực thi quyền xóa**.

## 3. Xác định cấu trúc tài nguyên và quan hệ sở hữu

Trước khi viết policy, hãy lập sơ đồ tài nguyên: tổ chức → dự án → thư mục → tài liệu, hoặc tenant → hóa đơn → tệp đính kèm. Mỗi loại tài nguyên phải có cách xác định **nguồn sở hữu và người được phép**.

```mermaid
flowchart TD
    T["Tenant A"] --> P["Dự án P"]
    P --> I1["Hóa đơn inv-381"]
    P --> I2["Hóa đơn inv-382"]
    I1 --> F["File đính kèm F"]
    U["Alice: thành viên Tenant A"] -. "Quyền theo vai trò và điều kiện" .-> P
    V["Bob: thành viên Tenant B"] -. "Không có quyền mặc định" .-> I1
```

Sơ đồ giúp phát hiện các câu hỏi cần quyết định trước triển khai: quyền của dự án có tự kế thừa tới hóa đơn không? File đính kèm có quyền riêng không? Khi hóa đơn được chuyển sang dự án khác, quyền nào còn hiệu lực? Khi người dùng rời tenant, các liên kết chia sẻ cũ xử lý thế nào?

### 3.1. Quyền kế thừa cần có quy tắc rõ ràng

Một quy tắc khả thi: thành viên có quyền `project:read` được đọc các báo cáo không hạn chế trong dự án P; tài liệu nhạy cảm có chính sách riêng và yêu cầu quyền bổ sung. Nhưng nếu thiết kế ngầm định **mọi quyền của cha tự động áp dụng cho mọi con**, tài nguyên nhạy cảm có thể vô tình được mở rộng quyền.

Trong tài liệu thiết kế, nên ghi rõ:

| Câu hỏi | Quyết định cần có |
|---|---|
| Quyền từ tài nguyên cha có kế thừa không? | Chỉ định loại tài nguyên và các hành động được kế thừa |
| Quy tắc deny có ưu tiên so với allow không? | Định nghĩa thứ tự đánh giá policy và xử lý trường hợp xung đột |
| Chủ sở hữu có mọi quyền không? | Quy định quyền chủ sở hữu và các hành động vẫn cần cấp riêng |
| Tài nguyên đổi tenant/dự án? | Cập nhật quyền và kiểm tra lại quyền truy cập sau chuyển đổi |
| Liên kết chia sẻ hết hạn hoặc bị thu hồi? | Cách xác định trạng thái hiện tại và thời điểm chấm dứt quyền |

Không có một mô hình kế thừa đúng cho mọi hệ thống. Điều cốt lõi là **mô hình nhất quán, có thể diễn giải và kiểm chứng**.

## 4. Chọn cơ chế phân quyền phù hợp với phạm vi tài nguyên

### 4.1. RBAC: vai trò là điểm bắt đầu, chưa đủ cho quyền trên đối tượng

**Role-Based Access Control (RBAC)** gắn quyền với vai trò, chẳng hạn `invoice_viewer` có khả năng đọc hóa đơn. Nhưng câu “có quyền `invoice:read`” vẫn thiếu phạm vi: đọc hóa đơn nào? Giải pháp là gắn vai trò với **scope** như tenant, dự án hoặc đối tượng và kiểm tra cả hai.

Ví dụ: Alice là `invoice_viewer` **trong tenant A**; Bob là `invoice_editor` **trong tenant B**. Alice không được đọc dữ liệu B, ngay cả khi B có cùng tên loại tài nguyên.

### 4.2. ABAC: kết hợp thuộc tính đã được xác minh

**Attribute-Based Access Control (ABAC)** dùng thuộc tính của người gọi, tài nguyên và ngữ cảnh, như `principal.tenant_memberships`, `invoice.tenant_id`, `invoice.classification` và thời hạn phân quyền.

Chẳng hạn:

```text
ALLOW invoice:read nếu đồng thời:
  - principal đã được xác thực;
  - principal có membership còn hiệu lực trong invoice.tenant_id;
  - vai trò/membership cho phép invoice:read;
  - invoice không nằm trong nhóm cần quyền bổ sung mà principal còn thiếu.
Mọi trường hợp khác: DENY.
```

Lưu ý: `tenant_id` hay vai trò gửi trong request từ client là dữ liệu **không đáng tin cho việc quyết định quyền**. Thuộc tính dùng trong policy phải đến từ danh tính được xác minh và nguồn tài nguyên/chính sách đáng tin; còn tính hiệu lực của membership cần được xử lý khi thu hồi hoặc thay đổi quyền.

### 4.3. ReBAC: quyền xuất phát từ quan hệ với đối tượng

**Relationship-Based Access Control (ReBAC)** phù hợp hệ thống cộng tác và chia sẻ tài liệu, nơi có các quan hệ như `owner`, `editor`, `viewer`, `member_of_project` hoặc `shared_with`. Người dùng có thể được xem tài liệu do được chia sẻ trực tiếp, dù không có vai trò toàn tổ chức.

Với ReBAC, cần kiểm soát cả thao tác **tạo, sửa, thu hồi quan hệ**. Nếu ai cũng có thể tự tạo quan hệ `owner` cho mình thì bộ kiểm tra quyền đọc dù hoạt động chính xác vẫn không ngăn được leo thang đặc quyền.

| Mô hình | Phù hợp khi | Rủi ro nếu triển khai đơn giản hóa |
|---|---|---|
| **RBAC có scope** | Hệ thống có nhóm vai trò ổn định trong tổ chức/dự án | Vai trò toàn cục vô tình cấp quyền trên mọi tenant |
| **ABAC** | Quyền phụ thuộc thuộc tính tài nguyên và trạng thái | Tin thuộc tính client cung cấp hoặc dùng thuộc tính đã lỗi thời |
| **ReBAC** | Quyền chia sẻ dựa trên quan hệ giữa người và tài nguyên | Quan hệ tự tạo được, kế thừa ngoài ý muốn hoặc thu hồi không đồng bộ |

Có thể kết hợp các mô hình, chẳng hạn RBAC quyết định hành động được hỗ trợ, ABAC giới hạn theo tenant và mức độ nhạy cảm, ReBAC bổ sung chia sẻ ngoại lệ. Sự phối hợp phải có ngữ nghĩa rõ: **điều kiện nào bắt buộc đồng thời, điều kiện nào là ngoại lệ và ai có quyền cấp ngoại lệ**.

## 5. Ranh giới tin cậy và điểm thực thi quyền

Trong kiến trúc nhiều lớp, quyết định quyền không nên chỉ tồn tại tại giao diện. Hãy xác định những điểm mà dữ liệu, danh tính hoặc lệnh đi qua ranh giới tin cậy:

```mermaid
flowchart LR
    C["Client: invoiceId, token, dữ liệu tùy ý"] --> A["API: xác thực và phân quyền trên object"]
    A --> S["Service: xử lý yêu cầu trong scope"]
    S --> D["Database: giới hạn dữ liệu và quyền service"]
    S --> Q["Queue: công việc có ngữ cảnh đã kiểm chứng"]
    Q --> W["Worker: kiểm tra quyền tác vụ và IAM tối thiểu"]
    W --> O["Object storage: đường tải có giới hạn"]
```

| Ranh giới | Điều gì có thể bị giả mạo hoặc sử dụng sai? | Control thích hợp |
|---|---|---|
| Client → API | ID đối tượng, tenant ID, role, tham số lọc, header | Xác minh danh tính, kiểm tra quyền tại tài nguyên, không tin các claim tự khai |
| API → service/DB | Scope bị bỏ quên ở một hàm hoặc truy vấn | Truyền ngữ cảnh tin cậy, truy vấn giới hạn scope, policy ở tầng dữ liệu khi phù hợp |
| Service → queue/worker | Payload giả mạo, job chạy sau khi quyền bị thu hồi | Kiểm soát nguồn job, xác thực nội dung, quy tắc kiểm tra quyền tại thời điểm thực thi |
| Worker → object storage | Quyền đọc/ghi quá rộng, key không thuộc tenant | Workload identity riêng, chính sách bucket/prefix phù hợp, tách quyền đọc và ghi |
| Admin → IAM/chính sách | Cấp quyền vượt mức, sửa policy không được phê duyệt | Phân quyền quản trị, phê duyệt thay đổi, audit và kiểm tra drift |

**Defense in depth** bổ sung một lớp kiểm soát độc lập khi có thể. Nhưng hai lớp cùng tin `tenantId` do client đưa tới thì có thể thất bại bởi cùng một dữ liệu giả mạo. Phải kiểm tra **nguồn tin cậy của scope**, không chỉ số lượng control.

## 6. Ví dụ xuyên suốt: API hóa đơn nhiều tenant

Giả sử có endpoint `GET /invoices/{invoiceId}`. Alice là thành viên còn hiệu lực của tenant A và có quyền xem hóa đơn; Bob là thành viên của tenant B. Tài nguyên hóa đơn lưu `invoice_id`, `tenant_id`, trạng thái và dữ liệu chi tiết. Hệ thống cần bảo đảm người dùng chỉ xem được hóa đơn có quyền, kể cả khi họ biết ID hợp lệ của người khác.

### 6.1. Đặt yêu cầu có thể kiểm thử

| Mã | Requirement | Bằng chứng cần có |
|---|---|---|
| LP-01 | Mọi lần đọc hóa đơn phải có danh tính hợp lệ và quyền trên hóa đơn đích | Test ẩn danh, sai vai trò, chéo tenant |
| LP-02 | Tập kết quả tìm kiếm, danh sách, đếm, báo cáo và xuất dữ liệu chỉ chứa đối tượng trong phạm vi được phép | Test cả endpoint đơn lẻ và collection/query/export |
| LP-03 | Khi thiếu/không tính được quyết định quyền, không trả về dữ liệu nhạy cảm | Test lỗi/timeout của policy hoặc membership service |
| LP-04 | Danh tính ứng dụng/worker chỉ có quyền cần thiết tại DB và storage | Review policy hiệu lực và test vượt quyền |
| LP-05 | Thu hồi membership hoặc quyền chia sẻ phải có hiệu lực trong thời gian đã công bố | Test truy cập trước/sau thu hồi, kể cả cache và job đã xếp hàng |
| LP-06 | Thao tác cấp/chuyển quyền và các truy cập bị từ chối quan trọng phải có dấu vết phù hợp | Kiểm tra audit không lộ token hoặc nội dung hóa đơn |

### 6.2. Mã giả minh họa cho đọc một hóa đơn

Mã sau cho thấy việc ràng buộc **phạm vi đã được xác minh** với truy vấn và kiểm tra quyền tài nguyên. Đây là mã giả; giao diện repository, policy và kiểu lỗi cần được hiện thực hóa theo hệ thống thực.

```python
def get_invoice(request, invoice_id):
    principal = authenticate(request)  # Xác minh phiên/token.
    if principal is None:
        return response(401)

    try:
        # Các membership đang hiệu lực được lấy từ nguồn đáng tin.
        allowed_tenants = policy.allowed_tenants(principal, "invoice:read")
        if not allowed_tenants:
            return response(404)

        # Query phải ràng buộc cả ID đối tượng lẫn tập tenant được phép.
        invoice = repository.find_invoice(
            invoice_id=invoice_id,
            tenant_ids=allowed_tenants,
        )
        if invoice is None:
            return response(404)

        # Kiểm tra thêm các điều kiện tại đối tượng: chia sẻ, trạng thái,
        # phân loại nhạy cảm hoặc yêu cầu nghiệp vụ đặc biệt.
        if not policy.can(principal, "invoice:read", invoice):
            audit.denied(principal.id, "invoice:read", invoice_id)
            return response(404)

    except PolicyUnavailable:
        # Chưa có quyết định hợp lệ thì không trả dữ liệu.
        audit.policy_error(principal.id, "invoice:read")
        return response(503)

    return response(200, serialize_allowed_fields(invoice))
```

**Giải thích các quyết định:**

1. `authenticate` không nhận role hay `tenantId` từ request làm bằng chứng quyền; nó xác minh thông tin nhận dạng bằng cơ chế đáng tin.
2. `allowed_tenants` được tính từ membership có hiệu lực, không giả định một người chỉ thuộc một tenant.
3. Truy vấn ràng buộc `invoice_id` và tenant scope trước khi trả dữ liệu. Kiểm tra `policy.can` xử lý những điều kiện cụ thể hơn mà bộ lọc tenant không thể hiện hết.
4. Khi dịch vụ quyền lỗi, API từ chối theo hướng an toàn; phản hồi `503` trong ví dụ cho biết sự cố tạm thời nhưng **không cấp dữ liệu**.
5. `404` có thể được dùng để tránh tiết lộ sự tồn tại của hóa đơn không có quyền; chọn `403` hoặc `404` theo chính sách tiết lộ thông tin, không xem mã HTTP là biện pháp phân quyền.

Không được coi mã giả là giải pháp hoàn chỉnh. Trong hệ thống thực, cần xử lý ngoại lệ cơ sở dữ liệu, log/audit khi từ chối sớm, tính mới của membership, sự thay đổi quyền đồng thời và mọi đường đọc ngoài endpoint này. Không nên xây dựng phản hồi khác biệt đủ để người gọi suy ra sự tồn tại của đối tượng khi yêu cầu bảo mật không cho phép.

### 6.3. Giới hạn ngay ở truy vấn dữ liệu

Với API đọc danh sách, chỉ kiểm tra từng hóa đơn **sau khi đã truy vấn toàn bộ tập dữ liệu** có thể vừa tốn tài nguyên vừa tạo nguy cơ rò rỉ qua tổng số dòng, phân trang, tìm kiếm hoặc aggregate. Thông thường cần áp dụng điều kiện phạm vi **trước khi tính kết quả trả về**.

```sql
-- Mẫu truy vấn: :authorized_tenant_ids phải được tính từ policy đáng tin.
SELECT invoice_id, tenant_id, amount, created_at
FROM invoices
WHERE tenant_id IN (:authorized_tenant_ids)
  AND status = 'ACTIVE'
ORDER BY created_at DESC
LIMIT :page_size OFFSET :offset;
```

Đây là SQL minh họa; cách bind một danh sách tenant phụ thuộc DB driver, cần dùng tham số hóa đúng cách hoặc bảng tạm/điều kiện tương đương. Không nối trực tiếp danh sách ID từ client vào câu SQL. Nếu tập quyền còn phụ thuộc mức nhạy cảm hoặc chia sẻ đối tượng, **chỉ lọc theo tenant là chưa đủ**; cần đưa quy tắc đó vào truy vấn, tầng dữ liệu hoặc dùng phương án tương đương đã kiểm chứng.

**Kiểm tra các luồng dễ bị bỏ sót:**

- `GET /invoices/{id}`: truy xuất một đối tượng theo ID.
- `GET /invoices`: danh sách, tìm kiếm, phân trang, số bản ghi và thống kê tổng tiền.
- `POST /invoices/export`: sinh file ngoài luồng HTTP và đưa lên storage.
- Tệp đính kèm và đường tải file trực tiếp.
- API GraphQL, batch endpoint, webhook, công cụ hỗ trợ vận hành và job nền.
- Các tác vụ sửa/xóa/chuyển tenant hoặc chia sẻ đối tượng, kể cả khi giao diện không hiển thị nút.

Một lỗi BOLA có thể nằm ở **một endpoint phụ** dù endpoint chính đã được bảo vệ tốt.

## 7. Giới hạn quyền tài nguyên ở hạ tầng và dịch vụ nền

### 7.1. Quyền của workload theo tài nguyên cụ thể

Service account không nên được cấp `read:*` hoặc `write:*` chỉ để tiện triển khai. Ví dụ một worker chỉ cần đọc báo cáo của một tập tenant và ghi file vào một vùng storage xác định; quyền xóa backup hoặc thay đổi IAM không liên quan đến nhiệm vụ đó.

| Chủ thể | Công việc | Quyền cần thiết | Quyền nên tránh |
|---|---|---|---|
| API đọc hóa đơn | Truy xuất hóa đơn theo policy | Đọc dữ liệu hóa đơn trong scope được cho phép | Sửa schema, xóa bảng, quản trị người dùng DB |
| Worker xuất báo cáo | Đọc dữ liệu cần xuất và tạo file | Đọc tập dữ liệu đã giới hạn; ghi object vào prefix/bucket được phân bổ | Đọc mọi tenant, xóa mọi bucket, quản trị IAM |
| Dịch vụ gửi thông báo | Gửi trạng thái đơn hàng/hóa đơn | Đọc một số metadata tối thiểu của công việc | Đọc toàn bộ nội dung hóa đơn và bí mật thanh toán |
| Nhân viên hỗ trợ | Xem trạng thái theo yêu cầu hỗ trợ | Metadata hoặc truy cập có phê duyệt trong thời hạn | Quyền toàn cục không hạn chế và không audit |

Đừng chỉ kiểm tra chữ `ReadOnly` trong tên role. Chính sách cần xét **action thực tế**, tài nguyên được ràng buộc, điều kiện và ảnh hưởng của chính sách khác cùng có hiệu lực. Một policy rộng có thể ghi đè mục tiêu giới hạn của một policy hẹp tùy mô hình phân quyền nền tảng.

### 7.2. Ví dụ quyền object storage theo prefix

Giả sử có bucket `company-reports` và worker chuyên cho tenant A chỉ được đọc các báo cáo được phép tại `tenant-a/reports/`. Một policy minh họa theo kiểu quyền tài nguyên có thể có dạng:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": ["s3:GetObject"],
      "Resource": ["arn:aws:s3:::company-reports/tenant-a/reports/*"]
    }
  ]
}
```

Đây là ví dụ theo **cú pháp IAM của Amazon S3**; chính sách thực tế còn phụ thuộc các quyền khác, cấu hình bucket, khóa mã hóa và mô hình truy cập. Chỉ gắn policy trên **không bảo đảm** worker bị giới hạn nếu danh tính còn nhận quyền rộng từ các policy khác hoặc có thể giả mạo/chuyển sang danh tính quyền cao. Cần kiểm tra **quyền hiệu lực** và thử truy cập ngoài prefix. Nếu worker phục vụ nhiều tenant bằng một danh tính, phải phân tích cách hạn chế thiệt hại khi danh tính đó bị chiếm; cân nhắc danh tính tách theo tác vụ/tenant hoặc một cơ chế cô lập phù hợp.

### 7.3. Cơ sở dữ liệu là lớp phòng vệ bổ sung

Có thể dùng quyền SQL, schema riêng, row-level security (RLS) hoặc tài khoản chuyên dụng để hạn chế dữ liệu mà dịch vụ truy cập. RLS hữu ích để thực thi chính sách tại tầng dữ liệu, nhưng cần chú ý:

- Policy gắn với **đúng danh tính và ngữ cảnh**; giá trị tenant truyền vào phiên DB không được lấy mù quáng từ client.
- Quyền bypass RLS, chủ sở hữu bảng, tài khoản quản trị và kết nối nền phải được thiết kế cẩn thận.
- Connection pool phải tránh rò rỉ ngữ cảnh tenant giữa hai request; cần làm rõ phạm vi transaction và dọn ngữ cảnh.
- Quyền đọc, ghi, cập nhật, xóa và các truy vấn phụ đều phải được kiểm tra đúng.
- Nếu API và RLS cùng tin một tham số tenant giả mạo, đây vẫn có thể là **một điểm lỗi chung**, không phải hai lớp độc lập thực sự.

RLS và kiểm tra ở API có thể bổ sung nhau, nhưng phải kiểm chứng bằng yêu cầu thực tế. Cơ chế phân quyền DB không thay thế kiểm tra quyền nghiệp vụ đối với những điều kiện phức tạp chưa được mô hình hóa ở database.

## 8. Công việc bất đồng bộ, URL tải và quyền bị thu hồi

### 8.1. Queue và worker: ủy quyền phải có phạm vi

Một lỗi thường gặp là API đã xác thực người dùng rồi đưa `tenantId` và `resourceId` vào queue; worker tin hoàn toàn vào payload và có quyền toàn cục. Khi người dùng thay được payload hoặc job được tạo từ đường khác, worker trở thành **confused deputy**: dịch vụ có quyền mạnh làm hành động thay cho tác nhân không đủ quyền.

Một thiết kế tốt cần quyết định rõ:

1. Ai được tạo job, với tài nguyên và hành động nào? Kiểm tra quyền **trước khi nhận việc**.
2. Payload job được kiểm tra nguồn/định dạng và có ngữ cảnh đáng tin như thế nào?
3. Worker lấy quyền từ đâu và xác thực lại những điều kiện nào trước khi đọc dữ liệu?
4. Nếu membership bị thu hồi sau khi xếp hàng thì job có tiếp tục không, và tại mốc nào phải kiểm tra lại?
5. Workload identity của worker được giới hạn tài nguyên nào, và đường truy cập storage có vượt scope không?

**Quyền tại thời điểm đặt job không tự động là quyền vĩnh viễn.** Cần mô tả tính nhất quán, giới hạn thời gian, cách dừng job đang chạy và hậu quả của việc thu hồi quyền.

### 8.2. URL ký sẵn không tự giải quyết quyền tài nguyên

Một URL tải có chữ ký thường đóng vai trò như **bearer capability**: người có URL hợp lệ có thể dùng nó trong thời hạn và phạm vi được cấp. Tạo URL sau khi kiểm tra quyền giúp giảm rủi ro, nhưng nếu URL bị chia sẻ hoặc người dùng mất quyền sau đó, URL có thể vẫn còn hiệu lực tùy nền tảng và cơ chế thu hồi.

Để giảm rủi ro, cần giới hạn object và hành động, thời gian sống phù hợp, tránh ghi URL nhạy cảm vào log hoặc công khai, và quy định kiểm tra lại quyền ở endpoint tải nếu nghiệp vụ cần thu hồi tức thời. Đừng nhầm “key object khó đoán” hoặc “URL có chữ ký” với cơ chế kiểm tra quyền luôn theo thời gian thực.

### 8.3. Kiểm tra quyền và thời điểm sử dụng (TOCTOU)

Trong thao tác sửa/xóa, tài nguyên hoặc membership có thể đổi trạng thái giữa **lúc kiểm tra quyền** và **lúc thực hiện thay đổi**. Đây là dạng rủi ro *time-of-check to time-of-use* (TOCTOU).

Với thao tác nhạy cảm, có thể cần transaction, ràng buộc điều kiện ngay ở câu lệnh cập nhật, kiểm tra phiên bản tài nguyên hoặc một cơ chế tương đương để bảo đảm thao tác vẫn hợp lệ tại thời điểm thực thi. Ví dụ, yêu cầu chuyển chủ sở hữu hóa đơn cần xác minh quyền trên **cả nguồn và đích** khi nghiệp vụ yêu cầu, đồng thời tránh cập nhật tài nguyên đã bị chuyển tenant giữa chừng.

## 9. Kiểm thử quyền theo tài nguyên: đừng chỉ test vai trò

Một bộ test tốt cần tạo **nhiều người dùng, nhiều vai trò, nhiều tenant và nhiều tài nguyên** để kiểm tra tổ hợp quyền. Bên cạnh test cấp quyền hợp lệ, cần thử những trường hợp người dùng có danh tính thật nhưng không có quyền trên đối tượng đích.

| Test ID | Chủ thể / hành động | Đối tượng | Kỳ vọng | Yêu cầu |
|---|---|---|---|---|
| T01 | Alice (viewer A) đọc hóa đơn A được phép | Invoice A1 | Thành công, chỉ trả trường cho phép | LP-01 |
| T02 | Alice (viewer A) đọc hóa đơn tenant B | Invoice B1 | Từ chối, không lộ dữ liệu B | LP-01 |
| T03 | Alice chỉ có quyền đọc thử cập nhật hóa đơn A | Invoice A1 | Từ chối, không ghi thay đổi | LP-01 |
| T04 | Người dùng chưa đăng nhập đọc hóa đơn | Invoice A1 | Từ chối, không lộ nội dung | LP-01 |
| T05 | Alice sửa `tenantId` trong query/body/header | Invoice B1 | Không mở rộng được scope | LP-01 |
| T06 | Alice tìm kiếm, phân trang hoặc đếm hóa đơn | Collection A+B | Chỉ phản ánh đối tượng được phép | LP-02 |
| T07 | Alice xuất file chứa hóa đơn tenant B | Export B | Không tạo file/job trái phép | LP-02 |
| T08 | Thiếu quyết định từ policy service | Invoice A1 | Fail securely; không trả dữ liệu | LP-03 |
| T09 | Worker A thử đọc object trong prefix tenant B | Object B | Bị chính sách storage/IAM từ chối | LP-04 |
| T10 | Alice bị thu hồi membership rồi thử đọc lại | Invoice A1 | Bị từ chối trong thời hạn thu hồi đã quy định | LP-05 |
| T11 | Job đã xếp hàng trước khi quyền bị thu hồi | Export A | Tuân thủ quy tắc kiểm tra lại và dừng/từ chối đã chọn | LP-05 |
| T12 | Thử chia sẻ tài liệu không có quyền cấp chia sẻ | Resource A1 | Không tạo quan hệ hoặc link cấp quyền | LP-01, LP-06 |
| T13 | Quyền bị từ chối hoặc bị thay đổi | Resource phù hợp | Có audit đáp ứng yêu cầu, không chứa bí mật | LP-06 |

### 9.1. Đọc phản hồi chưa đủ để xác nhận từ chối

Với `DELETE`, `UPDATE`, `EXPORT`, `SHARE` hoặc `GRANT_ROLE`, API có thể trả `403` nhưng thực tế vẫn tạo job, sửa database hoặc phát hành URL trước khi trả lỗi. Kiểm thử cần đối chiếu **trạng thái sau thao tác** ở DB, queue, storage và quan hệ quyền. Nếu phát hiện thay đổi trái phép, testcase thất bại dù HTTP status cho thấy bị từ chối.

### 9.2. Kiểm thử dạng ma trận và đối chiếu phép biến đổi

Một phương pháp thực tế là tạo bảng `(principal, action, resource, context, expected)` rồi chạy cùng bộ test qua mọi API/đường xử lý cùng thao tác. Có thể bổ sung **metamorphic testing**: thay một thuộc tính đáng lẽ không mở quyền (ví dụ ID từ tài nguyên A sang B, hoặc role từ viewer sang một role không có quyền đọc) thì kết quả không được chuyển từ DENY sang ALLOW.

Trạng thái `PASS` chỉ có ý nghĩa với **phiên bản, môi trường và đường xử lý đã kiểm thử**. Kiểm tra một route không chứng minh tất cả route còn lại đều được bảo vệ.

## 10. Ma trận quyết định thiết kế trước khi triển khai

Trước khi chọn thư viện RBAC, policy engine, RLS hay cơ chế chia sẻ, lập ma trận truy vết theo rủi ro và tài nguyên:

| Nguy cơ | Quyết định thiết kế | Control tại các lớp | Bằng chứng chấp nhận |
|---|---|---|---|
| Đọc hóa đơn chéo tenant | Quyền phải gắn với tenant và hóa đơn thực tế | API object authorization, truy vấn có scope, RLS nếu phù hợp | Test T02, T05, T06 và review nguồn tenant đáng tin |
| Cấp quyền vượt phạm vi | Chỉ chủ thể có quyền quản lý mới cấp được role/quan hệ | Phân quyền `grant/share`, giới hạn role có thể cấp, audit | Test T12 và rà soát policy cấp quyền |
| Worker truy cập dữ liệu quá rộng | Phân tách nhiệm vụ và danh tính dịch vụ | IAM tài nguyên cụ thể, kiểm soát DB/storage, job validation | Test T09 và đánh giá effective IAM |
| Quyền thay đổi nhưng cache/job vẫn hợp lệ | Định nghĩa thời hạn hiệu lực và kiểm tra lại | Version/revocation, hạn cache, worker revalidation | Test T10–T11, đo thời gian thu hồi |
| Policy engine không sẵn sàng | Mọi thao tác nhạy cảm phải từ chối khi thiếu quyết định hợp lệ | Default deny, timeout handling, audit/error monitoring | Test T08 và xác nhận không có side effect |

Khi đánh giá, hãy ghi rõ lý do lựa chọn: bao nhiêu tenant, có cần chia sẻ chéo tenant hay không, tài nguyên nhạy cảm đến đâu, có nhiều đường đọc không, cơ chế thu hồi quyền có yêu cầu tức thời không, và tải của policy engine tác động thế nào. Quyết định nên có chủ sở hữu và điều kiện phải đánh giá lại khi kiến trúc thay đổi.

## 11. Những sai lầm phổ biến

### Chỉ kiểm tra `isAuthenticated` hoặc role toàn cục

Điều đó cho phép mọi người dùng cùng role truy cập đối tượng của nhau. **Khắc phục:** ràng buộc role với tài nguyên hoặc scope; kiểm tra hành động và quyền trên từng object.

### Tin `tenantId`, `ownerId` hoặc `role` từ client

Người dùng có thể sửa URL, body và header. **Khắc phục:** lấy danh tính từ quy trình xác thực, kiểm tra membership từ nguồn đáng tin, lấy chủ sở hữu từ dữ liệu đối tượng và đối chiếu trong policy.

### Dùng ID khó đoán thay cho phân quyền

UUID giúp hạn chế đoán ID trong một số trường hợp nhưng không ngăn đối tượng được chia sẻ nhầm, URL bị lộ, log bị đọc hoặc người dùng có ID hợp lệ. **Khắc phục:** kiểm tra quyền trên đối tượng ở mỗi đường truy cập.

### Chỉ lọc ở UI hoặc kiểm tra sau khi đã xuất dữ liệu

Ẩn một kết quả tìm kiếm hoặc nút hành động không bảo vệ API. Nếu export chạy bằng worker rộng quyền, dữ liệu có thể đã bị ghi ra file trước khi lớp lọc UI được áp dụng. **Khắc phục:** đưa kiểm tra scope vào điểm thực thi thực sự và truy vấn dữ liệu; kiểm thử side effect.

### Cấp `*` cho IAM để sửa lỗi thiếu quyền

Quyền wildcard có thể mở rộng thiệt hại khi workload bị chiếm. **Khắc phục:** tìm hành động/tài nguyên thực sự thiếu, cấp đúng scope, dùng identity riêng và xác minh quyền hiệu lực. Không giả định tên role hoặc một policy nhỏ quyết định toàn bộ quyền.

### Bỏ qua thu hồi quyền và cache

Người dùng đã rời tổ chức nhưng job nền, token, URL tải hoặc cache quyền có thể vẫn cho truy cập. **Khắc phục:** định nghĩa chính sách thu hồi, thời điểm kiểm tra lại, giới hạn hiệu lực và test theo thời gian cam kết.

### Không kiểm tra quyền cấp quyền

Một người được sửa tài liệu không nhất thiết được mời người khác hoặc chuyển ownership. **Khắc phục:** quản lý `share`, `grant`, `transfer`, `delete` như những hành động riêng có yêu cầu và test riêng.

## 12. Bài tập: thiết kế quyền cho kho tài liệu dự án

Một tổ chức có hai dự án P và Q. Mai là thành viên dự án P, có quyền đọc và cập nhật tài liệu thông thường trong P. Dũng là thành viên dự án Q. Một tài liệu nhạy cảm S nằm trong P và chỉ được xem khi có quyền bổ sung `sensitive:read`. Một API `GET /documents/{id}` hiện chỉ kiểm tra người gọi có role `project_member` toàn cục. Worker tạo bản PDF từ tài liệu theo job gồm `documentId` và `projectId` do client gửi. Người dùng có thể tải file qua link còn hiệu lực một ngày.

**Yêu cầu:**

1. Nêu những đường vượt quyền có thể xảy ra và ranh giới tin cậy liên quan.
2. Định nghĩa policy cho `document:read`, `document:update` và `document:export` trên tài nguyên của dự án P, Q và tài liệu S.
3. Đề xuất control ở API, worker, dữ liệu và storage để bảo đảm quyền theo tài nguyên.
4. Viết ít nhất bốn testcase gồm một trường hợp thu hồi quyền và một trường hợp lỗi policy service.

### Gợi ý lời giải

API có thể cho Dũng đọc tài liệu P vì chỉ kiểm tra role toàn cục; Mai có thể xem S dù thiếu `sensitive:read`; worker có thể xuất Q nếu tin `projectId` từ client; URL được chia sẻ có thể tiếp tục tải trong thời hạn ngay sau khi người dùng bị thu hồi quyền.

Một policy mẫu:

```text
ALLOW document:read nếu:
  principal còn membership ở document.project_id
  AND có quyền document:read trong project đó
  AND (document không nhạy cảm OR có thêm sensitive:read)

ALLOW document:update nếu:
  principal còn membership ở document.project_id
  AND có quyền document:update
  AND thỏa chính sách cập nhật đối với tài liệu hiện tại

ALLOW document:export nếu:
  principal được document:read và document:export
  AND job dùng document/project đã đối chiếu từ dữ liệu tin cậy

Mọi trường hợp còn lại: DENY.
```

**Control:** API kiểm tra đối tượng thật trước khi trả hoặc tạo job; truy vấn theo project scope; worker chỉ xử lý job xác thực nguồn và kiểm tra lại điều kiện theo chính sách nghiệp vụ; danh tính worker chỉ đọc đúng kho tài liệu và ghi đúng vùng storage; file tải phải có chính sách quyền hoặc URL giới hạn và mô hình thu hồi đã được chọn.

**Test:** Dũng đọc tài liệu P phải bị từ chối; Mai không đọc S khi thiếu quyền bổ sung; Mai gửi job export Q phải bị từ chối và không tạo file; Mai được cấp rồi bị thu hồi membership P phải mất quyền theo thời gian đã cam kết; policy service timeout không được tạo PDF hay trả dữ liệu; người khác dùng ID hoặc link tải ngoài quyền phải thất bại trong phạm vi chính sách đã định.

## 13. Checklist review quyền theo tài nguyên

- [ ] Danh mục tài nguyên, hành động và cấu trúc tenant/dự án/đối tượng đã rõ.
- [ ] Nguồn danh tính, membership, sở hữu và thuộc tính dùng trong policy là đáng tin cậy.
- [ ] Role được giới hạn theo tenant, project, object hoặc điều kiện rõ ràng; không cấp quyền toàn cục ngoài nhu cầu.
- [ ] API kiểm tra quyền trên từng tài nguyên; ID hợp lệ hoặc UUID không bị xem là bằng chứng quyền.
- [ ] Danh sách, tìm kiếm, đếm, thống kê, export và job nền tuân theo cùng phạm vi dữ liệu.
- [ ] Chính sách của DB, service account và object storage hạn chế tài nguyên thực sự được truy cập.
- [ ] Mọi hành động nhạy cảm như chia sẻ, chuyển chủ sở hữu, cấp quyền, sửa và xóa có policy riêng.
- [ ] Trạng thái mặc định và khi policy/membership service lỗi là từ chối an toàn.
- [ ] Có cơ chế và thời hạn thu hồi quyền cho token, cache, job, file và URL tải.
- [ ] Đã đánh giá ranh giới tin cậy, điểm lỗi chung, điều kiện chuyển tenant và trạng thái bất đồng bộ.
- [ ] Có test âm tính chéo tenant/chéo object, kiểm thử side effect và bằng chứng gắn với phiên bản, môi trường.

**Điểm cốt lõi:** Least privilege theo tài nguyên yêu cầu kiểm soát đồng thời **chủ thể – hành động – đối tượng – ngữ cảnh** ở mọi đường xử lý liên quan. Phạm vi quyền phải được tính từ dữ liệu đáng tin, thực thi tại API và các lớp dữ liệu/dịch vụ phù hợp, từ chối khi không có quyết định hợp lệ và được kiểm chứng bằng các tình huống vượt quyền. Đây là cách giảm thiệt hại khi một thành phần thất bại và biến nguyên tắc thiết kế an toàn thành yêu cầu kiến trúc có thể đánh giá **trước khi triển khai**.

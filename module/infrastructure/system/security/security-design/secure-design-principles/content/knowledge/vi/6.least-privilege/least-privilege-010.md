# Thiết kế privilege granularity

## 1. Privilege granularity là gì và vì sao quan trọng?

**Privilege granularity (độ hạt của đặc quyền)** là mức độ chi tiết mà một hệ thống có thể **mô tả, cấp phát, kiểm tra và thu hồi quyền**. Quyền có thể rất rộng, chẳng hạn “người dùng được quản trị hệ thống”, hoặc rất cụ thể, chẳng hạn “giảng viên A được chấm bài của lớp X trong học kỳ hiện tại nhưng không được công bố điểm hoặc xem bài của lớp Y”.

Trong nguyên tắc **least privilege (đặc quyền tối thiểu)**, chủ thể chỉ nên có đúng khả năng cần thiết để hoàn thành một nhiệm vụ. Muốn làm được điều này, kiến trúc phải cung cấp đơn vị quyền đủ chi tiết để thể hiện các ranh giới nghiệp vụ thực sự. Nếu hệ thống chỉ có `admin` và `user`, người quản lý một lớp có thể phải được cấp quyền `admin` chỉ để sửa lịch học; đây là dấu hiệu **độ hạt quyền quá thô**.

Ngược lại, nếu mỗi bản ghi, mỗi nút bấm và mỗi tình huống hiếm đều tạo một role riêng, hệ thống có thể xuất hiện **role explosion**: khó hiểu chính sách, khó kiểm toán, chậm vận hành và dễ cấp nhầm quyền. Thiết kế tốt tìm độ chi tiết **đủ để ngăn truy cập ngoài nhu cầu** nhưng vẫn **đơn giản để thực thi, chứng minh và duy trì**.

### 1.1. Ví dụ nhanh về ba mức độ hạt

Giả sử nền tảng đào tạo có khóa học, học viên, giảng viên, bài nộp và điểm số:

| Thiết kế | Quyền được mô tả | Vấn đề hoặc lợi ích |
| --- | --- | --- |
| **Quá thô** | `admin` được đọc/sửa/xóa toàn bộ dữ liệu học tập | Khó giới hạn tác động khi tài khoản bị lộ hoặc thao tác sai. |
| **Có phân tách chức năng** | `grade:read`, `grade:update`, `grade:publish` | Phân biệt đọc, chấm và công bố, nhưng chưa phân biệt lớp/tenant. |
| **Có phạm vi và điều kiện** | `grade:update` **chỉ** đối với bài của lớp được phân công, khi kỳ chấm đang mở | Phù hợp trách nhiệm nghiệp vụ; có thể kiểm thử truy cập ngoài phạm vi. |

**Mục tiêu không phải đạt hạt nhỏ nhất về mặt kỹ thuật.** Mục tiêu là để một quyền được cấp không kéo theo những khả năng khác có tác động lớn hơn hoặc không liên quan đến nhiệm vụ.

## 2. Mô hình hóa một quyết định phân quyền

Một quyền tốt không nên chỉ là một chuỗi `read` hoặc `write`. Nó cần được hiểu trong mối quan hệ với **chủ thể, hành động, đối tượng, ngữ cảnh và thời gian**.

Một cách biểu diễn khái niệm:

```text
Decision = Authorize(
    subject,        # người dùng / service identity đã xác thực
    action,         # thao tác nghiệp vụ cụ thể
    resource,       # đối tượng hoặc tập tài nguyên
    context,        # tenant, quan hệ, trạng thái, môi trường...
    policy_version  # bộ chính sách có hiệu lực
)

ALLOW chỉ khi tất cả điều kiện bắt buộc đều được xác minh là đúng.
DENY khi không có quy tắc cho phép phù hợp hoặc khi kiểm tra không xác định.
```

Một grant (quyền được cấp) có thể được diễn đạt như bộ điều kiện:

> **Chủ thể S** có thể thực hiện **hành động A** trên **tài nguyên R**, chỉ trong **phạm vi P**, khi **điều kiện C** đúng và **thời hạn T** còn hiệu lực.

Ví dụ: “Nhân viên hỗ trợ được xem *trạng thái xử lý* của ticket thuộc tenant được phân công trong ca trực, nhưng không được đọc nội dung bí mật hoặc tải tệp đính kèm.”

Các thành phần của quyết định phải có **nguồn dữ liệu đáng tin cậy**: danh tính từ token/session đã kiểm chứng; quan hệ với tài nguyên từ hệ thống nghiệp vụ; trạng thái tài nguyên từ dữ liệu có kiểm soát; thông tin tenant từ nguồn được xác minh. Không dùng giá trị `role=admin` hoặc `tenant_id` do client tự khai như bằng chứng được cấp quyền.

### 2.1. Phân biệt permission, role, policy và grant

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Permission** | Một khả năng nghiệp vụ có tên và nghĩa rõ | `submission:read`, `grade:publish`. |
| **Role** | Tập permission gắn với trách nhiệm | `instructor`, `grader`, `course-owner`. |
| **Policy** | Quy tắc quyết định cho phép/từ chối, có thể xét thuộc tính và quan hệ | Giảng viên chỉ cập nhật bài của lớp được giao. |
| **Grant / role binding** | Việc gán quyền hoặc vai trò cho một chủ thể trong phạm vi xác định | Giảng viên M là `grader` của lớp L trong học kỳ K. |
| **Entitlement có hiệu lực** | Khả năng thực tế sau khi xét nhiều grant, policy, trạng thái và thời hạn | M được sửa điểm chưa công bố của học viên thuộc lớp L, không được sửa lớp khác. |

Một tên vai trò không đủ để quyết định mọi đối tượng mà người đó được truy cập. `instructor` cần kết hợp **lớp nào**, **thuộc tổ chức nào** và **trong điều kiện nào**. Nếu gộp tất cả vào role kiểu `instructor-class-1001-fall-2026`, hệ thống dễ phát sinh số lượng vai trò khổng lồ; thay vào đó role có thể đi cùng **binding theo tài nguyên**.

## 3. Những chiều cần xem xét khi chọn độ hạt quyền

| Chiều | Từ quyền rộng đến quyền hẹp | Câu hỏi kiến trúc |
| --- | --- | --- |
| **Chủ thể (subject)** | Cả nhóm người → vai trò → danh tính/nhóm cụ thể | Ai thực sự cần quyền? Dịch vụ có identity riêng không? |
| **Hành động (action)** | `manage:*` → `update` → `grade:publish` | Đọc, sửa, xóa, xuất, duyệt, phân quyền có thể tách riêng không? |
| **Tài nguyên (resource)** | Toàn hệ thống → tenant → dự án/lớp → từng đối tượng | Hành động này ảnh hưởng đến bao nhiêu tài sản? |
| **Phần dữ liệu (field/data)** | Toàn bản ghi → tập trường → dữ liệu đã làm mờ | Có cần xem điểm nhưng không xem dữ liệu cá nhân khác không? |
| **Ngữ cảnh (context)** | Mọi trạng thái → theo trạng thái, nguồn, quan hệ hoặc mục đích | Có chỉ được công bố sau khi kết quả được duyệt không? |
| **Thời gian (time)** | Không hết hạn → thời hạn dự án → quyền tạm thời | Có nên tự thu hồi sau khi hoàn tất hỗ trợ? |
| **Môi trường (environment)** | Mọi môi trường → staging → production theo phê duyệt | Quyền ở dev có cần áp dụng cho production không? |
| **Khả năng ủy quyền (delegation)** | Có quyền cấp mọi quyền → chỉ cấp một tập con được phê duyệt | Người có quyền quản lý lớp có được tạo admin toàn hệ thống không? |

**Tách quyền theo rủi ro nghiệp vụ**, không chỉ theo HTTP method. `POST /grades/publish` có thể là thao tác ảnh hưởng học viên và yêu cầu phê duyệt; `PATCH /grades/{id}` có thể là sửa điểm nháp, trong khi `GET /grades/export` là đọc nhưng có tác động lộ dữ liệu hàng loạt lớn hơn `GET /grades/{id}`.

### 3.1. Phân chia thao tác theo cấp độ tác động

Ví dụ đối với quản lý điểm:

- `grade:read-self`: học viên xem điểm của chính mình sau thời điểm được phép.
- `grade:read-assigned`: giảng viên xem điểm trong lớp được phân công.
- `grade:update-draft`: người chấm cập nhật điểm chưa khóa.
- `grade:publish`: người được chỉ định công bố kết quả; có thể cần duyệt.
- `grade:override-final`: thay đổi điểm cuối kỳ sau công bố; tác động cao, phải có lý do và kiểm soát chặt hơn.
- `grade:export-bulk`: xuất nhiều bản ghi; khác biệt về quy mô và nguy cơ lộ dữ liệu.

Tên permission cần thống nhất theo một **từ điển hành động nghiệp vụ**. Không nên phát sinh các quyền chồng chéo như `grade:edit`, `grade:modify`, `score:update` với ý nghĩa không được định nghĩa, vì kiểm toán và thực thi có thể diễn giải khác nhau.

### 3.2. Phân biệt phạm vi tenant, lớp và đối tượng

Một quyền `grade:read` ở cấp tenant có thể vẫn quá rộng nếu giảng viên chỉ dạy một lớp. Một quyền theo lớp có thể vẫn quá rộng nếu trợ giảng chỉ được chấm một nhóm bài. Mức chi tiết nên bám vào **ranh giới sở hữu và trách nhiệm**.

Tài nguyên có thể có cấu trúc phân cấp:

```mermaid
flowchart TD
    ORG["Tổ chức / Tenant"]
    COURSE["Khóa học"]
    CLASS["Lớp học"]
    SUB["Bài nộp"]
    GRADE["Điểm"]
    ORG --> COURSE
    COURSE --> CLASS
    CLASS --> SUB
    SUB --> GRADE
```

Nếu chính sách cho phép **kế thừa quyền** từ cấp cha sang cấp con, cần nói rõ phạm vi kế thừa, ngoại lệ và ngữ nghĩa khi tài nguyên chuyển owner. Quyền quản lý khóa học không tự động nên bao gồm quyền truy cập mọi thông tin nhạy cảm của học viên; kế thừa chỉ thích hợp khi ngữ nghĩa đã được thiết kế và chấp nhận.

## 4. Quyết định nên dùng độ hạt nào dựa trên rủi ro

Cần phân biệt **khả năng mô tả quyền** và **chi phí điều hành quyền**. Quyền càng chi tiết thì mức giới hạn tác động có thể càng tốt, nhưng việc cấp, thu hồi, cache và kiểm tra thường phức tạp hơn.

Một khung câu hỏi:

1. **Tài sản nhạy cảm tới đâu?** Thay đổi điểm, giao dịch, dữ liệu cá nhân hoặc policy IAM có mức hậu quả khác xem tài liệu công khai.
2. **Ai cần quyền và với bao nhiêu tài nguyên?** Vai trò toàn hệ thống có thật sự phản ánh công việc? Có thể dùng binding theo lớp, tenant hoặc dự án?
3. **Các thao tác có cùng rủi ro không?** Đọc một bản ghi, xuất 100.000 bản ghi, xóa hoặc phê duyệt cần được phân biệt.
4. **Quyền thay đổi bao lâu một lần?** Quan hệ học viên–lớp, nhân viên–dự án có thể thay đổi thường xuyên; role tĩnh có thể không đủ.
5. **Một credential bị lộ gây hậu quả gì?** Bán kính ảnh hưởng theo số bản ghi, tenant, thao tác, thời gian, môi trường.
6. **Có thể kiểm chứng và vận hành mô hình này không?** Nếu policy quá khó hiểu, xác suất cấp nhầm hoặc lỗi triển khai sẽ tăng.

### 4.1. Bảng lựa chọn độ hạt

| Ngữ cảnh | Granularity thường phù hợp | Lý do |
| --- | --- | --- |
| Người dùng xem trang công khai | Không cần grant riêng cho từng bản ghi công khai | Giảm chi phí kiểm tra không cần thiết, vẫn bảo vệ tính toàn vẹn nguồn dữ liệu. |
| Học viên xem hồ sơ/điểm của mình | Theo chủ sở hữu, đối tượng và thời điểm công bố | Chặn BOLA/IDOR, tách quyền của từng người. |
| Giảng viên quản lý bài nộp | Theo role + lớp được phân công + thao tác | Giới hạn quyền theo trách nhiệm, tránh role cho từng bản ghi. |
| Nhân viên hỗ trợ xem ticket | Theo tenant/ticket được phân công; trường nhạy cảm có mask | Thu hẹp dữ liệu xem được; dễ thu hồi khi kết thúc hỗ trợ. |
| Pipeline triển khai | Theo môi trường, namespace, dịch vụ và thao tác deploy | Tránh một bot có quyền quản trị mọi môi trường. |
| Thao tác khôi phục/xóa dữ liệu | Phạm vi hẹp, thời gian ngắn, phê duyệt riêng khi cần | Giảm hậu quả của thao tác tác động lớn. |

Đây là gợi ý để thiết kế; mỗi tổ chức cần điều chỉnh theo threat model, yêu cầu tuân thủ và năng lực vận hành. **Granularity quá mịn nhưng không được kiểm tra ở backend** vẫn không tạo ra bảo vệ thực tế.

## 5. Những mô hình phân quyền hỗ trợ thiết kế granularity

### 5.1. RBAC: phân nhóm hành động theo vai trò

**Role-Based Access Control (RBAC)** ánh xạ vai trò đến permission và gán vai trò cho chủ thể. Nó dễ quản trị khi quyền gắn với trách nhiệm ổn định.

Ví dụ khái niệm:

```yaml
roles:
  learner:
    permissions: [submission:create, submission:read_self]
  grader:
    permissions: [submission:read_assigned, grade:update_draft]
  course_owner:
    permissions: [course:update, grade:publish]

bindings:
  - subject: user-203
    role: grader
    scope:
      class_id: class-42
    expires_at: 2027-01-31
```

Đây là **DSL minh họa**, không phải cấu hình trực tiếp của một framework. Các tên `read_self` và `read_assigned` yêu cầu bộ kiểm tra quyền thực sự truy xuất quan hệ sở hữu/phân công. Một role tên “grader” tự nó không giới hạn lớp nếu code phân quyền không áp `class_id`.

**Ưu điểm:** dễ hiểu theo tổ chức, có thể cấp vai trò theo nhiệm vụ, thuận tiện rà soát. **Giới hạn:** nếu mỗi tenant, lớp hoặc đối tượng cần một role riêng, số role tăng nhanh; điều kiện phụ thuộc trạng thái tài nguyên không thể hiện tốt bằng vai trò tĩnh.

### 5.2. ABAC: quyết định bằng thuộc tính đã xác minh

**Attribute-Based Access Control (ABAC)** xét thuộc tính của chủ thể, tài nguyên, hành động và ngữ cảnh. Ví dụ:

> Cho phép `grade:update_draft` nếu actor là người được phân công chấm lớp của bài nộp, cùng tenant với tài nguyên, bài đang ở trạng thái có thể chấm và quyền chưa hết hạn.

Thuộc tính phải có nguồn đáng tin: danh sách người chấm lưu trong hệ thống, tenant của bài nộp lấy từ database, trạng thái kỳ thi lấy từ service nghiệp vụ. Nếu client gửi `is_assigned=true` thì đó là **đầu vào để kiểm tra**, không phải bằng chứng quyết định.

**Ưu điểm:** mô tả điều kiện linh hoạt mà không tạo nhiều vai trò. **Giới hạn:** nhiều thuộc tính và nguồn dữ liệu có thể làm policy khó hiểu, tăng network call, tăng độ trễ và phát sinh quyết định không xác định khi phụ thuộc lỗi.

### 5.3. ReBAC: dựa trên quan hệ giữa các đối tượng

**Relationship-Based Access Control (ReBAC)** biểu diễn quan hệ như:

```text
user-203 --grader_of--> class-42
class-42 --contains--> submission-501
submission-501 --belongs_to--> tenant-a
```

Từ quan hệ, policy suy ra khả năng `grade:update_draft` trên `submission-501`, kèm điều kiện trạng thái và thời hạn. Cách này phù hợp hệ thống cộng tác, chia sẻ tài liệu, tổ chức–dự án–tài nguyên hoặc phân quyền theo nhóm.

**Ưu điểm:** quản lý được quan hệ và phạm vi kế thừa. **Giới hạn:** cần thiết kế cách giải quyết quan hệ, xóa quan hệ cũ, kiểm soát vòng lặp/kế thừa và giữ nhất quán khi tài nguyên đổi chủ.

### 5.4. Kết hợp mô hình có chủ đích

Một thiết kế thường kết hợp cả ba: RBAC xác định **nhiệm vụ** `grader`, binding/ReBAC xác định **lớp được phân công**, ABAC xác định **trạng thái kỳ thi** và **thời hạn**. Không có một mô hình phù hợp mọi hệ thống.

Nguyên tắc chọn công cụ: **tách ý nghĩa quyền khỏi công nghệ thực thi**. Khi đổi identity provider, policy engine hoặc mô hình dữ liệu, yêu cầu “giảng viên không sửa điểm lớp khác” vẫn phải được bảo toàn.

## 6. Kiến trúc thực thi phân quyền ở từng trust boundary

Thường có hai trách nhiệm:

- **Policy Decision Point (PDP):** nơi đánh giá quy tắc và đưa ra quyết định cho phép/từ chối.
- **Policy Enforcement Point (PEP):** nơi chặn thao tác thực tế khi không được phép.

PDP có thể là thư viện trong service hoặc dịch vụ policy trung tâm. PEP có thể nằm tại API, service nghiệp vụ, cổng lưu trữ, database hoặc cơ chế hạ tầng phù hợp. Dù policy được quản lý tập trung, **mọi đường thực thi có quyền truy cập tài nguyên phải có điểm cưỡng chế**.

```mermaid
flowchart LR
    C["Client"]
    G["Gateway: xác thực và kiểm soát biên"]
    E["Course API (PEP): xác minh quyền đối tượng"]
    P["Policy Engine (PDP)"]
    R["Resource attributes / relationships"]
    D[("Course DB: quyền giới hạn")]
    L[("Audit")]

    C --> G --> E
    E -->|"Hỏi quyền"| P
    P --> R
    P -->|"ALLOW / DENY / ERROR"| E
    E -->|"Chỉ khi ALLOW"| D
    E -.-> L
```

**Gateway đã xác thực không thể thay thế kiểm tra quyền ở service**. Nếu Gateway chỉ biết danh tính mà không biết một `submission_id` thuộc lớp nào, không thể quyết định đầy đủ về quyền trên đối tượng. Dịch vụ sở hữu dữ liệu cần kiểm tra tại điểm sử dụng và áp dụng giới hạn truy vấn.

### 6.1. Ví dụ phân quyền đọc bài nộp

```python
# Pseudocode: thể hiện trình tự kiểm tra, không phải mã production.
def read_submission(request, submission_id):
    actor = authenticate_and_verify(request)
    if actor is None:
        raise Unauthorized()

    # Tenant được lấy từ ngữ cảnh danh tính đã kiểm chứng.
    submission = repository.find_scoped(
        submission_id=submission_id,
        tenant_id=actor.active_tenant_id,
    )
    if submission is None:
        raise NotFound()

    decision = policy.evaluate(
        subject=actor,
        action="submission:read",
        resource=submission,
        context={"purpose": "view_submission"},
    )

    # Chỉ ALLOW rõ ràng mới được tiếp tục.
    if decision != "ALLOW":
        raise Forbidden()

    return project_authorized_fields(actor, submission)
```

Ví dụ thể hiện chuỗi **xác thực → truy xuất trong phạm vi → kiểm tra quyền đối tượng → lọc trường trả về**. Đối với người dùng có thể chuyển giữa các tenant, `active_tenant_id` cũng phải được xác nhận là tenant người đó hiện có quyền truy cập. Trạng thái được trả về cần được chọn để tránh tiết lộ sự tồn tại của tài nguyên ngoài quyền; nhiều API cố ý trả `404` cho dữ liệu bị ẩn.

Quyết định phải được áp dụng trên **mọi đường truy xuất**, bao gồm export, download qua URL được ký, batch job, GraphQL resolver, search, cache, webhook và API quản trị. Nếu chỉ kiểm tra trong giao diện, người dùng có thể gọi HTTP trực tiếp để vượt qua kiểm soát.

### 6.2. Phân quyền đọc một bản ghi khác quyền xuất hàng loạt

`submission:read` và `submission:export_bulk` nên tách khi hành động xuất có nguy cơ lộ dữ liệu lớn hơn. Độ hạt không chỉ nằm ở **đối tượng** mà còn ở **quy mô tác động**. Một người được đọc các bản ghi họ quản lý từng cái một không có nghĩa họ được xuất một kho dữ liệu lớn sang môi trường ngoài.

Có thể kết hợp kiểm tra theo mục đích, nguồn nhận, số lượng, thời hạn tệp xuất, phê duyệt và audit. Các điều kiện này cần phản ánh nghiệp vụ thực, không nên chỉ dùng giới hạn kích thước request để thay thế phân quyền.

### 6.3. Phân quyền trường dữ liệu và lọc kết quả

Một nhân viên có quyền xem trạng thái ticket không mặc nhiên cần xem số điện thoại, thông tin thanh toán hoặc nội dung có dữ liệu nhạy cảm. Khi cần mức hạt đến trường:

- Có thể dùng **view, DTO hoặc serializer theo quyền** để chỉ trả trường được phép.
- Cần kiểm tra cả lọc, sắp xếp, tìm kiếm, export và thông báo lỗi để không rò thông tin gián tiếp.
- **Masking trên UI** giúp hiển thị an toàn hơn nhưng không thay việc loại bỏ trường trái quyền khỏi phản hồi API.
- Không giả định rằng quyền xem metadata cho phép tải file đính kèm hoặc lấy URL cấp quyền.

## 7. Thiết kế quyền của workload, database và hạ tầng

Nguyên tắc least privilege áp dụng cả cho **service account, CI/CD, database credential, queue consumer, worker và API của nhà cung cấp**. Một ứng dụng có thể kiểm tra quyền của người dùng đúng nhưng lại sử dụng credential có đặc quyền quá rộng; khi ứng dụng bị chiếm quyền, kẻ tấn công có thể lợi dụng chính credential đó.

Ví dụ `Report Worker` chỉ cần đọc nguồn dữ liệu đã phê duyệt và ghi kết quả vào kho báo cáo:

| Thành phần quyền | Quá rộng | Granularity đề xuất |
| --- | --- | --- |
| **Danh tính** | Mọi worker dùng chung `platform-admin` | Workload identity riêng cho `report-worker-prod`. |
| **Database** | `SELECT/UPDATE/DELETE` trên mọi bảng | `SELECT` trên view/bảng báo cáo cần thiết, không sửa dữ liệu nguồn. |
| **Object storage** | `read/write/delete` mọi bucket | Chỉ ghi vào vùng báo cáo được chỉ định; không xóa backup. |
| **Queue** | Đọc mọi event mọi tenant | Chỉ queue/topic phục vụ job, kiểm tra tenant trong payload và ngữ cảnh job. |
| **Mạng** | Gọi mọi service trong cluster | Ingress/egress đúng phụ thuộc cần thiết. |
| **Khóa/secret** | Đọc mọi secret và sửa IAM policy | Chỉ đọc secret dịch vụ cần, có rotation và audit. |
| **Thời gian** | Credential tĩnh không hết hạn | Ưu tiên credential ngắn hạn được quản lý khi hạ tầng hỗ trợ. |

Ví dụ một policy cấp quyền giả lập:

```yaml
principal: report-worker-prod
grants:
  - resource: database/view/reportable-submissions
    actions: [select]
  - resource: storage/report-output/tenant-a/*
    actions: [write_object]
  - resource: queue/report-jobs
    actions: [receive, acknowledge]
default_effect: deny
```

Đây là **mô tả ý định**, không phải cú pháp IAM/SQL có thể áp dụng nguyên văn. Trong một nền tảng thật, wildcard theo path, điều kiện tenant, quyền list bucket và danh tính runtime có semantics riêng; cần kiểm tra policy có hiệu lực bằng thử nghiệm.

**Ranh giới quan trọng:** quyền của worker trên một thư mục/queue không thay thế việc xác minh **job nào đã được ủy quyền và dữ liệu thuộc tenant nào**. Nếu worker được yêu cầu xử lý `tenant-b` bằng thông điệp bị giả mạo, hệ thống vẫn phải xác minh quyền của người tạo job và phạm vi xử lý.

## 8. Cấp quyền, ủy quyền và thu hồi phải có granularity tương ứng

Thiết kế permission tinh vi sẽ mất giá trị nếu quy trình vận hành cấp quyền qua một nhóm `admin` dùng chung.

Một quy trình cấp quyền thực tế cần:

1. **Yêu cầu cụ thể:** ai, tác vụ gì, tài nguyên nào, môi trường nào và đến khi nào.
2. **Đánh giá quyền tối thiểu:** có permission hiện hữu đáp ứng công việc không, có quyền dư do role binding hay kế thừa không?
3. **Phê duyệt hợp lệ:** người có quyền quản lý một lớp chỉ phê duyệt trong lớp đó; không tự cấp cho mình quyền cao hơn.
4. **Thực thi và ghi audit:** log người yêu cầu, người phê duyệt, policy/binding trước–sau, thời hạn và lý do.
5. **Thu hồi và kiểm chứng:** role/nhóm thay đổi, job kết thúc, dự án đóng hoặc nhân sự chuyển vị trí phải kích hoạt thu hồi đúng phạm vi.
6. **Rà soát định kỳ:** phát hiện role ít dùng, cấp quyền quá rộng, service account mồ côi và ngoại lệ hết hạn.

### 8.1. Just-in-time (JIT) và quyền đặc biệt

Với thao tác rủi ro cao như **sửa điểm đã công bố, xóa dữ liệu production hoặc thay đổi policy**, có thể cấp quyền **trong thời gian ngắn** sau khi xác minh danh tính, lý do và phê duyệt theo quy trình. Đây là cách giảm cửa sổ đặc quyền và hỗ trợ truy vết.

**Break-glass** cho khẩn cấp là trường hợp riêng: quyền có thể rất cao nhưng cần bảo vệ credential, truy cập được trong tình huống sự cố phù hợp, phát hiện ngay khi dùng, ghi audit và rà soát sau đó. Không sử dụng tài khoản khẩn cấp cho tác vụ hàng ngày.

### 8.2. Không để quản trị viên phạm vi nhỏ tự leo thang quyền

Người sở hữu lớp có thể cần mời giảng viên vào lớp, nhưng không nên có khả năng:

- Gắn `platform-admin` cho bản thân hoặc người khác.
- Chuyển một lớp sang tenant khác không thuộc quyền.
- Tự sửa policy hệ thống hoặc cấp quyền điều khiển CI/CD production.
- Tạo delegation không hết hạn vượt quá quyền của người ủy quyền.

Hệ thống phải kiểm tra **cả quyền thực hiện hành động cấp phát và quyền được cấp**. “Có quyền mời thành viên” không có nghĩa “được cấp bất kỳ vai trò nào”. Các thao tác nhạy cảm có thể cần nguyên tắc **separation of duties**: người đề xuất và người duyệt độc lập.

## 9. Khi policy lỗi, cache cũ hoặc trạng thái thay đổi

Granularity càng dựa vào ngữ cảnh thì càng cần thiết kế tính nhất quán và hành vi lỗi rõ ràng.

### 9.1. Fail securely và default deny

Nếu không xác minh được quyền vì thiếu thuộc tính, lỗi dịch vụ quan hệ, timeout policy engine hoặc phiên không hợp lệ, thao tác nhạy cảm phải **không được thực hiện**. Không coi `UNKNOWN`, `ERROR` hoặc `no matching rule` là `ALLOW`.

Cần phân biệt **người dùng thật sự không có quyền** và **hệ thống không thể xác minh quyền** để ghi log/vận hành đúng; có thể trả mã lỗi khác nhau theo thiết kế mà không tiết lộ thông tin về tài nguyên trái quyền.

### 9.2. Caching quyết định quyền

Cache có thể giảm độ trễ, nhưng phải tránh **quyền cũ vẫn có hiệu lực sau khi bị thu hồi**. Một khóa cache đơn giản chỉ gồm `user_id` là không đủ nếu policy phụ thuộc vào `tenant_id`, `resource_id`, `action`, trạng thái và phiên bản chính sách.

Ví dụ:

```text
decision-cache-key:
    subject-id
    active-tenant-id
    action
    resource-id
    resource-authz-version
    policy-version
    relevant-context
```

Cần thiết kế TTL theo rủi ro, invalidation khi đổi role/owner/trạng thái, cơ chế version cho policy và cách xử lý cache khi phụ thuộc không sẵn sàng. Với quyền nhạy cảm như **công bố điểm, hoàn tiền, thay đổi role**, có thể yêu cầu kiểm tra mới tại thời điểm thực hiện thay vì dùng cache dài hạn.

Một điểm đáng chú ý là **race condition / TOCTOU**: kiểm tra quyền dựa trên trạng thái A, nhưng trước khi ghi thì trạng thái đã sang B. Các thao tác nhạy cảm có thể cần kiểm tra trong transaction hoặc dùng optimistic concurrency để ràng buộc hành động với trạng thái đã xét.

### 9.3. Hiệu năng và khả dụng

Các policy dựa trên nhiều quan hệ có thể tạo thêm truy vấn. Có thể cải thiện bằng cách thiết kế schema/quan hệ phù hợp, giảm network hop, batch decision, tính toán trước thuộc tính được phép, lựa chọn cache theo rủi ro và cấp năng lực cho PDP. Tuy nhiên, **không bỏ kiểm tra ở đường export hoặc job nền chỉ để giảm latency**.

Theo dõi p95/p99 policy evaluation, tỷ lệ error/timeout, độ trễ thu hồi, tỷ lệ quyết định bị chặn nhầm và lượng truy vấn do policy tạo ra. Khi một PDP chung không khả dụng, thiết kế dự phòng phải vẫn bảo toàn yêu cầu fail securely.

## 10. Ví dụ thiết kế hoàn chỉnh: hệ thống chấm bài đa tenant

Giả sử `Assessment Service` có ba tenant, mỗi tenant có nhiều lớp. Nhân sự có các tác vụ: học viên xem bài của mình, giảng viên chấm bài lớp được phân công, trưởng bộ môn công bố điểm, bộ phận hỗ trợ xử lý yêu cầu điều chỉnh kết quả.

### 10.1. Yêu cầu nghiệp vụ và rủi ro

- Học viên A biết `submission_id` của học viên B.
- Giảng viên được phân công lớp L1 thử cập nhật điểm lớp L2.
- Nhân viên hỗ trợ chỉ cần xem tình trạng ticket nhưng có thể đọc toàn bộ bài nộp nếu role quá rộng.
- Tài khoản có quyền chấm điểm bị đánh cắp và sử dụng để xuất nhiều dữ liệu.
- Quyền giảng viên vẫn còn hiệu lực sau khi kết thúc hợp đồng.

### 10.2. Thiết kế permission và phạm vi

| Permission | Chủ thể được xem xét cấp | Phạm vi/điều kiện bắt buộc | Hành động không bao gồm |
| --- | --- | --- | --- |
| `submission:read-self` | Học viên | Chủ sở hữu bài nộp, tenant đúng, trạng thái cho phép | Đọc bài của người khác, xuất hàng loạt |
| `submission:read-assigned` | Người chấm | Lớp/bài được phân công còn hiệu lực | Đọc lớp khác, thay đổi role |
| `grade:update-draft` | Người chấm | Lớp được phân công, bài đang chấm, quyền chưa hết hạn | Công bố, sửa điểm cuối kỳ |
| `grade:publish` | Trưởng bộ môn/người được ủy quyền | Phạm vi lớp/kỳ thi, điều kiện duyệt hoàn tất | Sửa chính sách phân quyền hệ thống |
| `grade:override-final` | Người xử lý điều chỉnh đã được phê duyệt | Bản ghi xác định, lý do, thời hạn, audit | Thay đổi hàng loạt không kiểm soát |
| `ticket:read-status` | Nhân viên hỗ trợ | Ticket được phân công; chỉ trường trạng thái | Đọc bài nộp, token hoặc nội dung nhạy cảm |
| `grade:export-bulk` | Vai trò được cấp riêng | Tenant/lớp, quy mô và mục đích được phê duyệt | Tự cấp cho người khác quyền export |

Mỗi permission có **ý nghĩa nghiệp vụ duy nhất**. Việc thực hiện qua HTTP, queue hay batch không làm thay đổi yêu cầu quyền tương ứng; đường thực thi nào cũng cần xác minh.

### 10.3. Lược đồ policy minh họa

```text
ALLOW grade:update-draft IF:
    subject.is_authenticated
    AND subject.active_tenant == resource.tenant
    AND relation(subject, "grader_of", resource.class_id)
    AND resource.status == "OPEN_FOR_GRADING"
    AND binding.is_active
    AND binding.expires_at > now()
    AND NOT subject.is_suspended

DEFAULT: DENY
UNKNOWN / POLICY_ERROR: do not execute sensitive action
```

**Đọc đúng ý nghĩa:** việc biết `resource.class_id` từ request không đủ; phải xác minh đối tượng thực tế. Nếu quyền được lấy từ relation store, hệ thống phải có cách nhận biết quan hệ bị thu hồi hoặc chuyển giao. Rule `NOT subject.is_suspended` yêu cầu trạng thái đình chỉ được kiểm chứng; nếu thiếu dữ liệu, không thể suy luận người dùng “không bị đình chỉ”.

### 10.4. Các ca kiểm chứng tối thiểu

| Ca | Dự kiến |
| --- | --- |
| Người chấm hợp lệ sửa điểm nháp lớp đang được phân công | Cho phép và có audit thích hợp. |
| Người chấm sửa điểm lớp khác cùng tenant | Từ chối. |
| Người chấm sửa điểm thuộc tenant khác | Từ chối. |
| Người chấm sửa điểm sau khi lớp đóng kỳ chấm | Từ chối. |
| Người chấm bị thu hồi binding nhưng cache còn dữ liệu cũ | Quyền không tiếp tục có hiệu lực ngoài giới hạn thu hồi đã chấp nhận. |
| Người chấm dùng `grade:update-draft` để công bố điểm | Từ chối; yêu cầu `grade:publish` riêng. |
| Học viên đổi `submission_id` sang bài của người khác | Từ chối/ẩn tài nguyên. |
| Nhân viên hỗ trợ dùng API export bài nộp | Từ chối. |
| Relation store hoặc PDP bị timeout | Không thực hiện sửa điểm; ghi nhận lỗi an toàn. |
| Người quản lý lớp tự gán `platform-admin` | Từ chối ở bước cấp quyền. |
| Worker bị chiếm quyền truy cập database quản trị | Bị giới hạn bởi identity và quyền dữ liệu/hạ tầng. |

Kết quả kiểm tra cần được chạy cho **đúng phiên bản code, policy và dữ liệu mẫu có quan hệ xác định**. Test chỉ cho thấy vai trò đúng có thể làm việc không chứng minh người sai phạm vi đã bị chặn.

## 11. Quy trình thiết kế và chuyển đổi từ quyền thô sang quyền hạt mịn

### Bước 1. Lập bản đồ tác vụ và ranh giới tin cậy

Liệt kê người dùng, nhóm, service account, job nền, pipeline, API, queue và tài nguyên. Ghi nhận quyền hiện tại, cách cấp và nơi được thực thi. Xác định tài sản nhạy cảm và các **trust boundary** như client → API, API → service, service → database, worker → object storage.

### Bước 2. Phân loại thao tác theo hậu quả

Với mỗi tài nguyên, chia hành động thành đọc, cập nhật, xóa, xuất, công bố, duyệt, chia sẻ và quản trị quyền khi phù hợp. Đánh giá mức nghiêm trọng nếu một chủ thể có quyền thực hiện thao tác trên **toàn tenant** thay vì chỉ một đối tượng.

### Bước 3. Chọn đơn vị phạm vi phù hợp

Dựa trên quan hệ nghiệp vụ thật để chọn tenant, dự án, lớp, assignment, object hoặc field. Nếu tài nguyên thay đổi owner, phải quy định khi nào grant cũ mất hiệu lực. Tránh tạo một role riêng cho mỗi đối tượng nếu binding theo phạm vi hoặc quan hệ giải quyết được.

### Bước 4. Xây ma trận quyền và định nghĩa policy

Mỗi permission cần định nghĩa **mục đích, action, resource, phạm vi, điều kiện, owner, cách cấp, cách thu hồi và dữ liệu làm bằng chứng**. Quy tắc mặc định là từ chối; mọi lỗi kiểm tra quyền cần có hành vi an toàn.

### Bước 5. Triển khai enforcement trên tất cả đường đi

Bổ sung kiểm tra ở backend và giới hạn query/credential tại nguồn dữ liệu. Đừng bỏ quên download, export, API quản trị, webhook, cache và consumer. Giữ logic chính sách nhất quán giữa các kênh, tránh mỗi thành phần tự diễn giải một tên permission khác nhau.

### Bước 6. Chuyển đổi có kiểm soát

Với hệ thống đang vận hành, có thể ghi nhận **quyền thực sự được sử dụng** rồi thiết kế quyền mới. Tuy nhiên không suy luận rằng quyền hiếm dùng chắc chắn vô ích: còn backup, báo cáo cuối tháng, xử lý sự cố và thao tác định kỳ. Dùng môi trường thử, test hành trình hợp lệ, rollout theo nhóm an toàn và kế hoạch khôi phục cấu hình không mở rộng quyền trái phép.

### Bước 7. Rà soát, giám sát và tinh chỉnh

Theo dõi quyền có wildcard, quyền không có owner, binding hết hạn, tỷ lệ deny trên thao tác hợp lệ, thời gian cấp/thu hồi, cache stale, tải của PDP và truy cập trái quyền trong bộ test. Khi thêm chức năng, tenant, vendor hoặc loại đối tượng mới, cần rà soát lại granularity trước khi triển khai.

## 12. Những sai lầm phổ biến

**Chỉ có `admin` và `user`.** Các tác vụ có rủi ro khác nhau buộc phải dùng chung quyền cao. Hãy tách thao tác nhạy cảm và cấp đúng phạm vi.

**Tạo role cho từng tổ hợp thuộc tính.** Ví dụ một role riêng cho từng học viên–lớp–học kỳ làm chính sách khó bảo trì. Nên cân nhắc role ổn định kết hợp binding, quan hệ và điều kiện.

**Lẫn lộn xác thực và phân quyền.** Token hợp lệ không đồng nghĩa với quyền truy cập `resource_id` bất kỳ. Kiểm tra ở nơi có ngữ cảnh về tài nguyên.

**Tin dữ liệu phạm vi do client gửi.** Header `tenant_id`, form `role` hoặc `owner_id` không đáng tin nếu không đối chiếu danh tính và dữ liệu đã được bảo vệ.

**Chỉ thực thi quyền ở giao diện.** Người dùng vẫn gọi API, export, download hay job nền trực tiếp. PEP phải nằm trên đường đến tài nguyên.

**Gộp hành động không đồng rủi ro.** Quyền `read` có thể vô tình bao gồm export hàng loạt; quyền `edit` có thể bao gồm công bố hoặc xóa. Cần phân tách theo ảnh hưởng.

**Phân quyền quá mịn nhưng thiếu hiểu biết về kế thừa.** Khi người dùng chuyển lớp hoặc dữ liệu đổi tenant, các binding cũ có thể mở đường truy cập không còn hợp lệ.

**Dùng kết quả cache không có ranh giới thời gian.** Cache quyền cũ dẫn đến revocation chậm. Phải thiết kế version, invalidation và thời hạn theo mức rủi ro.

**Mất PDP thì mặc định cho phép.** Nếu policy không thể kiểm chứng, thao tác nhạy cảm phải không thực hiện; lỗi phải có tín hiệu vận hành.

**Không đo gánh nặng quản trị.** Hàng nghìn quyền khó hiểu dễ gây cấp nhầm. Đánh giá quyền dư và hiệu quả bảo vệ cùng chi phí vận hành.

## 13. Bài tập thực hành: granularity cho hệ thống tài liệu dự án

Một công ty có `Project API`, `Document Store`, `Preview Worker` và `Audit Service`. Mỗi tenant có nhiều dự án. Nhân viên tham gia dự án có thể đọc và bình luận tài liệu; trưởng dự án có thể duyệt xuất bản; nhân viên tuân thủ được xem nhật ký; Preview Worker tạo bản xem trước khi có yêu cầu.

Thiết kế cũ chỉ có hai role: `viewer` đọc được mọi tài liệu trong tenant và `admin` đọc, sửa, xóa, công bố, cấp quyền mọi dự án. Preview Worker dùng credential `admin`.

**Yêu cầu:**

1. Đề xuất tối thiểu sáu permission có tên rõ, phân biệt đọc, bình luận, sửa, duyệt công bố, export và cấp quyền.
2. Chọn granularity cho người tham gia dự án, trưởng dự án, nhân viên tuân thủ và Preview Worker.
3. Vẽ hai trust boundary quan trọng và nêu điểm cưỡng chế quyền.
4. Thiết kế cách cấp quyền hỗ trợ tạm thời trong 24 giờ mà không cho phép tự leo thang.
5. Viết ba negative test, một failure test và một ca kiểm tra thu hồi.
6. Nêu chi phí vận hành có thể tăng khi chuyển từ `viewer/admin` sang quyền chi tiết và cách đo.

### Gợi ý đáp án

| Chủ thể | Permission tiêu biểu | Phạm vi và điều kiện |
| --- | --- | --- |
| **Thành viên dự án** | `document:read`, `document:comment` | Chỉ tài liệu của dự án đang tham gia, tenant hợp lệ, không truy cập tài liệu được đánh dấu hạn chế. |
| **Người biên tập** | `document:update-draft` | Tài liệu được phân công, đang ở trạng thái nháp. |
| **Trưởng dự án** | `document:publish` | Chỉ dự án được quản lý; nếu quy trình yêu cầu, phải có phê duyệt độc lập. |
| **Người xuất dữ liệu** | `document:export` | Tài nguyên và mục đích được duyệt, có kiểm soát nơi nhận và audit. |
| **Quản lý quyền dự án** | `project:grant-member` | Chỉ cấp vai trò trong tập được phép và trong dự án đang quản lý. |
| **Nhân viên tuân thủ** | `audit:read` | Log được xác định; không có quyền tự sửa/xóa log hoặc đọc mọi nội dung tài liệu. |
| **Preview Worker** | `document:read-for-preview`, `preview:write` | Chỉ job đã xác minh, nguồn/đích được chỉ định; không xóa hoặc sửa tài liệu gốc. |

**Trust boundary 1:** client → Project API: xác minh người dùng, tenant và quan hệ với dự án; kiểm tra quyền ngay tại endpoint đọc/sửa/xuất. **Trust boundary 2:** Preview Worker → Document Store: workload identity riêng, quyền đọc/ghi giới hạn theo nhiệm vụ, không có quyền quản trị kho. Có thể thêm giới hạn ở database/object storage để giảm phạm vi bị ảnh hưởng.

**Quyền hỗ trợ tạm thời:** cấp binding đến đúng dự án/tài liệu, chỉ action cần, hết hạn sau 24 giờ, có người phê duyệt và audit; không cho người nhận tự gia hạn hoặc cấp quyền lớn hơn. **Negative test:** thành viên dự án A đọc tài liệu dự án B; trưởng dự án tự gán `platform-admin`; Preview Worker xóa document gốc. **Failure test:** policy engine timeout thì yêu cầu xuất tài liệu nhạy cảm bị từ chối. **Revocation test:** sau khi rút binding, người từng có quyền không tiếp tục tải tài liệu qua API hoặc cache ngoài giới hạn đã định.

**Tác động vận hành cần đo:** số binding, thời gian cấp/thu hồi, số rule có chủ sở hữu, false deny trên thao tác hợp lệ, p95/p99 policy evaluation, lỗi dịch vụ quan hệ và công sức hỗ trợ. Nếu policy trở nên khó hiểu, hãy cải thiện mô hình quan hệ, nhóm nhiệm vụ và công cụ rà soát; không quay về quyền `admin` toàn cục cho mọi người.

## 14. Checklist trước khi chốt thiết kế

- [ ] Mọi permission có ý nghĩa nghiệp vụ rõ ràng, không đồng nghĩa với một nút giao diện hay HTTP verb đơn lẻ.
- [ ] Chủ thể, action, resource, tenant, quan hệ, điều kiện và thời hạn đã được xác định khi cần.
- [ ] Thao tác tác động lớn như xóa, xuất hàng loạt, công bố, thay điểm và cấp quyền được phân tách hợp lý.
- [ ] Đã chọn rõ phạm vi quyền theo hệ thống, tenant, dự án/lớp, đối tượng hoặc trường dữ liệu.
- [ ] RBAC, ABAC, ReBAC hoặc mô hình kết hợp giải quyết đúng bài toán, không gây role explosion không cần thiết.
- [ ] Mọi nguồn thuộc tính dùng để cấp quyền được xác minh, không tin role/tenant/owner tự khai từ client.
- [ ] Có PEP tại mọi đường truy xuất nhạy cảm, bao gồm API, export, batch, cache và worker.
- [ ] Workload identity, service account, quyền database, secret và CI/CD giới hạn đúng chức năng.
- [ ] Chính sách mặc định từ chối; `UNKNOWN`, lỗi PDP, token sai và timeout không tự biến thành `ALLOW`.
- [ ] Cơ chế cấp, ủy quyền, phê duyệt, audit, thu hồi và quyền tạm thời có người chịu trách nhiệm.
- [ ] Cache quyết định quyền có khóa, thời hạn, chiến lược invalidation và yêu cầu revocation phù hợp.
- [ ] Có positive, negative, failure, cross-tenant, escalation và revocation tests.
- [ ] Có chỉ số đánh giá phạm vi quyền dư, hiệu năng policy, công việc vận hành và drift sau triển khai.

**Kết quả mong đợi:** một hệ thống quyền cho phép trả lời rõ ràng **ai được làm gì, trên tài sản nào, trong phạm vi và điều kiện nào, đến khi nào, do ai phê duyệt và kiểm chứng ra sao**. Khi thiết kế privilege granularity gắn với ranh giới tin cậy và rủi ro thực tế, đặc quyền tối thiểu không còn là lời khuyên chung chung: nó trở thành những quy tắc triển khai, phép thử và bằng chứng có thể đánh giá trước khi đưa hệ thống vào vận hành.

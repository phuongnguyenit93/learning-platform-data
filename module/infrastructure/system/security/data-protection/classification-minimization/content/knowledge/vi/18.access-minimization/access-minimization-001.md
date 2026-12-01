# Chỉ cung cấp field cần dùng

## 1. Bối cảnh: quyền đọc bản ghi không đồng nghĩa quyền xem mọi trường

Một nền tảng học trực tuyến lưu hồ sơ học viên với các trường `learner_id`, `full_name`, `email`, `phone`, `birth_date`, `course_id`, `progress`, `score`, `identity_document_ref`, `support_notes` và `password_hash`. Hệ thống cần phục vụ nhiều nhóm:

- Học viên xem tiến độ và kết quả của **chính mình**.
- Giảng viên xem tình trạng học và điểm của lớp **được phân công**.
- Nhân viên hỗ trợ xử lý lỗi thanh toán hoặc lỗi truy cập.
- Bộ phận cấp chứng chỉ xác minh một số thuộc tính theo nghiệp vụ.
- Nhóm phân tích đánh giá tỷ lệ hoàn thành khóa học.
- Đối tác kiểm định cần số liệu hoặc bằng chứng đã được phê duyệt.

Nếu một API trả toàn bộ đối tượng `LearnerEntity` cho tất cả các nhóm, sau đó chỉ **ẩn cột trên giao diện**, dữ liệu không cần thiết vẫn được chuyển tới trình duyệt, có thể nằm trong Network tab, bộ nhớ ứng dụng, log, cache, công cụ quan sát hoặc bản export. Trên ứng dụng mobile, các field dư còn có thể vào bản lưu ngoại tuyến.

**Chỉ cung cấp field cần dùng (field-level access minimization)** là nguyên tắc: **với mỗi chủ thể, mục đích, tài nguyên và thao tác, chỉ cho đọc, truyền, hiển thị, xuất hoặc sao chép những trường dữ liệu cần thiết và được phép**. Đây là việc giảm *khả năng tiếp cận dữ liệu*, khác nhưng bổ trợ việc giảm *thu thập* hay giảm *thời gian lưu*.

Trong module `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION`, bài này thuộc chương **Minimization truy cập**: liên kết kiểm kê và phân loại dữ liệu với mục đích xử lý, phạm vi chia sẻ, masking, giảm thu thập, retention/xóa và bảo vệ các bản sao trong log, cache, dữ liệu kiểm thử.

**Nguyên tắc cốt lõi:** người dùng được quyền xử lý *một hồ sơ* chưa chắc được quyền nhận *mọi thuộc tính của hồ sơ*; hệ thống phải thực thi ở lớp tin cậy trước khi dữ liệu rời khỏi phạm vi kiểm soát.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **record-level authorization**, **field-level authorization**, **field projection**, **masking**, **data minimization khi thu thập** và **retention**.
2. Lập ma trận **mục đích × vai trò × loại dữ liệu × field × hành động** để xác định tập trường được phép.
3. Thiết kế response contract REST/GraphQL và DTO riêng theo use case, thay vì serialize nguyên entity.
4. Ràng buộc cả tập bản ghi và tập field ngay ở backend/SQL theo thông tin quyền đáng tin.
5. Áp dụng phân loại dữ liệu, nhãn nhạy cảm, ABAC và các điều kiện theo tenant, lớp, sở hữu dữ liệu, người nhận.
6. Phân biệt khi nào **không trả field**, khi nào **trả phiên bản đã masking**, và khi nào cần phép tổng hợp.
7. Phát hiện rò rỉ field qua nested object, error response, export, log, search, cache, trace, backup và test.
8. Kiểm tra bằng test cả hai chiều: **không lộ trường cấm** và **vẫn đủ thông tin cho tác vụ được phép**.

## 2. Field-level minimization nằm ở đâu trong vòng đời dữ liệu?

### 2.1. Bốn câu hỏi khác nhau

| Câu hỏi | Mục tiêu | Ví dụ |
| --- | --- | --- |
| **Có cần thu trường này không?** | Collection minimization | Không hỏi ngày sinh nếu khóa học không cần |
| **Có cần lưu trường này không?** | Storage/retention minimization | Không giữ bản export tạm sau khi đối soát |
| **Ai được xử lý trường nào?** | Access minimization | Giảng viên xem điểm nhưng không thấy giấy tờ xác minh |
| **Khi chuyển ra ngoài cần cung cấp gì?** | Disclosure/export minimization | Nhà kiểm định chỉ nhận số đếm đã kiểm tra nhóm nhỏ |

Một hệ thống có thể cần lưu email để liên hệ về tài khoản, nhưng không vì thế mà đưa email vào mọi API, dashboard, log và báo cáo. Ngược lại, nếu email không cần thu ngay từ đầu, việc ẩn email ở API không giải quyết vấn đề thu thập thừa.

### 2.2. Row, column, field và object

- **Row/record-level:** giảng viên chỉ được đọc kết quả của học viên thuộc lớp họ phụ trách.
- **Field/column-level:** trong những bản ghi đó, giảng viên chỉ được xem tên/mã học viên, trạng thái nộp bài và điểm, không được nhận số định danh hoặc token.
- **Object-level:** tệp PDF bảng điểm có nhãn, quyền và điều kiện chia sẻ riêng; không thể chỉ ẩn một cột HTML khi toàn file đã tải xuống.
- **Action-level:** được xem một số field online không đồng nghĩa được export hàng loạt, sửa, chia sẻ hoặc tạo link.

Hai bước **lọc đúng bản ghi** và **lọc đúng trường** là bắt buộc nếu cả hai chiều đều có dữ liệu bị giới hạn.

### 2.3. Dòng chảy dữ liệu cần kiểm soát

```mermaid
flowchart LR
    ACTOR["Người dùng / service caller"] --> GATE["Authentication + purpose + policy"]
    GATE --> ROW["Row/tenant/ownership scope"]
    ROW --> COL["Field allowlist / projection"]
    COL --> MASK["Mask, redact hoặc aggregate khi cần"]
    MASK --> RESP["Response theo data contract"]
    RESP --> CLIENT["UI / app / đối tác"]
    RESP --> COPY["Cache / export / downstream"]
    GATE --> AUDIT["Audit quyết định tối thiểu"]
```

Sơ đồ này nhấn mạnh việc kiểm soát **trước khi dữ liệu rời backend**. Cache, export hoặc downstream không tự giữ nguyên quyết định bảo mật của response gốc; cần chính sách và vòng đời tương ứng.

## 3. Xác định field dựa trên nhu cầu có căn cứ

### 3.1. Bắt đầu bằng công việc, không bằng danh sách field có sẵn

Giả sử use case “Giảng viên chấm bài tập”. Đặt câu hỏi:

1. Kết quả nào giảng viên phải tạo ra? Chấm điểm và phản hồi bài nộp của lớp được giao.
2. Trường nào **bắt buộc** để hoàn thành? Mã học viên hiển thị, bài nộp được phép, rubric, trạng thái, điểm.
3. Trường nào chỉ “có thì tiện”? Email, điện thoại, lịch sử thanh toán, giấy tờ xác minh.
4. Có cách nào dùng tham chiếu hoặc hành động của backend thay vì trả dữ liệu gốc? Ví dụ gửi thông báo qua API thay vì trả email để giảng viên tự gửi.
5. Dữ liệu có được phép sử dụng cho nhiệm vụ này không? Cần xét purpose, assignment, hợp đồng hoặc chính sách.

**Không xuất phát từ entity rồi loại một vài cột nhạy cảm theo cảm tính.** Nên bắt đầu từ tập thông tin tối thiểu cần để hoàn thành use case, rồi thêm trường có bằng chứng.

### 3.2. Ví dụ ma trận mục đích và field

| Field | Học viên xem hồ sơ | Giảng viên chấm bài | Hỗ trợ lỗi tài khoản | Phân tích tỷ lệ hoàn thành |
| --- | --- | --- | --- | --- |
| `learner_id` | Có, của chính mình | Mã lớp cần cho chấm bài | Tham chiếu trường hợp cụ thể | Thường không cần từng ID |
| `display_name` | Có | Có nếu phục vụ chấm bài theo tên | Theo ticket nếu cần xác minh | Không |
| `email` | Có thể xem email của mình | Không mặc định | Chỉ khi ticket cần và được phép | Không |
| `phone` | Theo chức năng hồ sơ | Không | Không trừ luồng xác minh được duyệt | Không |
| `course_id` | Khóa đã đăng ký | Khóa được phân công | Khóa liên quan ticket | Khóa/kỳ tổng hợp |
| `progress` | Có | Có theo lớp | Chỉ nếu vấn đề liên quan | Số liệu nhóm |
| `score` | Của chính mình | Theo nhiệm vụ chấm/giảng dạy | Không mặc định | Chỉ số đã tổng hợp |
| `identity_document_ref` | Theo luồng xác minh riêng | Không | Không mặc định | Không |
| `support_notes` | Không mặc định | Không | Chỉ ticket được giao | Không |
| `password_hash` | **Không** | **Không** | **Không** | **Không** |
| `credential_secret` | **Không** | **Không** | **Không** | **Không** |

Các ô “Có” vẫn phụ thuộc quyền cụ thể, khóa học, tenant và trạng thái hồ sơ. Ma trận chỉ là **ví dụ để học**, không phải quyết định pháp lý hay phân quyền cho một hệ thống thực tế.

### 3.3. Purpose-to-field contract

Đối với từng use case, lập hợp đồng:

```yaml
field_access_contract:
  id: instructor-grade-view-v1
  owner: learning-operations
  purpose: grade_assigned_course_submissions
  resource: assessment_result
  action: READ_ONLINE
  requester_scope:
    authenticated: true
    role: assigned_instructor
    rows: assigned_courses_only
  allowed_fields:
    - learner_display_code
    - course_code
    - submission_status
    - score
    - feedback_summary
  denied_fields:
    - email
    - phone
    - identity_document_ref
    - support_notes
    - password_hash
    - authentication_secret
  retention_or_cache_policy_ref: limited-client-caching
  audit_policy_ref: assessment-access-audit
  review_triggers:
    - role_changed
    - field_schema_changed
    - purpose_changed
    - new_export_channel
```

Đây là schema **minh họa**, không phải cú pháp chính sách Spring Security có sẵn. Mỗi trường trong `allowed_fields` phải được kiểm soát tại API/query/serializer; một file YAML không tự tạo cơ chế bảo mật nếu thiếu enforcement.

### 3.4. Phân biệt bắt buộc, hữu ích và tò mò

| Tình huống | Quyết định |
| --- | --- |
| Giảng viên cần `score` để xác nhận kết quả | Có thể cấp đúng lớp và hành động |
| Giảng viên muốn email của mọi học viên để tự gửi kết quả | Ưu tiên chức năng gửi thông báo trên backend nếu đáp ứng mục đích |
| Hỗ trợ muốn xem token đăng nhập để tìm lỗi | Không cung cấp token; dùng event code, request ref và cơ chế xác minh phù hợp |
| Nhà phân tích muốn mọi trường “để sau này dùng” | Không phải mục đích cụ thể; thiết kế báo cáo theo chỉ số |
| Người học cần kiểm tra email đã khai | Có thể cung cấp email của chính họ sau xác thực phù hợp |

**Need-to-know** không phải “người này làm trong công ty nên nên biết”; nó là quyền phục vụ một nhiệm vụ đã xác định đối với tài nguyên và thời điểm cụ thể.

## 4. Phân loại và gắn nhãn đến cấp trường

### 4.1. Không coi cả bảng là một loại dữ liệu đồng nhất

Một bảng có thể chứa cả metadata nghiệp vụ ít nhạy cảm và dữ liệu cần giới hạn cao:

| Field | Tag loại dữ liệu | Mức bảo vệ minh họa | Mối quan tâm |
| --- | --- | --- | --- |
| `course_code` | course_metadata | INTERNAL | Độ chính xác và quyền theo khóa |
| `learner_display_code` | pseudonymous_identifier | CONFIDENTIAL nếu có thể liên kết người | Ghép nối với bảng ánh xạ |
| `email` | personal_data/contact | CONFIDENTIAL | Tiết lộ thông tin cá nhân |
| `score` | assessment_result | CONFIDENTIAL | Bí mật và toàn vẹn kết quả |
| `verification_document_ref` | identity_verification | RESTRICTED khi gắn với hồ sơ nhạy cảm | Mở đường tới chứng từ |
| `password_hash` | authentication_data | RESTRICTED | Không phải field trả cho API người dùng |
| `mfa_recovery_code` | authentication_secret | RESTRICTED | Không tiết lộ trong use case thông thường |

Nhãn/level là **tín hiệu** cho policy; vẫn phải xét actor, purpose, action, ownership và bối cảnh. Một field `score` có thể được cung cấp cho học viên chính chủ nhưng không cho học viên khác.

### 4.2. Tag theo trường, record, object và ngữ cảnh

Ví dụ object `score_report.xlsx` có cả mã học viên, điểm và giấy tờ xác minh nhúng. Khi không thể tách quyền theo cột của file, toàn object phải được bảo vệ tương xứng với phần nhạy cảm, hoặc tạo **bản xuất riêng** chỉ gồm dữ liệu cần. Field-level minimization trong API không tự loại các sheet ẩn và metadata trong file.

### 4.3. Nhãn của dữ liệu dẫn xuất

Một biểu thức `COUNT(completed)` từ bảng có PII tạo dữ liệu dẫn xuất. Không mặc định mọi output tổng hợp là `PUBLIC`:

- Nhóm chỉ có một người có thể làm lộ thông tin.
- Có thể kết hợp nhiều báo cáo để suy ngược dữ liệu.
- Thông tin thống kê có thể chịu nghĩa vụ hợp đồng.
- Đầu ra có thể không nhạy cảm về confidentiality nhưng vẫn cần integrity cao.

Vì vậy, **phân loại output sau biến đổi** và giữ nguồn/lineage để đánh giá tác động, không tự hạ nhãn nguồn.

## 5. ABAC và nguyên tắc least privilege theo field

### 5.1. Các thuộc tính để quyết định

**Attribute-Based Access Control (ABAC)** cho phép quyết định dựa trên:

- **Subject:** người dùng/service, vai trò, tenant, đơn vị, khóa được giao, tình trạng xác thực.
- **Object:** resource ID, owner, learner ID, course ID, nhãn, tag, trạng thái.
- **Field:** tên trường, loại dữ liệu, mức phân loại và nghĩa vụ.
- **Action:** READ_ONLINE, EDIT, EXPORT_SELECTED, EXPORT_BULK, SHARE_EXTERNAL.
- **Purpose:** chấm bài, hỗ trợ lỗi đăng nhập, xác minh chứng chỉ, báo cáo thống kê.
- **Context:** thời gian, người nhận, thiết bị, nơi truy cập hoặc điều kiện phê duyệt khi cần.

Nhãn cao không có nghĩa chỉ người “clearance cao” được xem mọi trường; người có trách nhiệm và mục đích chính đáng mới có thể nhận phần cần thiết.

### 5.2. Mô hình quyết định

```text
ALLOW_FIELD(subject, resource, field, action, purpose, context)
    if authenticated(subject)
    AND permittedPurpose(subject, resource, purpose)
    AND authorizedRowScope(subject, resource)
    AND allowedAction(subject, resource, action)
    AND allowedFieldCategory(subject, field, purpose, action)
    AND conditionsSatisfied(context, resource, field)
    AND noBlockingObligation(resource, field, action)
otherwise DENY or REQUIRE_REVIEW
```

Đây là pseudocode, không phải logic thực thi trực tiếp. Cần có nguồn đáng tin cho quyền và thuộc tính; không sử dụng role, tenant ID hoặc purpose do client tự khai như một quyết định đã được phê duyệt.

### 5.3. Quy tắc ưu tiên

1. Kiểm tra quyền **truy cập resource/row**.
2. Kiểm tra quyền thực hiện **hành động** trên resource.
3. Xác định **tập field tối thiểu** cho mục đích.
4. Đối chiếu nhãn, tag, ràng buộc hoặc luật bắt buộc của từng field.
5. Áp masking/aggregation khi thực sự là đầu ra phù hợp.
6. Trả kết quả theo response contract và xử lý cache/log/export riêng.

Nếu có một quy tắc cấm cấp `password_hash` qua API, không được để một rule `admin_can_view_all` ghi đè nó chỉ vì người gọi là quản trị viên.

### 5.4. Default deny cho field mới

Khi schema thêm `health_note` hoặc `verification_result_reason`, response cũ không nên tự chứa trường mới. **Allowlist response** khiến field mới không xuất hiện cho đến khi người có trách nhiệm xác định purpose và chính sách.

Một blocklist như `@JsonIgnore(password)` có thể bỏ sót field mới `mfa_recovery_code`. Cần ưu tiên DTO/projection theo use case và contract test để ngăn rò rỉ khi domain model thay đổi.

## 6. Server phải xác minh cả record scope và field scope

### 6.1. Vấn đề IDOR/BOLA và “lọc nhầm phía client”

Ví dụ endpoint:

```text
GET /api/courses/C-07/learners
```

Nếu client chỉ ẩn học viên ngoài lớp nhưng backend trả toàn bộ danh sách cùng email/điểm, điều đó vẫn là rò dữ liệu. Tương tự, nếu query lọc đúng cột nhưng không giới hạn course/tenant, người dùng có thể truy cập dữ liệu người khác bằng cách đổi ID.

**Phải kiểm tra BOLA/IDOR và field-level authorization đồng thời.** Không dựa vào tham số `courseId` hoặc `learnerId` từ URL để suy quyền.

### 6.2. “Trước tiên lọc hàng, sau đó chọn cột” là mô hình tư duy

```mermaid
flowchart TD
    A["Authenticated subject và purpose"] --> B{"Có quyền với course/record?"}
    B -->|"Không"| DENY["DENY"]
    B -->|"Có"| C["Tính row scope từ assignment/ownership"]
    C --> D["Chọn allowed fields cho hành động và purpose"]
    D --> E{"Nhãn/tag hoặc policy cấm field nào?"}
    E -->|"Có"| F["Loại field hoặc masking theo policy"]
    E -->|"Không"| G["Tạo projection tối thiểu"]
    F --> G
    G --> H["Serialize DTO đã kiểm tra"]
    H --> I["Response, cache và audit có phạm vi"]
```

Thứ tự logical có thể được tối ưu trong SQL hoặc policy engine; yêu cầu bảo mật là cả **row constraints** và **field constraints** phải được áp trước khi dữ liệu không được phép tới caller.

### 6.3. Filter do backend xác định

Không an toàn:

```sql
-- Không làm: course IDs lấy nguyên từ request mà không xác minh.
SELECT *
FROM assessment_results
WHERE course_id IN (:client_supplied_course_ids);
```

Tốt hơn về mặt ý tưởng:

```sql
SELECT learner_display_code,
       course_code,
       submission_status,
       score
FROM assessment_results
WHERE tenant_id = :verified_tenant_id
  AND course_id IN (:server_authorized_course_ids)
  AND term_id = :approved_term_id
  AND finalized = TRUE;
```

Trong triển khai thực tế:

- `verified_tenant_id` lấy từ danh tính/tenant membership đáng tin.
- `server_authorized_course_ids` tính từ phân công hiện hành; tập rỗng phải trả kết quả rỗng hoặc deny, không bỏ điều kiện `IN`.
- `approved_term_id` phải thuộc phạm vi use case được phép.
- Tên field và schema là minh họa; sửa theo domain thực tế.
- Query vẫn cần bảo vệ khỏi SQL injection bằng tham số hóa, không ghép raw SQL từ user input.

### 6.4. Column-level và row-level DB security

Một số hệ quản trị cơ sở dữ liệu có **column privileges**, **views** hoặc **Row-Level Security (RLS)**. Những cơ chế này có thể làm lớp phòng vệ bổ sung cho ứng dụng. Cần xác minh:

- DB user của ứng dụng có quyền gì? Dùng một tài khoản superuser có thể bypass một số cơ chế.
- Session/tenant context có được gán đúng khi connection pooling tái sử dụng kết nối không?
- View có vô tình join thêm cột nhạy cảm hoặc cho truy vấn nguồn qua đường khác không?
- Các tác vụ batch/export có dùng role khác và bypass field policy không?

Không mặc định rằng mọi cơ sở dữ liệu thực hiện RLS/column masking giống nhau; nên kiểm tra tài liệu và test trên sản phẩm đang sử dụng.

## 7. REST API: DTO riêng theo nghiệp vụ, không trả nguyên entity

### 7.1. Ví dụ endpoint nguy hiểm

```java
// Ví dụ KHÔNG nên dùng trong API nhạy cảm.
@GetMapping("/learners/{id}")
public LearnerEntity getLearner(@PathVariable String id) {
    return repository.findById(id).orElseThrow();
}
```

Nếu `LearnerEntity` có email, số định danh, credential metadata và internal notes, serializer có thể xuất những field không được phép. Một annotation tắt serialize ở vài field hôm nay không bảo đảm entity mới thêm field ngày mai vẫn an toàn.

### 7.2. DTO theo use case

```java
package com.example.learning.api;

public record LearnerProgressView(
        String courseCode,
        String lessonCode,
        int completionPercent,
        String progressStatus
) {}

public record InstructorGradeView(
        String learnerDisplayCode,
        String courseCode,
        Integer score,
        String submissionStatus
) {}

public record SupportTicketView(
        String ticketId,
        String safeErrorCode,
        String workflowStatus,
        String requestReference
) {}
```

Ba DTO này phục vụ ba mục đích khác nhau; không có `email`, `phone`, `passwordHash` hoặc `identityDocumentRef` vì các use case không cần. Trường `learnerDisplayCode` vẫn có thể liên kết tới cá nhân và cần phân quyền/retention phù hợp.

### 7.3. Server-side service phải xác thực ngữ cảnh

```java
package com.example.learning.application;

import com.example.learning.api.InstructorGradeView;
import java.util.List;
import org.springframework.stereotype.Service;

@Service
public final class InstructorGradeService {
    private final AssignmentAuthorization authorization;
    private final GradeProjectionRepository repository;

    public InstructorGradeService(
            AssignmentAuthorization authorization,
            GradeProjectionRepository repository) {
        this.authorization = authorization;
        this.repository = repository;
    }

    public List<InstructorGradeView> findGrades(
            AuthenticatedPrincipal principal,
            String courseId,
            String termId) {
        // Yêu cầu phải được kiểm tra theo course/tenant thực tế.
        authorization.requireMayReadGrades(principal, courseId, termId);

        // Repository chỉ trả các cột phù hợp contract.
        return repository.findAuthorizedGradeViews(
                principal.tenantId(), courseId, termId);
    }
}
```

Các type `AssignmentAuthorization`, `AuthenticatedPrincipal` và `GradeProjectionRepository` là thành phần ứng dụng minh họa, không phải class Spring Boot có sẵn. Không xây `AuthenticatedPrincipal` từ tham số request không đáng tin; cần lấy từ security context đã xác minh.

**Đặc biệt:** phương thức `requireMayReadGrades` phải kiểm tra người gọi thực sự phụ trách khóa học trong tenant, không chỉ kiểm tra role `INSTRUCTOR`.

### 7.4. Repository projection qua Spring Data JPA

Giả sử entity và field mapping của dự án phù hợp với tên trong truy vấn:

```java
package com.example.learning.application;

import com.example.learning.api.InstructorGradeView;
import java.util.List;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.Repository;
import org.springframework.data.repository.query.Param;

public interface GradeProjectionRepository
        extends Repository<AssessmentResultEntity, Long> {

    @Query("""
        select new com.example.learning.api.InstructorGradeView(
            r.learnerDisplayCode,
            r.courseCode,
            r.score,
            r.submissionStatus
        )
        from AssessmentResultEntity r
        where r.tenantId = :tenantId
          and r.courseId = :courseId
          and r.termId = :termId
          and r.finalized = true
        """)
    List<InstructorGradeView> findAuthorizedGradeViews(
            @Param("tenantId") String tenantId,
            @Param("courseId") String courseId,
            @Param("termId") String termId);
}
```

Đoạn code là **ví dụ lớp repository và projection**, không phải ứng dụng chạy độc lập: cần entity mapping, dependencies Spring Data JPA và project package tương ứng. Điểm quan trọng là query **chỉ chọn field cần** và ràng buộc tenant/course/term mà service đã xác thực. Không đưa `SELECT *` hoặc toàn entity vào vòng chuyển DTO nếu có thể dùng projection ngay tại nguồn.

### 7.5. Không nhầm DTO với authorization

DTO không chứa `passwordHash` là tốt, nhưng nếu endpoint trả DTO của **mọi người học** cho người không có quyền, rủi ro vẫn xảy ra. DTO/projection và kiểm tra bản ghi là hai lớp **phải cùng tồn tại**.

Tương tự, `@JsonIgnore` hay `@JsonView` có thể hữu ích trong các trường hợp nhất định, nhưng nếu dựa riêng vào annotation trên entity sẽ khó kiểm soát cách serializer lồng object hoặc phát sinh field mới. DTO chuyên biệt và contract test rõ ràng thường dễ kiểm soát hơn.

## 8. Động hay tĩnh: xử lý yêu cầu chọn field từ client

### 8.1. Client đề nghị field, server quyết định field

Một API có tham số:

```text
GET /api/learners/L-101?fields=displayName,progress,email
```

Không được ghép danh sách field client gửi thẳng vào SQL hoặc serializer. Server phải **đối chiếu tập field được phép cho actor, resource, action, purpose và trạng thái hiện tại**.

### 8.2. Giao tập field

Định nghĩa:

- `R`: tập field được client yêu cầu.
- `P`: tập field policy cho phép theo actor/resource/purpose/action.
- `C`: tập field phù hợp response contract đã đăng ký.

Khi request cho phép chọn field, tập field kết quả có thể là:

\[
F_{\text{output}} = R \cap P \cap C
\]

Với contract bắt buộc có field định danh kỹ thuật phục vụ UI, nên định nghĩa chính xác tập field bắt buộc và chỉ thêm khi nó **cũng được phép**; không âm thầm gửi lại mọi thuộc tính của entity.

Một số hệ thống có thể **reject** request chứa field không được phép thay vì silently bỏ field, nhất là để phát hiện dò schema. Chọn hành vi rõ trong API contract và audit hợp lý, không vô tình tiết lộ sự tồn tại của field bí mật qua error message.

### 8.3. Ví dụ mã giả

```text
function resolveFields(requested, principal, resource, purpose, action):
    if not authorizedToAccessResource(principal, resource, action):
        return DENY

    contractFields = registeredFieldsForPurpose(purpose, action)
    policyFields = fieldPolicy.allowedFor(
        principal, resource, purpose, action
    )

    if requested contains unknown_or_forbidden_fields:
        return DENY_OR_VALIDATION_ERROR

    allowed = intersect(requested, contractFields, policyFields)
    if allowed is empty:
        return DENY

    return DATA_PROJECTION_WITH_AUTHORIZED_ROW_SCOPE(allowed)
```

Không tin giá trị `purpose` do caller tự khai; server cần xác định use case hợp lệ cho route/role và nguồn chính sách. Trường có thể cần kiểm tra thêm tình huống cụ thể như dữ liệu của trẻ em hoặc hồ sơ có nghĩa vụ bảo vệ đặc thù.

### 8.4. Tránh suy đoán schema bằng response

Một API không nên phản hồi `field identityDocumentRef exists but forbidden for learner L-102` nếu caller không được quyền biết tài sản đó. Cách trả lỗi phải cân bằng khả năng debug với việc không lộ metadata nhạy cảm. Không cần xuất tên field bí mật vào log công khai hoặc thông báo cho người không có quyền.

## 9. GraphQL và field selection không tự tạo bảo mật

### 9.1. Selection set là yêu cầu, không phải quyền

GraphQL cho client chọn field:

```graphql
query {
  learner(id: "L-101") {
    displayName
    progress
    email
    verificationDocuments {
      storageUrl
    }
  }
}
```

Server phải kiểm tra quyền của `learner` theo record/tenant và quyền đối với **mỗi trường nhạy cảm cùng quan hệ nested**. Việc client chỉ yêu cầu `displayName` và `progress` giúp giảm response, nhưng client độc hại có thể yêu cầu thêm field nếu schema expose và resolver không kiểm tra.

### 9.2. Những điểm cần bảo vệ

- Field resolvers nhạy cảm có authorization thực tế, không chỉ root query.
- Nested relationships và lists có row scope, depth/complexity limits phù hợp.
- DataLoader/cache không dùng nhầm dữ liệu đã giải quyền của user khác.
- Introspection là một vấn đề riêng; tắt introspection **không thay authorization**.
- Errors không phản chiếu data/exception chứa PII.
- Mutation trả response đã lọc field phù hợp, không toàn entity.
- Subscriptions chỉ đẩy event và fields trong phạm vi người nhận khi mỗi event phát ra.

GraphQL cũng cần bảo vệ trước truy vấn gây tải lớn; limit về complexity và rate là bổ sung cho field policy, không thể thay quyền truy cập.

## 10. Field-level masking, redaction, pseudonymization và aggregation

### 10.1. Khi nào trả trường, khi nào không trả?

Có ba lựa chọn phổ biến:

1. **Không trả field:** khi use case không cần hoặc actor không được phép biết. Đây thường là phương án ưu tiên.
2. **Trả phiên bản đã biến đổi:** khi công việc cần một phần giá trị, chẳng hạn bốn ký tự cuối của số tham chiếu, hoặc chỉ trạng thái đã xác minh.
3. **Trả kết quả tổng hợp:** khi chỉ cần đếm/trung bình/thống kê nhóm thay vì dữ liệu từng cá nhân.

Masking không hợp thức hóa việc trả một field **không cần thiết**. Nếu giảng viên không cần `phone`, tốt nhất là không có `phone` trong response, chứ không nhất thiết gửi `phone="***0001"`.

### 10.2. So sánh kỹ thuật

| Kỹ thuật | Đầu ra | Giới hạn |
| --- | --- | --- |
| Omit field | Không có thuộc tính trong response | Client phải xử lý schema đúng |
| Null/placeholder | Field có key nhưng không có giá trị đầy đủ | Có thể tiết lộ tồn tại field/trạng thái |
| Partial masking | Hiện vài ký tự của dữ liệu | Có thể suy đoán hoặc ghép với nguồn khác |
| Redaction | Loại hoàn toàn phần nội dung khỏi bản xuất | Phải kiểm tra metadata, file ẩn, text layer |
| Tokenization | Thay giá trị bằng token | Kho ánh xạ còn rủi ro, token vẫn liên kết được |
| Pseudonymization | Thay trực tiếp định danh bằng mã | Không đồng nghĩa ẩn danh; cần đánh giá khả năng nối |
| Aggregation | Chỉ số nhóm | Nhóm nhỏ/lọc chéo có thể tái nhận diện |
| View-only access | Xem qua ứng dụng có kiểm soát | Không bảo đảm chống chụp ảnh/sao chép thủ công |

### 10.3. Ví dụ trả trạng thái thay vì dữ liệu gốc

Nhân viên hỗ trợ cần biết email đã được xác minh để xử lý lỗi thông báo. Thay vì trả email của học viên, API có thể trả:

```json
{
  "ticketId": "T-2007",
  "accountStatus": "ACTIVE",
  "emailVerificationStatus": "VERIFIED",
  "notificationLastAttempt": "FAILED",
  "safeFailureCode": "MAIL_DELIVERY_TIMEOUT"
}
```

Nếu nhân viên cần gửi lại thông báo, backend có thể triển khai lệnh `resendNotification(ticketId)` sau khi kiểm tra quyền, thay vì trả địa chỉ để tự xử lý thủ công. **Trả năng lực thực hiện tác vụ** đôi khi an toàn hơn trả toàn bộ dữ liệu mà tác vụ dùng nội bộ.

### 10.4. Masking theo đúng người nhận

Một trường có thể có các view:

| Actor và mục đích | Biểu diễn phù hợp |
| --- | --- |
| Chính chủ xem hồ sơ | Giá trị liên hệ của chính họ theo kiểm tra xác thực |
| Nhân viên cần kiểm tra số điện thoại đích | Một vài chữ số cuối, nếu đủ |
| Giảng viên chấm điểm | Không có số điện thoại |
| Báo cáo KPI khóa học | Số liệu tổng hợp, không có định danh |

Thứ tự quyết định: **xác minh quyền và mục đích → chọn biểu diễn tối thiểu → serialize**. Không làm masking chỉ ở React hoặc template HTML nếu API vẫn trả dữ liệu gốc.

## 11. Null, omit và lỗi phân biệt quyền

### 11.1. Ba trạng thái không giống nhau

Một response có thể:

```json
{
  "learnerCode": "L-101",
  "score": null
}
```

Giá trị `null` có thể nghĩa là chưa chấm, bị hạn chế, không tồn tại hoặc lỗi tải. Nếu trộn các trường hợp này, client và người dùng sẽ hiểu sai.

Nên định nghĩa API contract:

- **Omitted:** không thuộc response contract hoặc không được phép cung cấp trong use case.
- **Null:** giá trị hợp lệ chưa có hoặc được phép biểu diễn trống theo schema.
- **Explicit status:** khi nghiệp vụ cần biết lý do như `PENDING_GRADE`, nhưng lý do đó cũng phải được phép cung cấp.

Không sử dụng thông báo khác biệt chi tiết để người không được quyền suy ra có hồ sơ nhạy cảm hay không.

### 11.2. Không trả field dư trong metadata

Ngay cả khi body đã lọc, các kênh khác có thể lộ field:

- Response headers chứa email hoặc internal IDs.
- Error detail chứa tên khách hàng hoặc nội dung câu truy vấn.
- Pagination link có query PII.
- ETag/cache key bị xây từ dữ liệu nhạy cảm.
- JSON metadata `debug` hoặc `rawObject` vô tình chứa entity.
- OpenAPI examples đưa dữ liệu thật hoặc field không thuộc contract.

Tối thiểu hóa phải áp cho **toàn bộ response và đường truyền**, không chỉ thuộc tính JSON chính.

## 12. Cache và frontend: đừng lưu dữ liệu mà người dùng không cần

### 12.1. API không trả thì client khó vô tình lộ hơn

Thiết kế không tốt:

1. Backend gửi full learner profile.
2. Frontend chỉ render `displayName` và `progress`.
3. State management lưu toàn entity trong bộ nhớ.
4. Browser devtools, local storage, crash capture hoặc analytics SDK thấy thêm `email`, `phone` và thông tin xác minh.

Thiết kế tốt hơn:

1. Backend xác thực mục đích và quyền.
2. Query chỉ lấy trường phục vụ use case.
3. Response DTO chứa đúng field được phép.
4. Client cache đúng DTO và thời hạn cần thiết.
5. Giao diện không cần logic che dữ liệu vốn chưa từng nhận.

### 12.2. Cache key phải gắn với quyền

Một cache lưu response đã được lọc cho admin rồi trả lại cùng URL cho học viên là lỗi nghiêm trọng. Nếu cache có dữ liệu theo quyền, phải xác định:

- Tách theo actor/tenant/purpose/entitlement hoặc cơ chế an toàn tương đương.
- Chính sách invalidation khi quyền/nhãn thay đổi.
- Response nhạy cảm có phù hợp để CDN/shared cache lưu không?
- Người dùng đăng xuất hoặc chuyển tài khoản thì state/cache có bị xóa không?
- Các fragment hoặc nested response có bị dùng lại xuyên người nhận không?

Không chỉ dựa vào `Cache-Control` mà không kiểm tra CDN/proxy/app cache thực tế. Một hệ thống có thể có nhiều lớp cache với cách chia khóa khác nhau.

### 12.3. Search, autocomplete và preview

Search index có thể lưu field không dùng trên UI, rồi lộ qua snippet, suggestion hoặc highlight. Một người chỉ có quyền xem tên khóa học không nên nhận autocomplete dựa trên email hoặc ghi chú hỗ trợ của học viên.

Đặc biệt lưu ý: kết quả `0 matches`, count, thứ tự sắp xếp hoặc facet có thể tiết lộ thông tin ở mức suy luận. Field-level security và row-level security cần áp cho **search query, snippet, facet, preview và export**.

## 13. Không cho export vượt quá quyền đọc field

### 13.1. Export tạo bản sao có vòng đời riêng

Người dùng có thể chỉ nhìn thấy ba cột ở bảng UI nhưng API xuất CSV lại dùng `SELECT *`. Một file tải về có thể chứa cột ẩn, sheet ẩn, metadata hoặc thông tin được ghép từ nguồn khác.

**Quyền Export** phải được kiểm tra riêng với `READ_ONLINE`:

| Hành động | Kiểm soát |
| --- | --- |
| Xem danh sách | Phạm vi bản ghi và field theo mục đích |
| Tải từng hồ sơ | Được phép tạo bản cục bộ với field cần thiết không? |
| Export nhiều bản ghi | Khối lượng, người nhận, nhãn, cột, purpose, phê duyệt khi cần |
| Share bên ngoài | Người nhận cụ thể, hạn sử dụng, điều kiện tiếp tục xử lý |
| Tạo báo cáo tổng hợp | Kiểm tra nhóm nhỏ, lineage, nhãn output và integrity |

### 13.2. Ví dụ API export an toàn hơn

```text
Request:
  POST /api/course-reports/export
  purpose = "external_completion_review"
  period = "2026-Q4"
  requestedFormat = "CSV"

Server-side:
  resolve authenticated actor and approved recipient
  check purpose and export permission
  derive authorized course scope
  choose approved aggregate projection
  validate suppression/group-size policy
  label output and set artifact retention/expiry
  deliver through authorized download gateway
```

Không cho phép caller tự đưa `requestedFields=["email","identity_document_ref"]` để vượt contract. Đối với job bất đồng bộ, cần đánh giá lại quyền/nhãn trước khi chạy và tại thời điểm tải artifact nếu chính sách yêu cầu.

### 13.3. Bảo vệ CSV/PDF/XLSX

- CSV cần serialize đúng và chống rủi ro formula injection khi mở bằng bảng tính.
- XLSX có thể có sheet ẩn, công thức, pivot cache và comment.
- PDF cần redaction thật, không chỉ đặt hộp màu che chữ.
- JSON có thể chứa nested object hoặc field mới do serializer thêm.
- ZIP có thể chứa tệp con chưa kiểm tra hoặc nhãn không phù hợp.

**Field projection từ SQL không tự bảo đảm tệp cuối đã an toàn** nếu serializer hoặc pipeline thêm dữ liệu khác. Cần kiểm tra artifact theo contract và nhãn thực tế trước khi phân phối.

## 14. Telemetry và audit: trả ít field không có nghĩa log ít field

### 14.1. Một lỗ hổng phổ biến

API trả `InstructorGradeView` chỉ bốn trường, nhưng middleware ghi:

```java
// Không làm: log toàn DTO/entity hoặc response gốc.
log.info("loaded learner = {}", learnerEntity);
```

`toString()` của entity hoặc exception có thể ghi email, password verifier, giấy tờ, bearer token hay nội dung bài nộp. **Access minimization không hoàn chỉnh nếu log/APM nhận full entity trước khi response được lọc**.

### 14.2. Event cần cho vận hành

Ví dụ một audit/log tối thiểu:

```json
{
  "event": "grades_view_accessed",
  "actorRef": "authorized-instructor-ref",
  "courseRef": "C-07",
  "action": "READ_ONLINE",
  "purposeRef": "grade_assigned_submissions",
  "outcome": "ALLOWED",
  "requestRef": "req-412"
}
```

Đây là ví dụ, không có email, điểm hoặc toàn bộ response. Các reference vẫn có thể liên kết người/tài sản, nên cần **quyền và retention của audit**. Có trường hợp security audit cần actor/action/time chính xác để điều tra; tối thiểu hóa không có nghĩa bỏ mất bằng chứng cần thiết.

### 14.3. Traces và exception

Span name và request URL nên chuẩn hóa như `GET /learners/{learnerId}/progress`, thay vì gắn email, ID cá nhân hoặc query token. Không đặt JSON body hoặc danh sách field bị cấm vào span attributes, baggage hay exception message.

Security/operational logging phải được thiết kế theo mục đích riêng, không trở thành “lối đi vòng” đưa mọi trường bị chặn ở API tới một kho log truy cập rộng.

## 15. Data lineage: field đã đi đâu sau khi được phép đọc?

### 15.1. Một phép chọn trường là một quyết định luồng dữ liệu

Ví dụ:

```mermaid
flowchart LR
    DB[("learner_records: email, score, progress, document_ref")]
    API["Instructor API: score, progress, display_code"]
    SELF["Self-service API: contact, progress"]
    AGG["Analytics: aggregate counts"]
    VIEW["Instructor UI / cache có quyền"]
    ME["Learner UI"]
    REPORT["Course completion report"]
    DB -->|"row scope + field projection"| API --> VIEW
    DB -->|"ownership check + selected fields"| SELF --> ME
    DB -->|"aggregate + disclosure review"| AGG --> REPORT
```

Mỗi mũi tên nên có:

- Mục đích và chủ thể/đường truy cập.
- Field thực sự được truyền.
- Phép biến đổi (projection, masking, aggregation).
- Nhãn, owner và dữ liệu dẫn xuất.
- Thời gian giữ và nơi nhận.

Nếu field `email` đột ngột xuất hiện trong một response vốn chỉ chứa điểm, thay đổi đó cần được xem như **thay đổi data flow**, không chỉ thay đổi DTO vô hại.

### 15.2. Copy, sync, index và backup

Ngay cả khi API chỉ xuất ít trường, nguồn gốc vẫn chứa các trường khác. Nguồn, backup và dữ liệu test cần phân loại/retention phù hợp. Bản export dẫn xuất cũng cần quản lý riêng:

| Bản sao | Câu hỏi |
| --- | --- |
| UI/browser state | Có lưu field không cần hoặc lưu sau logout không? |
| CDN/app cache | Có chia sẻ response giữa user/tenant không? |
| BI/search index | Có index/snippet chứa field bị cấm ở view? |
| CSV/PDF export | Có cột, sheet, metadata hoặc object ẩn không? |
| Queue/event | Có gửi full entity thay vì event DTO tối thiểu không? |
| Logs/APM | Có serializing request/entity/response trước masking không? |
| Backup/snapshot | Có phục hồi trạng thái quyền/nhãn cũ không? |
| Test/dev data | Có copy nguyên production để test một trường không? |

Không giả định một request chỉ trả ba field nghĩa là hệ thống đã loại những field khác khỏi tất cả bản sao.

## 16. Retention và quyền xóa theo mục đích

### 16.1. Trường có thể cần lưu nhưng không cần phát tán

Giấy tờ xác minh danh tính có thể cần được lưu trong một quy trình xác minh có căn cứ; **hệ thống khác chỉ cần trạng thái `VERIFIED/NOT_VERIFIED`**. Khi hết mục đích hoặc thời hạn lưu, phải đánh giá xử lý bản gốc và bản dẫn xuất theo policy.

Một field `retention_policy_ref` không tự tạo xóa thực tế; cần:

1. Mốc bắt đầu tính thời hạn.
2. Sự kiện kết thúc mục đích.
3. Quy tắc giữ hợp lệ hoặc ngoại lệ có thẩm quyền nếu có.
4. Các nơi có bản sao, version, trash, cache, log và backup.
5. Trạng thái/xác minh việc xử lý.

### 16.2. Giữ dữ liệu nào để giải trình?

Một audit event có thể cần giữ `actor_ref`, `action`, `resource_ref` và `timestamp` để chứng minh quyền sử dụng; không nhất thiết lưu giá trị email, giấy tờ hoặc điểm cụ thể đã được đọc. Khi người dùng có yêu cầu xóa hợp lệ, phải đánh giá riêng việc giữ audit và các nghĩa vụ liên quan, không tự xóa hoặc giữ vô hạn tất cả.

### 16.3. Dữ liệu test

Nếu đang kiểm thử endpoint chỉ trả `score` và `progress`, không cần sao chép toàn bộ database học viên production gồm giấy tờ và secrets. Ưu tiên synthetic fixtures, dữ liệu giả lập cho các vai trò/tenant, và kiểm thử kiểm soát theo field bằng giá trị canary không phải dữ liệu thật.

Trong trường hợp đặc biệt cần dữ liệu thật, phải có mục đích, giới hạn, quyền, biện pháp xử lý, retention và approval phù hợp; **gắn nhãn `test` không làm dữ liệu tự ít nhạy cảm hơn**.

## 17. Field-level minimization trong microservices và event-driven

### 17.1. Không gửi toàn entity giữa dịch vụ

Giả sử `assessment-service` cần thông báo rằng một bài nộp đã được chấm. Một event xấu:

```json
{
  "event": "assessment_graded",
  "entireLearnerProfile": {
    "email": "learner@example.test",
    "phone": "0900000001",
    "identityDocument": "document-ref",
    "passwordHash": "do-not-send"
  },
  "score": 88
}
```

Event này đưa dữ liệu thừa vào message broker, DLQ, retries, consumer logs và hệ thống phụ trợ. Event tốt hơn với mục đích cập nhật trạng thái:

```json
{
  "eventType": "assessment_graded",
  "schemaVersion": 1,
  "assessmentRef": "A-718",
  "courseRef": "C-07",
  "gradingState": "FINALIZED"
}
```

Consumer thực sự cần gửi thông báo có thể gọi một chức năng thông báo có kiểm soát, thay vì dùng địa chỉ email thô được nhân bản trong mọi event.

### 17.2. Schema registry, consumer scope và message key

- Định nghĩa event contract theo purpose/consumer, field allowlist và schema version.
- Kiểm tra bổ sung field mới có hợp đồng và phân loại chưa.
- Không dùng email/identity document number làm message key để tránh lộ qua broker metadata.
- Dead-letter queue và retry topic vẫn giữ event payload; cần bảo vệ và retention.
- Không dùng một sự kiện `full_user_updated` chung để “đảm bảo mọi service có đủ thông tin”, khi từng consumer chỉ cần vài trường.
- Nếu consumer cần thông tin mới, yêu cầu đánh giá purpose và cập nhật schema có kiểm soát.

### 17.3. Field policy khi dữ liệu được suy ra gián tiếp

Một API chỉ trả `isScholarshipEligible=true` có thể tiết lộ một suy luận nhạy cảm nếu điều kiện dựa trên hồ sơ tài chính hoặc sức khỏe. Việc không trả field gốc là cần nhưng chưa đủ; **field dẫn xuất cũng phải được phân loại theo ý nghĩa và khả năng suy luận**, không coi mọi boolean là vô hại.

## 18. Field minimization và các công cụ tìm kiếm/AI

### 18.1. Search và RAG

Một trợ lý nội bộ lấy tài liệu học viên từ search index có thể vô tình đưa cả `support_notes` hoặc `identity_document_ref` vào context dù câu hỏi chỉ cần tiến độ khóa học.

Thiết kế nên:

1. Chỉ index nội dung theo mục đích và quyền phù hợp.
2. Áp row/document-level authorization trước khi đưa kết quả vào context.
3. Giới hạn field/snippet được truy hồi cho từng use case.
4. Không gửi field nhạy cảm đến model/provider ngoài phạm vi được phép.
5. Kiểm soát log prompt/response, embeddings, cache và retention.
6. Kiểm tra đầu ra có thể suy luận hoặc làm lộ thông tin người khác không.

Không coi model “được nhắc không tiết lộ PII” là cơ chế phân quyền đủ. **Quyền cần được thực thi trong retrieval và data preparation**, không chỉ trong câu lệnh hệ thống của chatbot.

### 18.2. Tạo prompt theo whitelist

Ví dụ trợ lý hướng dẫn môn học chỉ cần:

```json
{
  "courseCode": "C-07",
  "lessonTopic": "Spring Boot security basics",
  "completionPercent": 60,
  "currentLearningGoal": "review access-control concepts"
}
```

Không đưa email, số điện thoại, giấy tờ xác minh, raw support notes hoặc lịch sử thanh toán vào prompt khi nhiệm vụ là gợi ý bài học. Nếu cần cá nhân hóa sâu hơn, đánh giá mục đích và trường cần thiết riêng, không tự đưa full profile vào context.

## 19. Quy trình thực thi chính sách field

### 19.1. Sáu bước vận hành

```mermaid
flowchart TD
    INV["Inventory bảng, API, field và bản sao"] --> PURPOSE["Xác định use case, actor, purpose, action"]
    PURPOSE --> LABEL["Gắn category/label cho field và dữ liệu dẫn xuất"]
    LABEL --> CONTRACT["Định nghĩa allowlist và row scope"]
    CONTRACT --> IMPLEMENT["Enforce tại query + DTO + export + downstream"]
    IMPLEMENT --> VERIFY["Kiểm thử âm tính/dương tính, audit và quan sát"]
    VERIFY --> REVIEW{"Field, quyền hoặc mục đích đổi?"}
    REVIEW -->|"Có"| PURPOSE
    REVIEW -->|"Không"| VERIFY
```

**Bước 1 — Inventory:** lập danh sách schema, field, endpoint, consumer, tệp export, log, cache, index.

**Bước 2 — Purpose:** mô tả nhiệm vụ và đầu ra, người dùng và điều kiện truy cập.

**Bước 3 — Classification:** xác định trường nhạy cảm, nguồn, khả năng suy luận và nghĩa vụ.

**Bước 4 — Contract:** tạo DTO/projection/field policy rõ cho từng use case; default deny field mới.

**Bước 5 — Enforcement:** áp row scope, field scope, action và format tại lớp tin cậy; không dựa vào UI.

**Bước 6 — Verification:** dùng test cho người có quyền và không có quyền; xem response thực, logs, export, search và cache; rà soát sau schema change.

### 19.2. Chủ sở hữu trách nhiệm

| Vai trò | Trách nhiệm |
| --- | --- |
| Data owner | Phê duyệt mục đích, người nhận và field cần cho nghiệp vụ |
| Data steward/privacy | Duy trì taxonomy, field tags, yêu cầu minimization và review |
| Security/authorization | Thiết kế actor/resource/action/context policy và audit |
| Backend engineering | Xây DTO, projection, row scope, serializer và test |
| Frontend engineering | Không lưu/hiển thị dữ liệu ngoài use case, quản lý cache |
| Analytics/BI | Chỉ dùng dữ liệu tối thiểu/tổng hợp và bảo vệ drill-down |
| SRE/platform | Kiểm soát logs, traces, cache, backups, search, export |
| QA/reviewer | Kiểm thử positive/negative và chứng minh hiệu lực |

Không cần mỗi vai trò là một nhóm riêng, nhưng **quyết định hạ mức bảo vệ hoặc thêm field nhạy cảm vào API** phải có thẩm quyền và bằng chứng phù hợp.

### 19.3. Review thay đổi schema

Khi thêm field `identity_verification_reason`, review nên hỏi:

- Field phục vụ chức năng nào, ai cần?
- Nó thuộc category/label nào, có dữ liệu cá nhân hoặc suy luận nhạy cảm không?
- API/DTO/GraphQL/serialization nào sẽ có thể trả nó?
- Cache/index/export/log/event nào có thể tự động mang theo?
- Cần cập nhật test/policy/retention hay thông báo nội bộ không?

Không coi việc thêm column vào DB là thay đổi chỉ ảnh hưởng persistence. **Schema drift** có thể dẫn tới response drift nếu hệ thống serialize tự động.

## 20. Case study: giới hạn field theo vai trò trong nền tảng học tập

### 20.1. Hệ thống ban đầu

Hệ thống có REST API:

```text
GET /api/learner-records/{learnerId}
GET /api/courses/{courseId}/grades
GET /api/support/tickets/{ticketId}
POST /api/reports/export
```

Các endpoint đọc từ `LearnerEntity`, `AssessmentResultEntity` và `SupportTicketEntity`, với nhiều quan hệ JPA. Đội phát triển dùng một DTO “thông tin học viên đầy đủ” cho mọi API. Client tự ẩn một số field theo role.

### 20.2. Những rủi ro

| API | Lỗi tiềm ẩn | Tác động |
| --- | --- | --- |
| Hồ sơ học viên | Đổi `learnerId` có thể lấy người khác | BOLA/IDOR |
| Danh sách điểm | Trả email, phone, giấy tờ và ghi chú | Field-level data leakage |
| Hỗ trợ ticket | Tự mở full learner profile để debug | Access vượt mục đích |
| Report export | `SELECT *` và gửi file cho đối tác | Bulk disclosure |
| Log request/response | Ghi full entity, kể cả dữ liệu đã ẩn trên UI | Bản sao trong telemetry |
| Cache | Cache response toàn entity theo URL chung | Rò giữa user/tenant |
| Search | Index thông tin định danh và snippet | Rò qua autocomplete/facets |

### 20.3. Thiết kế contract mới

| Use case | Row scope | Field hoặc biểu diễn |
| --- | --- | --- |
| Học viên xem tiến độ | Hồ sơ thuộc chính chủ | `course_code`, `lesson_code`, `progress`, `status` |
| Giảng viên xem điểm | Khóa/lớp được phân công | `learner_display_code`, `score`, `submission_status` |
| Support xem trạng thái liên hệ | Ticket được giao và tài khoản liên quan | `account_status`, `verification_status`, `safe_error_code` |
| Cấp chứng chỉ | Hồ sơ trong luồng xác minh đã phê duyệt | Trạng thái xác minh hoặc tài liệu tối thiểu theo nhiệm vụ |
| Nhà kiểm định | Khóa/kỳ và phạm vi hợp đồng đã kiểm tra | `course_code`, `period`, `completed_count` sau review |
| Đội an ninh điều tra | Case, thời gian và actor scope được duyệt | Audit references, sự kiện cần điều tra, không secret |

### 20.4. Mẫu response tốt hơn

Giảng viên nhận:

```json
{
  "courseCode": "C-07",
  "term": "2026-Q4",
  "rows": [
    {
      "learnerDisplayCode": "L-101",
      "score": 88,
      "submissionStatus": "FINALIZED"
    },
    {
      "learnerDisplayCode": "L-102",
      "score": 94,
      "submissionStatus": "FINALIZED"
    }
  ]
}
```

Vẫn cần kiểm tra giảng viên thực sự phụ trách `C-07` và được xem kỳ đó. Mã học viên có thể liên kết với danh tính trong trường, vì vậy file/response không tự là dữ liệu công khai.

Nhà kiểm định có thể nhận:

```json
{
  "period": "2026-Q4",
  "metricDefinition": "course_completion_v2",
  "rows": [
    {"courseCode": "C-07", "completedCount": 138},
    {"courseCode": "C-12", "completedCount": 92}
  ]
}
```

Các giá trị là dữ liệu giả lập. Cần xác định định nghĩa “hoàn thành”, tránh đếm trùng, đánh giá độ lớn nhóm và phạm vi công bố trước khi chia sẻ. Nếu nhà kiểm định có nhu cầu hợp lệ với bản ghi cụ thể, cần workflow riêng thay vì tăng field của báo cáo tổng hợp cho mọi người.

### 20.5. Rà soát đường dữ liệu sau sửa API

Sau khi đổi DTO, nhóm kiểm thử kiểm tra:

1. Người học A không đọc được hồ sơ của người B dù sửa ID trong URL.
2. Giảng viên A không xem được khóa do giảng viên B phụ trách.
3. Response không chứa `email`, `phone`, `identity_document_ref`, `support_notes`, `password_hash`.
4. Nested JSON hoặc error response không trả field bị cấm.
5. Công cụ export không truy vấn nhiều field hơn hợp đồng dữ liệu.
6. Search/preview/cache không làm lộ field đã chặn.
7. Log/traces không ghi entity hoặc request body.
8. Dữ liệu test dùng canary và các tài khoản giả lập, không cần bản sao production.
9. Field mới được thêm vào entity không tự xuất hiện trong API cũ.
10. Khi quyền thay đổi, cached response và signed links cũ được xử lý theo policy.

**Chỉ sau khi kiểm tra được hành vi thực tế trên mọi đường truy cập** mới có cơ sở nói rằng giải pháp đã giảm phạm vi dữ liệu được cung cấp.

## 21. Test matrix: có quyền tới đâu, nhận được field nào?

### 21.1. Kiểm thử truy cập

| Test | Mục tiêu | Kỳ vọng |
| --- | --- | --- |
| Học viên GET hồ sơ chính mình | Quyền chính chủ | Chỉ field thuộc self-service contract |
| Học viên GET hồ sơ người khác | Row-level authorization | Deny, không lộ metadata nhạy cảm |
| Giảng viên GET điểm khóa được giao | Row/field policy | Chỉ điểm và dữ liệu lớp cần thiết |
| Giảng viên GET điểm khóa khác | Course assignment | Deny |
| Support GET ticket không được giao | Ticket scope | Deny |
| Support GET ticket được giao | Field minimization | Chỉ trạng thái và thông tin cần giải quyết |
| Admin thử GET password hash | Deny field đặc biệt | Không có password hash trong response |
| Request `fields=email,documentRef` | Dynamic field allowlist | Reject hoặc omit theo contract, không trả raw |
| Query GraphQL nested sensitive field | Nested field authorization | Deny field nếu không có quyền |
| GraphQL DataLoader cache dùng chung | Cache isolation | Không trả dữ liệu của actor khác |
| Export sau khi quyền bị thu hồi | Revalidate | Không được tải theo quyền cũ |
| Serializer thêm field entity mới | Schema drift | DTO cũ không tự xuất field |
| Exception khi record không tồn tại | Error minimization | Không in raw entity hoặc secret |
| Truy vấn thống kê nhóm một người | Inference control | Review/suppress theo policy |
| Cache response cho role cao | Cache authorization | Không dùng lại cho role thấp |
| Security audit và operational log | Signal minimization | Đủ event cần, không có payload nhạy cảm |
| Kết quả từ RAG/search | Retrieval field filter | Không đưa field bị cấm vào context hoặc snippet |
| Test data chứa secret canary | End-to-end leak test | Không xuất hiện trong API/log/export bất hợp lệ |

### 21.2. Negative và positive assertions

**Negative test** khẳng định những trường không được xuất hiện:

```text
response = GET /api/courses/C-07/grades as instructor_A

assert status(response) == 200
assert keys(response.rows[0])
    subsetOf {"learnerDisplayCode", "score", "submissionStatus"}

assert not containsKeyDeep(response, "email")
assert not containsKeyDeep(response, "phone")
assert not containsKeyDeep(response, "passwordHash")
assert not containsKeyDeep(response, "identityDocumentRef")

as learner_B:
  assert GET /api/learner-records/learner_A is not authorized
```

**Positive test** bảo đảm dữ liệu cần thiết vẫn tới đúng người: giảng viên xem được điểm khóa đã giao, học viên xem được tiến độ của chính họ, nhân viên hỗ trợ nhận mã lỗi đủ để xử lý ticket. Tránh tối thiểu hóa bằng cách trả response rỗng khiến chức năng nghiệp vụ không hoạt động.

### 21.3. Field fuzzing và schema change tests

Có thể tạo test với các tên field giả lập như `secretValue`, `internalNote`, `credentialMaterial`, hoặc thêm một field mới vào entity rồi xác minh DTO không đổi. Đồng thời thử:

- Field path nested.
- GraphQL aliases/fragments.
- Request chọn trường trùng lặp, field không tồn tại.
- Thay case, ký tự đặc biệt hoặc query parameters.
- Truy vấn khác route nhưng chung repository/serializer.
- API bulk và job async có quyền chạy rộng hơn request thông thường.

Không cần dữ liệu thật; fixture giả lập có thể phát hiện đường lộ field tốt hơn việc sao chép hàng nghìn hồ sơ production.

## 22. Chỉ số và kiểm soát vận hành

| Chỉ số | Ý nghĩa |
| --- | --- |
| Tỷ lệ API có response contract/DTO theo purpose | Bao phủ thiết kế tối thiểu |
| Tỷ lệ field nhạy cảm có owner/tag/nhãn | Mức trưởng thành data inventory |
| Số endpoint trả trực tiếp entity persistence | Vùng có nguy cơ schema drift |
| Số request field bị từ chối theo policy | Khả năng phát hiện vượt phạm vi |
| Số trường không cần được loại khỏi DTO/export | Kết quả minimization có kiểm chứng |
| Số lỗi BOLA/field-level được tìm qua test | Chất lượng kiểm soát record và field |
| Tỷ lệ cache theo quyền đã được test | Nguy cơ lộ qua cache |
| Số lần log/trace phát hiện PII hoặc secret | Rủi ro bản sao telemetry |
| Tỷ lệ field mới được review trước deploy | Kiểm soát thay đổi schema |
| Tỷ lệ export có người nhận/mục đích/TTL | Quản trị bản dẫn xuất |
| Thời gian thu hồi quyền sau thay role | Hiệu lực quyền thời gian thực |
| Số trường hợp nhóm nhỏ/suy luận cần review | Tác động của dữ liệu tổng hợp |

**Không đánh giá bằng số byte giảm đơn thuần.** Một response nhỏ chứa bearer token vẫn nguy hiểm; một response chứa thêm vài byte mã nghiệp vụ có thể cần thiết để vận hành. Mục tiêu là **đúng field, đúng người, đúng mục đích**.

### 22.1. Xử lý khi phát hiện field lộ sai

1. **Contain:** chặn endpoint/field hoặc thu hẹp quyền theo mức độ, tránh phát tán thêm.
2. **Identify:** xác định loại field, tài nguyên, actor có khả năng truy cập, phiên bản ứng dụng và khoảng thời gian.
3. **Trace:** xem log, cache, export, browser/client, index, queue, đối tác và bản sao liên quan.
4. **Assess:** phân biệt khả năng truy cập với sự kiện đã quan sát; không khẳng định không có lộ chỉ vì không có log.
5. **Correct:** sửa query/DTO/policy, invalidate cache, xử lý token hoặc credential nếu bị lộ, thu hồi link khi cần.
6. **Verify:** chạy regression test cho row và field, kiểm tra response thực tế và nơi nhận.
7. **Govern:** đánh giá nghĩa vụ thông báo/xử lý liên quan, cập nhật inventory và bài học cho đội phát triển.

Không chỉ “xóa field khỏi giao diện” rồi đóng sự cố. Cần điều tra nơi dữ liệu đã được gửi trước khi sửa.

## 23. Những nhầm lẫn thường gặp

| Nhầm lẫn | Vì sao sai? | Cách làm phù hợp |
| --- | --- | --- |
| “Frontend đã ẩn nên dữ liệu an toàn.” | Network payload/cache vẫn chứa field | Chặn ngay tại query/API |
| “Role ADMIN thì đọc mọi field được.” | Quyền hành động và purpose khác clearance | Policy theo subject, resource, field, purpose |
| “Record thuộc lớp tôi thì mọi field đều hợp lệ.” | Row-level không thay field-level | Áp cả hai loại kiểm soát |
| “Không trả password plaintext là đủ.” | Hash, secret và recovery code cũng nhạy cảm | Không expose credential material qua API thông thường |
| “Chỉ cần `@JsonIgnore`.” | Field mới/nested object/serializer khác có thể lộ | DTO/projection, allowlist, contract tests |
| “GraphQL chỉ trả field client hỏi nên an toàn.” | Client có thể hỏi field khác, resolver thiếu auth | Field resolver và row-level authorization |
| “Masked email là dữ liệu vô danh.” | Có thể liên kết hoặc suy luận | Xem mục đích, khả năng tái nhận diện |
| “Null nghĩa là không có dữ liệu.” | Có thể là bị hạn chế hoặc chưa có | API contract rõ và tránh lộ thông tin |
| “SELECT * rồi map sang DTO cũng giống projection.” | DB/app vẫn đọc dữ liệu thừa, log/caches có thể chạm | Chỉ select field cần khi có thể |
| “Có field-level control thì không cần bảo vệ log.” | Logging có thể ghi full entity trước khi lọc | Thu telemetry tối thiểu từ nguồn |
| “File export có nhãn thấp vì chỉ là báo cáo.” | Có thể chứa nhóm nhỏ, hidden sheet hoặc metadata | Đánh giá output và nhãn dẫn xuất |
| “Hash user ID là vô danh và đủ an toàn.” | Còn liên kết được và vẫn là định danh | Quyền, purpose, retention cho pseudonymous ID |
| “Cache chỉ cải thiện tốc độ.” | Sai cache key gây lộ quyền chéo | Scope và invalidate theo actor/tenant/policy |
| “Giảm field là giảm retention.” | Dữ liệu gốc/bản sao vẫn tồn tại | Quản trị thu, truy cập và lưu/xóa riêng |
| “Chỉ cần thêm test cho field mới ở UI.” | API/export/GraphQL/search/log có thể lộ | End-to-end và negative field tests |

## 24. Bài tập thực hành

Một doanh nghiệp xây nền tảng đào tạo có các bảng `learners`, `courses`, `assessment_results`, `verification_documents` và `support_tickets`. Một endpoint `GET /api/learner/{id}` đang trả toàn entity. Công ty cần hỗ trợ bốn chức năng: học viên xem tiến độ, giảng viên xem bài chấm, nhân viên hỗ trợ giải quyết ticket và nhà kiểm định xem số liệu hoàn thành. Nền tảng có REST, GraphQL, event bus, BI export và cache.

### Yêu cầu

1. Lập danh sách field cần phân loại, gồm field liên hệ, điểm, giấy tờ, mã xác thực và ghi chú.
2. Tạo ma trận actor–purpose–resource–field–action cho bốn chức năng.
3. Chỉ ra field nào nên **loại khỏi response**, field nào cần masking và trường hợp nào chỉ cần aggregate.
4. Thiết kế row scope để giảng viên không xem được học viên của khóa khác.
5. Viết SQL projection cho điểm, chỉ dùng tenant/course được server ủy quyền.
6. Thiết kế hai Java DTO khác nhau cho trang tiến độ và trang chấm điểm.
7. Nêu vì sao đổi `learnerId` trong URL phải bị kiểm tra ở backend.
8. Với tham số `fields=email,score,phone`, mô tả cách giao với allowlist của người gọi.
9. Đề xuất policy cho `password_hash`, `mfa_recovery_code` và `verification_document_ref`.
10. Xác định nơi GraphQL có thể làm lộ field qua nested resolver hoặc subscription.
11. Thiết kế cache key/invalidation theo quyền và người dùng.
12. Nêu cách tránh BI export trả raw field phía sau biểu đồ thống kê.
13. Chỉ ra những dữ liệu có thể tiếp tục nằm trong log, trace, search index và bản export sau khi sửa API.
14. Xây test cho việc thêm một field `sensitiveComment` vào entity mà API cũ vẫn không trả nó.
15. Thiết kế một event gửi trạng thái chấm bài mà không cần email, số điện thoại hoặc full user profile.
16. Xây luồng xử lý khi phát hiện một phiên bản API đã lộ `identity_document_ref` cho giảng viên.
17. Nêu các chỉ số để đo giảm field thừa mà vẫn giữ chức năng chấm bài và theo dõi tiến độ.

### Gợi ý đối chiếu

Một giải pháp đúng không chỉ chọn danh sách field rồi lọc ở UI. Nó phải **kiểm tra bản ghi nào caller được xem, hành động nào được làm, field nào thuộc purpose đó**, trả về DTO/projection tối thiểu và bảo vệ các đường phụ như export, error, log, cache, search và event.

Nếu giảng viên chỉ cần mã học viên, điểm và trạng thái bài, không nên cung cấp email, số điện thoại, tài liệu xác minh hoặc credential material. Nếu nhà kiểm định chỉ cần số lượt hoàn thành theo quý, nên đánh giá output tổng hợp và giới hạn nhóm nhỏ thay vì xuất toàn bộ bảng học viên.

### Checklist triển khai “Chỉ cung cấp field cần dùng”

- [ ] Đã kiểm kê schema, field, API, file, log, cache, search, event và bản xuất.
- [ ] Có data owner, purpose và category/nhãn cho field nhạy cảm.
- [ ] Tách row-level, field-level và action-level authorization.
- [ ] Quyền được xác định từ danh tính/nguồn tin cậy, không lấy nguyên role/purpose/tenant do caller gửi.
- [ ] Mỗi use case có **allowed fields** rõ và trường mới mặc định không xuất hiện.
- [ ] Đã xét liệu có thể **không thu hoặc không lưu field** ngay từ đầu.
- [ ] Dùng SQL projection/DTO riêng thay vì serialize toàn entity khi có thể.
- [ ] Không chỉ ẩn field ở frontend hoặc rely vào annotation rời rạc.
- [ ] Nested JSON/GraphQL resolvers có kiểm tra field và resource scope.
- [ ] Dynamic field selection được giới hạn theo contract và policy.
- [ ] Khi không cần dữ liệu gốc, dùng status/operation/aggregate phù hợp thay vì trả field.
- [ ] Masking, redaction, pseudonymization được đánh giá theo khả năng liên kết và mục đích.
- [ ] API errors, headers, pagination, logs/traces không tiết lộ field cấm.
- [ ] Cache, CDN, search, autocomplete, preview tôn trọng quyền và invalidation.
- [ ] Event/queue/DLQ không mang full entity ngoài purpose đã phê duyệt.
- [ ] Export CSV/PDF/XLSX có field allowlist, nhãn dẫn xuất, người nhận và TTL.
- [ ] Data lineage ghi nguồn, phép chọn trường và các đích copy quan trọng.
- [ ] Retention/xóa đối với dữ liệu nguồn, bản dẫn xuất, backup và test đã được xem xét.
- [ ] Có negative tests ngăn lộ field và positive tests bảo đảm chức năng còn dùng được.
- [ ] Có test schema drift: thêm field vào entity không tự mở rộng response.
- [ ] Có quy trình review khi role, policy, purpose, data category hoặc endpoint thay đổi.
- [ ] Khi phát hiện lộ field, đã kiểm tra các bản sao và quyền thực tế thay vì chỉ sửa UI.

## 25. Ghi nhớ

**Chỉ cung cấp field cần dùng** là thực hành tối thiểu hóa truy cập ở độ hạt của từng thuộc tính. Nó trả lời: **người này đang làm công việc gì, được phép thao tác với bản ghi nào, và cần nhận đúng những trường nào để hoàn thành công việc đó?** Tập field đúng phải được xác định từ purpose, role/assignment, nhãn dữ liệu và hành động; backend thực thi trước khi dữ liệu rời phạm vi tin cậy.

Trong `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION`, hãy kết hợp **inventory và classification → purpose–field contract → row scope + field allowlist → DTO/SQL projection → masking/aggregation khi cần → kiểm soát API, export, event, cache và log → retention/xóa, bản sao và kiểm thử**. Thành công là **đủ thông tin cho nhiệm vụ được phép nhưng không tạo thêm cơ hội tiếp cận dữ liệu ngoài mục đích**.

**Tài liệu tham khảo định hướng:** OWASP API Security Top 10 (đặc biệt rủi ro Broken Object Level Authorization và Broken Object Property Level Authorization); OWASP Authorization Cheat Sheet, REST Security Cheat Sheet và Logging Cheat Sheet; NIST SP 800-53 về least privilege và access control; NIST Privacy Framework về data minimization; tài liệu chính thức Spring Security, Spring Data JPA và nền tảng GraphQL/DB đang dùng để kiểm chứng semantics authorization và projection. Các code, ma trận và schema trong bài dùng cho học tập, không thay thế chính sách, thiết kế bảo mật hay nghĩa vụ áp dụng của hệ thống thực tế.

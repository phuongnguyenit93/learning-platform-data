# Transaction context: ngữ cảnh giao dịch trong phân quyền theo ngữ cảnh

## Mục tiêu học tập

Trong một hệ thống phân quyền dựa trên thuộc tính (**ABAC — Attribute-Based Access Control**), chỉ biết người dùng có role `teacher`, `editor` hay `tenant_admin` chưa đủ để cho phép mọi thao tác tương ứng. Quyết định còn phụ thuộc vào **giao dịch cụ thể đang được yêu cầu**: thao tác gì, trên bản ghi nào, nhằm mục đích nào, tác động ra sao, ở giai đoạn nghiệp vụ nào, có phê duyệt hợp lệ chưa, và thông tin đó có còn đúng khi hệ thống thực thi hay không.

**Transaction context** là tập thông tin về **một thao tác nghiệp vụ cụ thể và trạng thái xử lý của nó** được sử dụng để đánh giá và thực thi authorization. Nó bổ sung cho danh tính/role của chủ thể và thuộc tính của tài nguyên, giúp hệ thống quyết định theo thực tế thay vì cấp quyền tĩnh quá rộng.

Trong module `SECURITY_AUTHORIZATION_FUNDAMENTALS`, bài học này nối **subject–action–resource–context**, RBAC, ABAC, quyền theo đối tượng và tenant, thực thi ở server, quản lý chính sách, kiểm toán và kiểm thử lỗi truy cập. Ví dụ chính là **điều chỉnh điểm đã chốt** trong nền tảng học tập nhiều tenant: thao tác có hậu quả lớn nên cần kiểm tra cả giao dịch, phê duyệt và trạng thái tại thời điểm ghi.

Sau bài này, bạn có thể:

1. Giải thích transaction context và phân biệt với **request context**, **resource attributes**, **database transaction** và **business workflow**.
2. Nhận diện những thuộc tính giao dịch cần xét: loại giao dịch, đối tượng đích, giá trị đề xuất, mức tác động, mục đích, trạng thái, thời hạn, nguồn yêu cầu, phê duyệt và phiên bản.
3. Thiết kế quy tắc ABAC kết hợp role, tenant, chủ sở hữu, trạng thái resource, transaction context và **phân tách nhiệm vụ**.
4. Lấy và xác minh context từ nguồn đáng tin, không dùng claim do client tự gửi làm bằng chứng cấp quyền.
5. Giữ quyết định có hiệu lực đến lúc thực thi bằng transaction guard, kiểm tra đồng thời, idempotency và cơ chế **fail closed**.
6. Kiểm thử việc thay tham số giao dịch, dùng phê duyệt của giao dịch khác, chạy job trễ, truy cập chéo tenant hoặc thay đổi trạng thái sau bước kiểm tra.

## 1. Transaction context là gì?

Có thể mô hình hóa một yêu cầu:

```text
authorize(subject, action, resource, context) -> Permit | Deny

subject  : ai yêu cầu, vai trò và membership hợp lệ
action   : hành động nghiệp vụ đang cần thực hiện
resource : đối tượng cụ thể bị tác động
context  : những điều kiện bổ sung để quyết định
```

**Transaction context** là phần ngữ cảnh mô tả **lần thực hiện action này**, có thể gồm thông tin đề xuất thay đổi, giá trị liên quan, số bước đã hoàn thành và những bảo đảm đang có hiệu lực. Các giá trị transaction context không thay thế subject hay resource; chúng giúp policy quyết định chính xác hơn.

Ví dụ một giảng viên An đã được gán role `teacher` tại tenant A, và có quyền chấm bài cho khóa học `course-42`. Hai yêu cầu có cùng subject, action cấp cao và tài nguyên nhưng có thể cần kết quả khác nhau:

| Trường hợp | Transaction context | Kết quả minh họa |
| --- | --- | --- |
| Nhập điểm trong kỳ chấm còn mở | Bài chưa chốt, được phân công, thao tác chấm thông thường | Có thể `Permit` |
| Sửa điểm **sau khi đã chốt** | Điểm đã công bố, không có phê duyệt thay đổi | `Deny` |
| Sửa điểm đã chốt có đề xuất được phê duyệt | Đúng người đề xuất, người duyệt độc lập, approval chưa hết hạn và khớp giá trị điểm | Có thể `Permit` |
| Cố dùng approval cho điểm 8,5 để sửa thành 10 | Giá trị đề xuất không khớp approval | `Deny` |
| Approval đúng nhưng khóa học thuộc tenant khác | Không khớp tenant/resource | `Deny` |
| Approval đã bị thu hồi khi hệ thống chuẩn bị ghi | Transaction context không còn hiệu lực | Không được commit theo chính sách |

Những quy tắc trên là **ví dụ nghiệp vụ để học phân quyền**, không phải quy định chung cho tất cả trường học. Một sản phẩm có thể có chính sách sửa điểm khác, nhưng điều kiện nào được chọn cũng cần được viết rõ và thực thi đáng tin cậy.

## 2. Phân biệt ba nghĩa dễ nhầm của “transaction”

| Thuật ngữ | Ý nghĩa | Vai trò trong authorization |
| --- | --- | --- |
| **Business transaction** | Một việc nghiệp vụ hoàn chỉnh, ví dụ duyệt hoàn tiền hoặc điều chỉnh điểm | Xác định action, dữ liệu ảnh hưởng, người thực hiện, người phê duyệt, hậu quả |
| **Transaction context** | Thuộc tính của *lần thực hiện* business transaction | Là đầu vào ABAC: trạng thái, giá trị, lý do, thời hạn, approval, phiên bản |
| **Database transaction** | Cơ chế lưu trữ nhóm thao tác đọc/ghi có tính nhất quán/atomicity theo DB | Giúp bảo đảm điều kiện quyền vẫn đúng ở lúc commit; không tự định nghĩa người nào có quyền |

Một database transaction có thể commit rất chính xác về mặt ACID nhưng vẫn **trái quyền** nếu ứng dụng cho phép người không đúng role thay điểm. Ngược lại, PDP có thể trả `Permit` đúng tại thời điểm kiểm tra nhưng thao tác ghi sau đó **không còn hợp lệ** vì approval hoặc role bị thu hồi.

Do đó cần cả hai:

1. **ABAC/PDP:** xác định giao dịch có được phép theo chính sách hay không.
2. **PEP và transaction guard:** bảo đảm chỉ những thay đổi đã được cho phép mới thực sự được ghi và phát sinh side effect.

### Transaction context khác request context

Request context thường chứa thông tin xử lý kỹ thuật như trace ID, HTTP method, route, session hoặc IP. Transaction context tập trung vào **ý nghĩa và trạng thái của việc nghiệp vụ**, chẳng hạn `gradeCorrectionId`, giá trị điểm mới, approval và hạn áp dụng. Chúng có thể nằm chung trong một object ở code nhưng **không cùng nguồn tin cậy và không cùng ý nghĩa**.

Ví dụ một header `X-Request-Id` giúp truy vết; nó **không** tự chứng minh giáo viên được sửa điểm. Một `approvalId` trong body là **tham chiếu** đến phê duyệt; bản thân chuỗi ID không chứng minh phê duyệt đó hợp lệ.

## 3. Thành phần nào nên thuộc transaction context?

Mọi thuộc tính đều phải có **ý nghĩa và nguồn tin cậy**. Không cần nhồi mọi dữ kiện vào mọi quyết định.

| Nhóm thuộc tính | Ví dụ | Tại sao ảnh hưởng quyền? |
| --- | --- | --- |
| **Operation type** | `grade:correct_finalized`, `report:export`, `course:publish` | Các thao tác có độ nhạy và quy trình khác nhau |
| **Target binding** | `enrollmentId`, `courseId`, `tenantId`, phiên bản | Tránh dùng approval hoặc quyền của đối tượng này cho đối tượng khác |
| **Proposed change** | Điểm cũ/điểm mới, trường bị đổi, số hàng được xuất | Đánh giá mức độ tác động và bảo đảm khớp điều đã phê duyệt |
| **Workflow state** | `draft`, `submitted`, `approved`, `executed`, `revoked` | Chỉ cho hành động ở giai đoạn hợp lệ |
| **Approval evidence** | Phê duyệt độc lập, người duyệt, phạm vi, thời hạn | Không cho tự phê duyệt hoặc dùng lại sự chấp thuận sai mục đích |
| **Time** | Thời gian server, hạn nộp, hạn sửa điểm, TTL phê duyệt | Quyền có thể chỉ hợp lệ trong một cửa sổ thời gian |
| **Purpose/justification** | Lý do yêu cầu, mã ticket, mã case | Hỗ trợ quy trình kiểm soát và audit; cần kiểm chứng khi là điều kiện |
| **Channel & assurance** | Session đã MFA gần đây, nguồn giao dịch, workload identity | Có thể tăng yêu cầu xác thực ở hành động nhạy cảm |
| **Risk/impact** | Số đối tượng, dữ liệu nhạy cảm, mức thay đổi | Đưa ra điều kiện phê duyệt hoặc phạm vi hành động |
| **Execution state** | Idempotency key, attempt, version, trạng thái đã commit | Ngăn lặp thao tác và dùng quyết định không còn phù hợp |

**Thuộc tính dùng để quyết định và metadata phục vụ vận hành có thể khác nhau.** Ví dụ trace ID thường dùng để liên kết log, không nên cho phép quyền dựa trên việc trace ID có tồn tại. Idempotency key giúp xử lý retry, nhưng **không phải bằng chứng cấp quyền**.

## 4. Tại sao role và resource thôi chưa đủ?

Giả sử một giảng viên có action `grade:correct_finalized` theo role trong tenant A. Quyền đó có thể cần điều kiện bổ sung:

```text
Permit nếu:
  actor là teacher được phân công ở course
  AND enrollment thuộc tenant của actor
  AND điểm hiện ở trạng thái finalized
  AND correction request hợp lệ, chưa bị thực thi
  AND nội dung sửa đúng với đề xuất đã được phê duyệt
  AND người duyệt có thẩm quyền, độc lập với người đề xuất
  AND approval đang approved, chưa thu hồi, chưa hết hạn
  AND resource version chưa thay đổi ngoài phạm vi cho phép
Ngược lại: Deny hoặc lỗi an toàn
```

Một role chỉ trả lời câu hỏi **ai có thể tham gia loại nghiệp vụ này**. Transaction context trả lời **lần thực hiện hiện tại đã đáp ứng điều kiện đặc biệt chưa**.

### Ví dụ khác: hoàn tiền học phí

Một nhân viên có thể có action `refund:request` nhưng giá trị hoàn tiền, tài khoản nhận, người phê duyệt và trạng thái khoản thanh toán thay đổi theo từng giao dịch. Một policy minh họa:

| Giao dịch | Context | Yêu cầu có thể khác nhau |
| --- | --- | --- |
| Hoàn khoản nhỏ theo quy trình chuẩn | Khoản thanh toán thuộc tenant, không hoàn quá số tiền còn hợp lệ | Người phụ trách có quyền xử lý theo giới hạn |
| Hoàn giá trị cao | `amountMinorUnits` lớn hơn ngưỡng nội bộ đã quy định | Cần phê duyệt hoặc MFA/role mạnh hơn |
| Thay tài khoản nhận | Thay đối tượng thụ hưởng | Cần action riêng, không gộp vào “sửa ghi chú” |
| Hoàn lần thứ hai | Giao dịch gốc đã được hoàn một phần/toàn bộ | Phải kiểm tra số dư và trạng thái trong transaction |

Ngưỡng nào được dùng phụ thuộc chính sách sản phẩm. Nếu lưu tiền, nên dùng **đơn vị nguyên nhỏ nhất hoặc decimal chính xác**, kiểm soát đơn vị tiền và tỷ giá từ nguồn tin cậy; không so sánh số thập phân client tự gửi mà không chuẩn hóa rồi dùng để cấp quyền.

## 5. Quyết định dựa vào transaction context phải gắn đúng đối tượng

Một approval có thể hợp lệ về chữ ký nhưng vẫn **không có giá trị cho giao dịch đang xét**.

Ví dụ hệ thống có:

```text
Approval A-77:
  proposalId: correction-77
  tenantId: tenant-A
  enrollmentId: enrollment-42
  approvedGrade: 8.5
  baseVersion: 14
  requesterId: teacher-17
  approverId: academic-manager-9
  status: approved
  expiresAt: 2026-12-02T00:00:00Z
```

Kẻ tấn công không được dùng `A-77` cho:

- `enrollment-43` hoặc tài nguyên thuộc tenant B;
- điểm mới `10` thay vì `8.5`;
- một đề xuất khác có `proposalId` khác;
- bản ghi `enrollment-42` đã đổi dữ liệu từ version 14 sang version 15 mà chính sách yêu cầu duyệt lại;
- giao dịch đã thực hiện xong hoặc approval đã hết hạn/thu hồi.

**Binding là điều kiện cốt lõi.** Chỉ kiểm tra `approval.status == approved` mà không gắn approval với actor, action, đối tượng, nội dung thay đổi và phiên bản là lỗi phân quyền.

### “Có lý do” khác “lý do được xác minh”

Người đề xuất có thể nhập `reason="Phát hiện nhập nhầm điểm"`. Server có thể kiểm tra lý do đủ định dạng, không rỗng và ghi vào audit. Nhưng **một chuỗi lý do do client viết không chứng minh sự kiện đó thực sự xảy ra**.

Nếu policy yêu cầu xác nhận lý do chính đáng, cần trạng thái review từ người có thẩm quyền, ticket/case đã xác minh hoặc một quy trình nghiệp vụ tin cậy. Không viết `if (req.body.reason) return Permit` cho action đặc quyền cao.

## 6. Transaction context khác nhau theo giai đoạn workflow

Cùng một đề xuất có thể đi qua nhiều giai đoạn; mỗi bước cần action và điều kiện riêng.

```mermaid
flowchart TD
    A[Người đề xuất tạo correction] --> B[Submitted]
    B --> C{Người duyệt độc lập có quyền?}
    C -->|Không| R[Rejected / Denied]
    C -->|Có| D[Approved với scope, version, expiry]
    D --> E{Người thực hiện còn quyền và context hợp lệ?}
    E -->|Không| F[Expired / Revoked / Conflict]
    E -->|Có| G[Thực thi với transaction guard]
    G --> H[Applied + ghi audit và outbox]
    H --> I[Không chạy lại thao tác]
```

Các action có thể bao gồm:

| Bước nghiệp vụ | Canonical action | Ngữ cảnh phải kiểm tra |
| --- | --- | --- |
| Tạo đề xuất | `grade:propose_correction` | Actor được phụ trách course, bản ghi đã finalized, lý do hợp lệ |
| Phê duyệt | `grade:approve_correction` | Reviewer có thẩm quyền, **khác người đề xuất**, đề xuất còn submitted |
| Thực thi | `grade:correct_finalized` | Actor được ủy quyền, approval còn hiệu lực, nội dung và version khớp |
| Hủy đề xuất | `grade:cancel_correction` | Người yêu cầu/role được phép, trạng thái cho phép hủy |
| Thu hồi phê duyệt | `grade:revoke_approval` | Reviewer/admin đủ quyền, chưa thực thi theo quy tắc |
| Đọc lịch sử | `grade:read_correction_history` | Quyền đọc dữ liệu nhạy cảm và phạm vi tenant/course |

Không nên chỉ dùng action `grade:update` cho tất cả bước. **Được đề xuất không đồng nghĩa được duyệt; được duyệt không đồng nghĩa được thực thi mọi nội dung.**

### Phân tách nhiệm vụ — Separation of Duties (SoD)

Giả sử policy yêu cầu người duyệt độc lập:

```text
approverId != requesterId
AND approver đã được cấp grade:approve_correction
AND approval gắn với proposal/resource/tenant/value/version
```

Kiểm tra `approverId != requesterId` chỉ có ý nghĩa nếu **ID của hai người đã được xác thực**; không tin `approverId` do người đề xuất tự gửi. Người duyệt phải được xác minh role/thẩm quyền **lúc thực hiện hành động phê duyệt**. Tùy mức rủi ro, chính sách có thể yêu cầu quyền của reviewer vẫn có hiệu lực ở lúc sử dụng approval.

Role senior trong RBAC hierarchy cũng không được tự động bỏ qua quy tắc SoD. Một người có cả hai role vẫn không được tự phê duyệt đề xuất của mình khi policy cấm.

## 7. Transaction context được thu thập từ đâu?

Một transaction context hữu ích cần tách **dữ liệu đề nghị** khỏi **sự thật được xác minh**.

| Thuộc tính | Client có thể cung cấp? | Nguồn đáng tin để quyết định |
| --- | --- | --- |
| `enrollmentId`, `proposalId` | Có, như định danh tham chiếu | Backend xác minh đối tượng và quan hệ |
| Điểm mới `proposedGrade` | Có, như giá trị **đề xuất** | Validation runtime và đối chiếu approval có thẩm quyền |
| Lý do sửa `reason` | Có, như tuyên bố của người yêu cầu | Review/ticket nếu policy yêu cầu xác minh |
| `actorId`, role, membership | Không được tự chứng nhận | Session đã xác thực và IAM/membership |
| Tenant của enrollment | Không được tự chứng nhận | Resource repository/source-of-truth |
| Điểm cũ, trạng thái, version | Không được tự chứng nhận | Bản ghi hiện hành ở backend |
| `approval.status`, người duyệt | Client chỉ nêu approval ID | Approval service/workflow có thẩm quyền |
| Thời điểm và hạn hiệu lực | Client có thể gửi để hiển thị | Đồng hồ server, expiry được lưu tin cậy |
| Trạng thái MFA | Không được tự chứng nhận | Authentication/session service đã kiểm tra |
| Mức rủi ro | Client không quyết định | Risk engine hoặc quy tắc backend được quản trị |
| Policy version | Không do client tùy chọn | PAP/PDP đang có hiệu lực |
| Trace/correlation ID | Có thể từ client nhưng cần chuẩn hóa | Chỉ phục vụ truy vết, không chứng minh quyền |

### Trust boundary: đừng để payload “đầu độc” ngữ cảnh

Request nguy hiểm:

```http
POST /api/grade-corrections/correction-77/apply
Content-Type: application/json

{
  "enrollmentId": "enrollment-42",
  "proposedGrade": 10,
  "tenantId": "tenant-A",
  "approverId": "academic-manager-9",
  "approved": true,
  "mfaVerified": true
}
```

Các trường `approved`, `approverId`, `tenantId` và `mfaVerified` trong body **không phải bằng chứng**. Backend chỉ nên lấy input thực sự được phép, chẳng hạn `proposalId` và giá trị dự kiến đã được kiểm tra; sau đó tải approval và enrollment từ nguồn tin cậy.

**Attribute trust** đòi xác định nguồn gốc, thẩm quyền, toàn vẹn, thời điểm hiệu lực, scope và binding. Dữ liệu đã ký hoặc được gửi qua mạng nội bộ vẫn phải có ngữ nghĩa và thẩm quyền phù hợp.

## 8. PEP, PDP, PIP và PAP trong giao dịch nhạy cảm

| Thành phần | Trách nhiệm với transaction context |
| --- | --- |
| **PEP — Policy Enforcement Point** | Xác định canonical action, buộc đi qua quyết định, bảo vệ điểm ghi/tải và áp nghĩa vụ |
| **PDP — Policy Decision Point** | Đánh giá rule trên subject–action–resource–transaction context |
| **PIP — Policy Information Point** | Cung cấp membership, resource state, approval, thời hạn và thuộc tính tin cậy |
| **PAP — Policy Administration Point** | Quản lý rule, ngưỡng, SoD, version và quy trình duyệt policy |

Luồng khái niệm:

```mermaid
sequenceDiagram
    participant U as Giảng viên
    participant P as API / PEP
    participant I as PIP: membership + approval + DB
    participant D as PDP
    participant S as Domain service / DB
    U->>P: Yêu cầu thực thi correction-77
    P->>P: Xác thực và cố định action
    P->>I: Tải enrollment, proposal, approval, role
    I-->>P: Dữ liệu tin cậy có version
    P->>D: subject, action, resource, transaction context
    alt Permit hợp lệ
        D-->>P: Permit + constraints
        P->>S: Commit với guard và idempotency
        S-->>P: Applied hoặc Conflict/Denied
        P-->>U: Kết quả thực thi
    else Deny hoặc thiếu dữ liệu tin cậy
        D-->>P: Deny / Indeterminate
        P-->>U: Từ chối hoặc lỗi an toàn
    end
```

PDP có thể cùng tiến trình với API hoặc là dịch vụ riêng. Điều quan trọng không nằm ở số lượng microservice mà là **các thuộc tính đúng và hiện hành được dùng đúng chỗ**, và **không có đường thực thi bỏ qua PEP**.

## 9. Ví dụ TypeScript: mô hình dữ liệu đã xác minh

Ta dùng một quy tắc minh họa:

- Người thực hiện là `teacher` đang phụ trách course trong đúng tenant.
- Enrollment đã có điểm finalized và vẫn trong cửa sổ điều chỉnh theo policy ví dụ (48 giờ).
- Có đề xuất/phê duyệt được gắn chặt với **người yêu cầu, đúng enrollment, tenant, điểm mới và version gốc**.
- Người duyệt độc lập, approval còn hiệu lực, chưa thu hồi.
- Không cho ghi nếu trạng thái thay đổi trước commit.

### 9.1. Các kiểu

```ts
type VerifiedActor = {
  userId: string;                 // Từ session đã xác thực.
  tenantId: string;               // Membership của tenant này đã xác minh.
  roles: ReadonlySet<"teacher" | "viewer" | "academic_manager">;
  assignedCourseIds: ReadonlySet<string>;
};

type Enrollment = {
  id: string;
  tenantId: string;
  courseId: string;
  studentId: string;
  grade: number;
  gradeState: "draft" | "finalized";
  finalizedAtMs: number;
  version: number;
};

type CorrectionApproval = {
  id: string;
  proposalId: string;
  enrollmentId: string;
  tenantId: string;
  requesterId: string;
  approverId: string;
  proposedGrade: number;
  baseEnrollmentVersion: number;
  status: "submitted" | "approved" | "revoked" | "applied";
  expiresAtMs: number;
  revision: number;
};

type VerifiedCorrectionContext = {
  kind: "grade:correct_finalized";
  tenantId: string;
  proposalId: string;
  proposedGrade: number;
  validatedReasonPresent: boolean;
  evaluatedAtMs: number;         // Server clock.
  approval: CorrectionApproval;   // Backend đã xác minh source và binding.
};

type Decision =
  | { effect: "Permit" }
  | { effect: "Deny"; reason: string };
```

Ở đây `VerifiedCorrectionContext` là **type/hợp đồng**. Tên kiểu không bảo đảm trust; chỉ tầng xác thực, các repository và resolver có kiểm chứng mới được phép tạo dữ liệu có ý nghĩa này.

### 9.2. Resolver dựng context tin cậy

```ts
// Các repository, context và hàm parse là interface minh họa.
// Input từ client chỉ được xem là đề nghị, không phải bằng chứng.
async function resolveCorrection(
  actor: VerifiedActor,
  proposalId: string,
  proposedGrade: number,
): Promise<{
  enrollment: Enrollment;
  context: VerifiedCorrectionContext;
} | null> {
  const proposal = await correctionRepository.findById(proposalId);
  if (!proposal) return null;

  const enrollment = await enrollmentRepository.findById(
    proposal.enrollmentId,
  );
  if (!enrollment) return null;

  // Binding chống dùng proposal ở tenant hoặc resource khác.
  if (
    proposal.tenantId !== enrollment.tenantId ||
    enrollment.tenantId !== actor.tenantId ||
    proposal.requesterId !== actor.userId
  ) {
    return null;
  }

  // Đề xuất phải bất biến sau khi gửi duyệt; không áp approval
  // cho điểm khác hoặc version tài nguyên đã thay đổi.
  if (
    proposal.proposedGrade !== proposedGrade ||
    proposal.baseEnrollmentVersion !== enrollment.version
  ) {
    return null;
  }

  const approval = await approvalRepository.findByProposalId(proposalId);
  if (!approval) return null;

  // Không chấp nhận approval không thuộc đề xuất/tài nguyên/tenant.
  if (
    approval.proposalId !== proposalId ||
    approval.enrollmentId !== enrollment.id ||
    approval.tenantId !== enrollment.tenantId ||
    approval.requesterId !== proposal.requesterId ||
    approval.proposedGrade !== proposal.proposedGrade ||
    approval.baseEnrollmentVersion !== proposal.baseEnrollmentVersion
  ) {
    return null;
  }

  return {
    enrollment,
    context: {
      kind: "grade:correct_finalized",
      tenantId: enrollment.tenantId,
      proposalId,
      proposedGrade,              // Đã được runtime validation kiểm tra.
      validatedReasonPresent: proposal.reason.trim().length > 0,
      evaluatedAtMs: Date.now(),
      approval,
    },
  };
}
```

Resolver giả định các nguồn backend có **thẩm quyền và bảo vệ dữ liệu ghi**, và `approvalRepository` không trả giá trị do client tự sửa. Nếu có lỗi kết nối, code gọi resolver phải phân biệt lỗi kỹ thuật với “không tìm thấy” để trả lỗi và audit đúng. Đừng bắt exception từ PIP rồi tự tạo approval `approved`.

**Thiết kế an toàn bổ sung:** resolver so khớp điểm/version của proposal với request, enrollment và approval. Hệ thống thực tế phải bảo vệ bản đề xuất khỏi sửa đổi sau khi đã duyệt (immutable proposal hoặc hash nội dung được phê duyệt) và kiểm tra trạng thái vòng đời của proposal. Không nên cho sửa đề xuất sau khi đã approve mà không hủy/duyệt lại.

## 10. PDP: đánh giá role, resource và transaction context

### 10.1. Quy tắc ở mức code

```ts
const CORRECTION_WINDOW_MS = 48 * 60 * 60 * 1000;

function decideCorrection(
  actor: VerifiedActor,
  enrollment: Enrollment,
  ctx: VerifiedCorrectionContext,
): Decision {
  if (actor.tenantId !== enrollment.tenantId ||
      ctx.tenantId !== enrollment.tenantId) {
    return { effect: "Deny", reason: "WRONG_TENANT" };
  }

  if (!actor.roles.has("teacher") ||
      !actor.assignedCourseIds.has(enrollment.courseId)) {
    return { effect: "Deny", reason: "NOT_ASSIGNED_TEACHER" };
  }

  if (enrollment.gradeState !== "finalized") {
    return { effect: "Deny", reason: "INVALID_GRADE_STATE" };
  }

  const elapsedMs = ctx.evaluatedAtMs - enrollment.finalizedAtMs;
  if (elapsedMs < 0 || elapsedMs > CORRECTION_WINDOW_MS) {
    return { effect: "Deny", reason: "CORRECTION_WINDOW_CLOSED" };
  }

  if (!Number.isFinite(ctx.proposedGrade) ||
      ctx.proposedGrade < 0 || ctx.proposedGrade > 10 ||
      !ctx.validatedReasonPresent) {
    return { effect: "Deny", reason: "INVALID_CHANGE" };
  }

  const a = ctx.approval;
  if (a.status !== "approved" ||
      a.tenantId !== enrollment.tenantId ||
      a.enrollmentId !== enrollment.id ||
      a.proposalId !== ctx.proposalId ||
      a.requesterId !== actor.userId ||
      a.approverId === actor.userId ||
      a.proposedGrade !== ctx.proposedGrade ||
      a.baseEnrollmentVersion !== enrollment.version ||
      ctx.evaluatedAtMs >= a.expiresAtMs) {
    return { effect: "Deny", reason: "APPROVAL_NOT_APPLICABLE" };
  }

  return { effect: "Permit" };
}
```

Hàm `decideCorrection` là **PDP minh họa**, không tự tải dữ liệu và không ghi điểm. Các kiểm tra nguồn dữ liệu tin cậy nằm ở resolver và luồng tạo approval. `a.approverId !== actor.userId` chỉ phòng *self-approval* theo ID; hệ thống phải bảo đảm **người phê duyệt được xác thực và có quyền `grade:approve_correction`** khi phát hành approval, không chỉ lưu một chuỗi `approverId` tùy ý.

Giới hạn 48 giờ và thang điểm 0–10 là **quy tắc mẫu** của bài tập, không phải quy định mặc định của ngành giáo dục. Giá trị thời gian, loại dữ liệu điểm và ngoại lệ nghiệp vụ cần lấy từ policy đã được phê duyệt.

### 10.2. Vì sao cần cả approval và version?

Giả sử có approval sửa `enrollment-42` từ 7,5 thành 8,5 khi version đang là 14. Nếu một giáo viên khác đã sửa thành 9 ở version 15, việc áp approval cũ mà không kiểm tra lại có thể **ghi đè quyết định mới**.

Ràng buộc `baseEnrollmentVersion` với version hiện hành giúp yêu cầu phải **được xét lại** khi dữ liệu gốc thay đổi. Tương tự, approval phải gắn với **đúng giá trị điểm mới** để không bị dùng như permission chung “sửa bất cứ điểm nào”.

## 11. PEP: thực thi tại server và guard tại điểm ghi

Handler không được tin cờ `approved` từ request. Nó cố định action `grade:correct_finalized`, lấy actor có membership đúng tenant, dựng context từ backend, gọi PDP và chặn trước khi ghi.

```ts
// Interface req/res, repo, parse và audit là ví dụ.
async function applyGradeCorrection(
  req: RequestContext,
  res: ResponseContext,
) {
  const actor = await principalService.requireVerifiedActor(
    req,
    req.trustedTenantContext.tenantId,
  );
  if (!actor) return res.sendStatus(401);

  const command = parseGradeCorrectionCommand(req.body);
  // Chỉ nhận proposalId và proposedGrade theo schema.
  // Không nhận approved, approverId, tenantId, role từ body.
  if (!command.ok) return res.sendStatus(400);

  let resolved;
  try {
    resolved = await resolveCorrection(
      actor,
      command.value.proposalId,
      command.value.proposedGrade,
    );
  } catch {
    await auditAuthzUnavailable(req, "CONTEXT_SOURCE_UNAVAILABLE");
    return res.sendStatus(503);
  }

  if (!resolved) return res.sendStatus(404);
  const { enrollment, context } = resolved;

  const decision = decideCorrection(actor, enrollment, context);
  if (decision.effect !== "Permit") {
    await auditAuthzDenied(req, "grade:correct_finalized", decision);
    return res.sendStatus(403);
  }

  // Hợp đồng bắt buộc: transaction/guard phải tái xác minh:
  // - actor vẫn có membership, role và course assignment;
  // - proposal + approval vẫn đúng tenant, resource, giá trị,
  //   người duyệt độc lập, expiry và chưa bị revoke/consume;
  // - enrollment chưa đổi version, state, thời hạn sửa;
  // - idempotency và các trạng thái không bị thực thi hai lần.
  const outcome = await gradeRepository.applyCorrectionWithGuards({
    actorId: actor.userId,
    tenantId: actor.tenantId,
    action: "grade:correct_finalized",
    enrollmentId: enrollment.id,
    proposalId: context.proposalId,
    approvalRevision: context.approval.revision,
    expectedEnrollmentVersion: enrollment.version,
    proposedGrade: context.proposedGrade,
    expectedApprovalId: context.approval.id,
  });

  if (outcome === "forbidden") return res.sendStatus(403);
  if (outcome === "conflict") return res.sendStatus(409);
  if (outcome !== "applied") return res.sendStatus(503);

  await auditCorrectionApplied(req, enrollment.id, context.proposalId);
  return res.sendStatus(204);
}
```

**Giới hạn của ví dụ:** các hàm repository, parser, audit và service là interface minh họa. Tên `applyCorrectionWithGuards` và tham số `approvalRevision` **không tự tạo an toàn**. Repository phải hiện thực các kiểm tra này trong transaction hoặc cơ chế tương đương với quy tắc nhất quán đã xác định. Nếu approval được lưu ở một service khác DB, cần thiết kế sự nhất quán xuyên hệ thống (revision/lease/đặt trạng thái “consumed”, hoặc quy trình commit có kiểm soát), không chỉ hi vọng một lần đọc từ xa luôn còn đúng.

Một luồng khác có thể tách hẳn `propose`, `approve` và `apply`; nguyên tắc không đổi: **mọi action nhạy cảm phải được kiểm tra tại đường thực thi của chính nó**.

### Không tin trạng thái từ frontend

Một giao diện có thể hiện “Đã duyệt” và bật nút “Áp dụng”. Điều đó hỗ trợ UX, **không thay thế kiểm tra phía server**. User có thể gửi trực tiếp HTTP request từ script với proposal/approval ID khác hoặc thay `proposedGrade`.

## 12. TOCTOU: transaction context thay đổi giữa check và commit

Ví dụ điều kiện cạnh tranh:

```text
t0: Enrollment version 14, correction approved, teacher còn quyền.
t1: PDP trả Permit cho grade:correct_finalized.
t2: Admin thu hồi teacher hoặc reviewer thu hồi approval.
t3: Một request khác cập nhật enrollment lên version 15.
t4: Request ban đầu cố ghi grade và phát GradeCorrected.
```

Nếu PEP chỉ kiểm tra ở `t1`, quyết định có thể đã lỗi thời ở `t4`. Đây là **time-of-check/time-of-use (TOCTOU)**.

Một phần SQL guard trên resource:

```sql
UPDATE enrollments
SET grade = :approved_grade,
    version = version + 1
WHERE id = :enrollment_id
  AND tenant_id = :trusted_tenant_id
  AND grade_state = 'finalized'
  AND version = :approved_base_version;
```

Câu lệnh trên **chưa kiểm tra** approval, role, assignment hoặc thời hạn. Phải bảo đảm những điều kiện này trong cùng cơ chế nhất quán khi ghi. Ví dụ với nguồn dữ liệu cùng database có thể sử dụng transaction có khóa/kiểm soát phiên bản phù hợp và ràng buộc record approval; với nhiều nguồn khác nhau cần hợp đồng hiệu lực rõ ràng.

### Ba điều kiện quan trọng ở lúc commit

1. **Authorization vẫn hợp lệ:** actor, role, tenant, approval và dữ liệu điều kiện chưa bị thu hồi/đổi theo quy tắc hiệu lực.
2. **Business invariant vẫn hợp lệ:** tài nguyên đúng trạng thái, số tiền/điểm đúng phạm vi, không dùng approval hai lần.
3. **Operation atomic/observable:** điểm và trạng thái proposal/approval được ghi nhất quán; event và audit về thành công không được phát nếu transaction không commit.

Một `Permit` không phải cam kết rằng request chắc chắn thành công. Giao dịch có thể thất bại vì optimistic locking, approval bị thu hồi hoặc điều kiện business đổi; audit cần ghi **Permit + Conflict/Denied**, không ghi nhầm thành Applied.

## 13. Idempotency, retry và chống thực thi trùng

Một giao dịch nghiệp vụ nhạy cảm dễ bị lặp do timeout, client retry, queue redelivery hoặc mạng không trả kịp response. **Idempotency** giúp một lần thao tác nghiệp vụ không bị thực thi hai lần ngoài ý muốn.

### Dùng idempotency key đúng cách

Ví dụ:

```text
idempotencyKey = "correction-77:apply"
binding:
  actorId = teacher-17
  tenantId = tenant-A
  action = grade:correct_finalized
  proposalId = correction-77
  approvedInputDigest = hash(grade + resource + proposal version)
```

Backend lưu kết quả/transaction ID theo khóa và binding tương ứng. Nếu cùng khóa được gửi lại với **payload khác**, phải từ chối như xung đột hoặc theo hợp đồng, không coi đó là một lần áp dụng mới được phép.

Lưu ý:

- **Idempotency không chứng minh authorization.** Người không được phép không thể dùng idempotency key của người khác để hưởng quyền.
- Với retry sau khi quyền đã thu hồi, không chạy lại thao tác; nếu chỉ đọc trạng thái trước đó, phản hồi cũng phải tuân theo quyền xem thông tin giao dịch.
- Với worker, redelivery sau khi commit không được phát thêm event/điều chỉnh điểm lần hai.
- Nếu policy yêu cầu approval chỉ sử dụng một lần, trạng thái `applied/consumed` phải được cập nhật một cách nguyên tử với kết quả phù hợp.

Một hệ thống có thể chọn “trả lại kết quả đã commit” cho retry hợp lệ, nhưng **không được coi retry là một lần thực thi mới bỏ qua PEP**.

## 14. Multi-tenant, nhiều đối tượng và bulk transaction

Một transaction context có thể chứa **nhiều tài nguyên**. Ví dụ giảng viên thực hiện `grade:bulk_finalize` trên 30 enrollment thuộc khóa học. Không thể chỉ kiểm tra role với khóa học đầu tiên và giả định tất cả hàng đều hợp lệ.

### Với batch/bulk

| Vấn đề | Điều kiện cần |
| --- | --- |
| Một enrollment thuộc tenant B | Không được ghi dưới quyền của tenant A |
| Một enrollment đã khóa, một enrollment còn draft | Chính sách áp từng đối tượng, trừ khi có quyền bulk đặc biệt rõ ràng |
| Người dùng không phụ trách một course trong batch | Không được chuyển quyền từ course khác sang |
| Dữ liệu trường `gradePublished` có thể thay đổi | Phải xét action riêng hoặc điều kiện của batch được cấp |
| Một phần batch thất bại | Hợp đồng all-or-nothing hoặc per-item outcomes phải được định nghĩa |
| Bulk cập nhật có thể phát nhiều event | Audit/event theo từng đối tượng hoặc transaction tổng với scope rõ |

Đối với thao tác all-or-nothing, chỉ commit khi **mọi điều kiện** cần thiết đều hợp lệ. Với per-item outcomes, mỗi mục phải được kiểm tra độc lập và tránh tiết lộ sự tồn tại tài nguyên ngoài quyền trong phản hồi.

### Tenant context phải nhất quán xuyên suốt

```text
subject tenant: A
resource tenant: B
approval tenant: A
job payload tenant: A
```

Dù approval và job đều ghi tenant A, resource thực tế thuộc B. **Không được chọn A vì có nhiều nguồn cùng nói A**. Resource tenant authoritative và membership/approval scope phải khớp, nếu không thao tác bị từ chối.

Khi tạo tài nguyên mới, target có thể là **virtual resource/collection** thay vì bản ghi đã tồn tại; quyền tạo phải được xác định trên parent/tenant đáng tin và các giá trị owner/tenant mới phải được server gán hoặc xác minh.

## 15. Transaction context trong worker và service nội bộ

Tác vụ nền có thể thực thi **lâu sau khi request ban đầu được cho phép**:

```text
09:00: An yêu cầu xuất báo cáo tenant A, policy Permit.
09:05: Role của An bị thu hồi.
09:10: Worker bắt đầu truy vấn bằng service account.
```

Nếu worker chỉ đọc `isAuthorized=true` từ queue rồi xuất toàn bộ dữ liệu, service có quyền mạnh trở thành **confused deputy**.

Cần quy định một trong các mô hình:

1. **Đánh giá lại khi worker chạy:** xác minh actor, action, dataset, tenant, field list và trạng thái quyền hiện hành.
2. **Ủy nhiệm/capability giới hạn:** có nguồn phát hành hợp lệ, ràng buộc actor/action/resource/tenant/payload, TTL và quy tắc thu hồi rõ ràng.
3. **Hủy task khi quyền thay đổi:** nếu tác vụ nhạy cảm không được chạy sau thời điểm thu hồi, worker phải dừng hoặc chuyển vào luồng điều tra.
4. **Đánh giá lại tại bước download:** file tạo ra là resource riêng; quyền `report:download` không tự phát sinh từ `report:export`.

Transaction context của worker cần liên kết đến **proposal/transaction ID, actor đã ủy nhiệm, tenant, dữ liệu được duyệt và thời điểm**. Không chỉ tin role/service credential rộng hoặc một boolean trong message.

### Ủy nhiệm khác “chạy như admin”

Service có thể cần quyền database để hoàn thành tác vụ, nhưng quyền hạ tầng đó không được sử dụng để vượt ranh giới nghiệp vụ của người yêu cầu. Worker phải giữ **nguồn ủy nhiệm** và enforce phạm vi chính xác khi truy vấn và tạo kết quả.

## 16. Risk context và step-up: điều kiện bổ sung, không phải đường vòng

Một số giao dịch có mức rủi ro khác nhau tùy thời điểm, thiết bị, kênh hoặc phạm vi tác động. Policy có thể yêu cầu:

- **MFA/step-up gần đây** khi xuất dữ liệu nhạy cảm hoặc sửa nhiều kết quả cùng lúc.
- **Phê duyệt bổ sung** khi giá trị hoặc phạm vi giao dịch vượt ngưỡng nội bộ.
- **Chặn hoặc điều tra** khi risk engine phát hiện dấu hiệu bất thường.
- **Hạn chế kênh** hoặc yêu cầu thiết bị đã được quản lý cho một action đặc biệt.
- **Giới hạn tần suất** khi số lần thao tác vượt mức cho phép.

Các tín hiệu này cũng cần **attribute trust**:

| Tín hiệu | Nguồn nên dùng | Không nên tin |
| --- | --- | --- |
| MFA gần đây | Session/IdP xác minh, kèm thời điểm hoàn tất | `mfaVerified=true` do client gửi |
| Device posture | Hệ thống quản lý/attestation có thẩm quyền | User-Agent hoặc tên thiết bị |
| IP nguồn | Trusted proxy chain/connection context được chuẩn hóa | Header forwarded tùy ý |
| Risk score | Service đánh giá rủi ro có hợp đồng/version | `risk=low` do client gửi |
| Mức độ tác động | Thống kê/giá trị backend chuẩn hóa theo transaction | Chỉ dựa vào số record do body tự khai |

**Risk thấp không tạo permission mới.** Người không có quyền `report:export` vẫn bị từ chối dù thiết bị đáng tin và MFA vừa hoàn thành. Step-up là điều kiện tăng bảo đảm của một hành động đã được phân quyền, **không phải thay thế RBAC/ABAC/object/tenant check**.

Các tín hiệu rủi ro không hoàn hảo; chính sách cần biết cách xử lý khi signal không khả dụng, stale hoặc không đủ độ tin cậy, tránh tự suy thành “low risk” rồi mở quyền.

## 17. Fail closed, dữ liệu thiếu và lỗi ngữ cảnh

Policy theo giao dịch thường phụ thuộc nhiều nguồn. Sự cố dễ gặp:

| Tình trạng | Kết quả có thể xác định | Hành vi an toàn |
| --- | --- | --- |
| Actor không có role cần thiết | `Deny` rõ ràng | Không thực hiện |
| Approval thuộc giao dịch khác | `Deny` | Không dùng approval sai binding |
| Approval đã hết hạn/thu hồi | `Deny` | Không thực hiện |
| Không tải được approval do timeout | Không thể kết luận | Dừng, phản hồi lỗi dịch vụ phù hợp |
| Không tải được status/version resource | Thiếu dữ liệu thiết yếu | Không đoán trạng thái có lợi |
| Risk/MFA signal bắt buộc không khả dụng | Không chứng minh được điều kiện | Không bỏ qua yêu cầu |
| Policy engine `NotApplicable` hoặc `Indeterminate` | Không có Permit hợp lệ | Không tự chuyển thành Allow |
| Guard/transaction ghi thất bại | Permit trước đó không còn đủ | Không commit hoặc phát event thành công |

Ví dụ sai:

```ts
// Sai: lỗi PIP tự biến thành approval hợp lệ.
const approval = await loadApproval(id)
  .catch(() => ({ status: "approved" }));

// Sai: chỉ chặn chính xác Deny; undefined thành Allow.
if (decision?.effect !== "Deny") {
  await applySensitiveTransaction();
}

// Sai: tin kết quả từ client thay vì workflow.
const isApproved = req.body.approved === true;
```

Khi không thể đánh giá context, phản hồi có thể là `503`; khi đã đánh giá và thiếu quyền, có thể là `403`; khi cần che giấu tài nguyên khác tenant có thể là `404`. **Fail closed nói về không thực thi thao tác trái quyền**, không buộc mọi lỗi cùng mã HTTP.

## 18. Audit: tách quyết định khỏi giao dịch thực sự

Một audit record tốt phải liên kết **giao dịch nghiệp vụ, nguồn thông tin phân quyền, kết quả PDP và kết quả commit**.

```json
{
  "timestamp": "2026-11-28T09:30:00Z",
  "actorId": "teacher-17",
  "tenantId": "tenant-A",
  "action": "grade:correct_finalized",
  "resourceType": "enrollment",
  "resourceId": "enrollment-42",
  "transactionId": "correction-77",
  "approvalId": "approval-77",
  "approvalRevision": 4,
  "resourceVersion": 14,
  "policyVersion": "grade-correction-v3",
  "authorizationDecision": "Permit",
  "executionOutcome": "Conflict",
  "reasonCode": "APPROVAL_REVOKED",
  "traceId": "req-abc123"
}
```

Đây là ví dụ, không phải schema chuẩn. Nếu PDP cho phép nhưng transaction phát hiện approval đã bị thu hồi trước khi ghi, phải ghi **Permit + Conflict/Denied**, không ghi “đã sửa điểm”.

Nên ghi nhận:

- Actor và người phê duyệt theo định danh đáng tin.
- Canonical action và **đối tượng/tenant**.
- Transaction/proposal/approval ID, version và trạng thái quan trọng.
- Policy version, decision, reason code và kết quả thực thi.
- Idempotency/retry metadata khi cần, nhưng không ghi secret.
- Trace/correlation giúp liên hệ API, worker, database và outbox.

**Không tự động log điểm số cũ/mới, thông tin cá nhân, access token, secret hay toàn bộ payload** vào log thông thường. Nếu cần lưu bằng chứng thay đổi điểm, dùng kho audit có kiểm soát truy cập, toàn vẹn và retention phù hợp. Nếu audit bắt buộc là một **obligation** của policy, phải bảo đảm cơ chế ghi bền vững trước khi công bố thành công (ví dụ transaction/outbox) hoặc dừng theo chính sách.

## 19. Các lỗi thường gặp với transaction context

### 19.1. Chỉ kiểm tra role, bỏ qua điều kiện của giao dịch

Teacher có quyền `grade:correct_finalized` nên API cho sửa mọi điểm đã khóa, không cần phê duyệt. **Khắc phục:** kiểm tra workflow, approval, nội dung thay đổi, tenant, trạng thái và thời hạn.

### 19.2. Tin `approved=true` từ body hoặc queue

Client/job có thể tự khai phê duyệt. **Khắc phục:** tải approval từ workflow source có thẩm quyền và xác minh binding.

### 19.3. Approval chỉ gắn ID tài nguyên mà không gắn giá trị đề xuất

Approval cho sửa 8,5 bị dùng để ghi 10. **Khắc phục:** bind approval với proposal, giá trị/field được đổi, version và actor/action theo chính sách.

### 19.4. Người đề xuất tự duyệt

API chỉ kiểm tra `approverId` có mặt, không xác thực người duyệt hoặc so sánh với requester. **Khắc phục:** kiểm tra SoD ở action phê duyệt và khi sử dụng evidence.

### 19.5. Dùng role của tenant A tại tenant B

Actor có membership teacher của A, nhưng correction thuộc B. **Khắc phục:** đối chiếu actor, resource, proposal và approval trên đúng tenant.

### 19.6. Phân loại “giao dịch nhỏ” theo số do client gửi

Client khai `amount=0` để qua ngưỡng nhưng DB thực tế cần hoàn số khác. **Khắc phục:** chuẩn hóa và tính giá trị ảnh hưởng từ dữ liệu nghiệp vụ có thẩm quyền, dùng đơn vị/tiền tệ nhất quán.

### 19.7. Dùng approval đã hết hạn hoặc bị thu hồi

PDP/PEP dùng cache quá cũ. **Khắc phục:** version, TTL, invalidation và guard tại điểm ghi.

### 19.8. Phê duyệt một lần nhưng ghi nhiều lần

Retry hoặc queue redelivery tạo hai giao dịch. **Khắc phục:** idempotency binding và đánh dấu consumed/applied nguyên tử.

### 19.9. PEP chỉ đặt ở bước đầu workflow

API tạo đề xuất kiểm tra quyền, còn API approve/apply không kiểm tra. **Khắc phục:** mỗi action nhạy cảm có PEP riêng, kể cả worker và RPC nội bộ.

### 19.10. Báo thành công trước khi commit hoặc side effect chạy trước quyền

Event được phát trước khi transaction guard nhận ra role đã bị thu hồi. **Khắc phục:** transaction/outbox đáng tin, không công bố Applied khi chưa commit.

### 19.11. Nhầm risk context với permission

MFA/risk score tốt được dùng để bỏ qua thiếu quyền nghiệp vụ. **Khắc phục:** phải có role/action/object/tenant hợp lệ trước, risk chỉ bổ sung điều kiện.

### 19.12. Bỏ qua dữ liệu từ chối của một phần batch

Batch được cấp theo phần tử đầu tiên rồi áp cho tất cả. **Khắc phục:** chính sách per-item hoặc all-or-nothing và kiểm tra phạm vi từng object.

## 20. Ma trận kiểm thử giao dịch có điều kiện

Giả sử chính sách ví dụ phần 9–11, correction `correction-77` thuộc `enrollment-42` ở tenant A.

| Chủ thể | Transaction context | Kỳ vọng |
| --- | --- | --- |
| Teacher A được phân công | Enrollment finalized, approval hợp lệ, đúng điểm/version, trong 48h | Có thể `Permit` |
| Viewer A | Context và approval hợp lệ nhưng thiếu role teacher | `Deny` |
| Teacher A không được phân công | Course khác | `Deny` |
| Teacher A | Enrollment thuộc tenant B | `Deny` |
| Teacher A | Approval dùng cho enrollment khác | `Deny` |
| Teacher A | Approval cho điểm 8,5, request 10 | `Deny` |
| Teacher A | Approval do chính actor tự duyệt | `Deny` |
| Teacher A | Approval đã revoked/expired | `Deny` |
| Teacher A | Enrollment version đã đổi | `Deny`/`Conflict` |
| Teacher A | Cửa sổ 48h đã kết thúc | `Deny` |
| Teacher A | PIP approval timeout | Không thực thi, trả lỗi dịch vụ phù hợp |
| Teacher A | Retry cùng key sau khi applied | Không ghi lần thứ hai |
| Teacher A | Retry cùng key nhưng payload khác | Conflict/reject, không ghi |
| Teacher A | Role bị thu hồi giữa PDP và commit | Guard không commit trái chính sách |
| Admin tenant A | Gửi correction cho tenant B | Không dùng role A tại B |
| Worker service account | Queue `isAuthorized=true` không có ủy nhiệm hợp lệ | Không thay dữ liệu bằng quyền service |

### 20.1. Unit test PDP

```ts
const permit = decideCorrection(validTeacher, finalizedRecord, validCtx);
expect(permit.effect).toBe("Permit");

const changedGrade = {
  ...validCtx,
  proposedGrade: 10,
};
expect(
  decideCorrection(validTeacher, finalizedRecord, changedGrade).effect,
).toBe("Deny");

const selfApproved = {
  ...validCtx,
  approval: { ...validCtx.approval, approverId: validTeacher.userId },
};
expect(
  decideCorrection(validTeacher, finalizedRecord, selfApproved).effect,
).toBe("Deny");

const revoked = {
  ...validCtx,
  approval: { ...validCtx.approval, status: "revoked" as const },
};
expect(
  decideCorrection(validTeacher, finalizedRecord, revoked).effect,
).toBe("Deny");
```

Các biến là **fixture minh họa**; cần xây fixture đủ các thuộc tính tenant, approval, resource, role và timestamp. Test PDP không thay thế test đường tải context và transaction guard.

### 20.2. Integration test có fault injection

```text
Given: Teacher được phân công ở tenant A, correction-77 được duyệt
When:  Teacher gọi POST /grade-corrections/correction-77/apply
Then:  server dùng action grade:correct_finalized
And:   chỉ đúng enrollment, điểm và trạng thái được phép thay đổi
And:   audit/outbox phản ánh thao tác Applied

Given: correction-77 chỉ được duyệt cho điểm 8.5
When:  client gửi proposedGrade=10 và approved=true
Then:  backend không tin cờ approved trong body
And:   từ chối vì nội dung không khớp approval
And:   enrollment không thay đổi

Given: PDP đã trả Permit ở version 14
When:  approval bị thu hồi trước lúc ghi
Then:  transaction guard từ chối hoặc báo conflict
And:   không có event GradeCorrected

Given: một worker nhận lại message đã xử lý
When:  worker retry với cùng idempotency key và payload
Then:  không áp lại grade, không phát thêm event

Given: PIP approval không phản hồi
When:  API cố thực thi correction
Then:  không tạo approval giả hoặc bỏ qua policy
And:   không ghi, audit ghi lỗi nguồn context
```

**Kiểm thử cần đọc lại database và hệ quả thật**, không chỉ assert mã HTTP. Kiểm tra thêm audit, message queue, file export, lịch sử sửa điểm và response có vô tình lộ bản ghi khác tenant không.

### 20.3. Kiểm thử concurrency và nhiều service

Nên có các bài test cho:

1. Hai request đồng thời dùng cùng approval và version.
2. Người duyệt thu hồi approval đúng lúc người thực hiện đang commit.
3. Role/assignment bị gỡ giữa kiểm tra quyền và thao tác ghi.
4. Một instance dùng policy cũ còn instance khác dùng policy mới.
5. Cache membership/approval stale hoặc bị gắn sai tenant/proposal.
6. Job bị trì hoãn, token hết hạn, worker dùng service credential riêng.
7. Database và approval service không cùng transaction: mô phỏng mất kết nối và quy tắc retry.
8. Thao tác được phép nhưng audit/outbox bắt buộc gặp lỗi.
9. Approval có đúng ID nhưng giá trị/version/actor không khớp.
10. Các endpoint GraphQL, RPC, batch hoặc admin tool thực hiện cùng action phải kiểm tra tương đương.

## 21. Bài tập thực hành

Một nền tảng đào tạo nhiều tenant cung cấp:

- `grade:correct_finalized` để sửa điểm đã chốt.
- `course:publish` để công bố khóa học đã được duyệt.
- `report:export` để tạo file thống kê theo tenant và cột được cấp.
- `membership:assign_role` để tenant admin gán role thấp trong tenant.

Hãy làm:

1. **Phân loại context:** lập bảng subject, action, resource, transaction context và nguồn tin cậy cho cả bốn thao tác.
2. **Định nghĩa giao dịch:** chọn action sửa điểm và viết state machine `submitted → approved → applied`, kèm `rejected/revoked/expired`. Gắn approval với actor, tenant, đối tượng, giá trị và version.
3. **Thiết kế policy RBAC + ABAC:** ai được đề xuất, ai được duyệt, ai được thực thi, yêu cầu SoD và giới hạn thời gian.
4. **Thiết kế PEP:** chọn điểm kiểm tra tại API, domain service, transaction ghi và worker. Làm sao bảo đảm publish/export không bị bỏ quyền do đi qua đường phụ?
5. **Xử lý đồng thời:** mô tả cách chặn khi approval/role bị thu hồi hoặc resource đổi trạng thái sau lúc PDP trả Permit.
6. **Chống replay:** thiết kế idempotency key gắn actor, action, tenant, proposal và payload; mô tả kết quả retry khi đã applied.
7. **Kiểm thử:** lập ít nhất tám ca gồm sai tenant, sai approval, tự duyệt, điểm không khớp, hết hạn, retry, PIP timeout và TOCTOU.
8. **Audit:** đề xuất một log phân biệt authorization decision, transaction outcome, approval version và policy version, không lộ dữ liệu nhạy cảm quá mức.

**Tự đánh giá:** Giảng viên có role teacher và một approval đã được duyệt cho `enrollment-42` từ 7,5 lên 8,5; họ đổi payload thành điểm 10 và API vẫn cho phép vì chỉ kiểm tra `approval.status == approved`. Lỗi là gì? **Approval không được gắn với nội dung và phiên bản giao dịch được phê duyệt**. PEP/PDP phải xác minh đầy đủ binding với actor, action, tenant, resource, giá trị đề xuất, version và thời hạn, và transaction guard phải tái kiểm tra trước commit.

## Ghi nhớ

**Transaction context là những điều kiện của chính lần thực hiện hành động nghiệp vụ**: trạng thái, dữ liệu đề xuất thay đổi, giá trị, approval, người tham gia, phạm vi tenant, thời hạn, risk và version. Nó giúp ABAC quyết định **một người có role hợp lệ có được phép thực hiện giao dịch cụ thể này hay không**, thay vì mở quyền vô điều kiện theo role.

Các thuộc tính phải đến từ **nguồn có thẩm quyền**, khớp đúng subject–action–resource–context và được xác minh tại thời điểm cần thiết. PDP đưa ra quyết định; PEP phải chặn khi không có `Permit` hợp lệ, giới hạn dữ liệu và kiểm tra lại các điều kiện quan trọng tại điểm ghi. **SoD, approval binding, transaction guard, idempotency, fail closed, audit và kiểm thử concurrency** giúp ngăn leo thang quyền, dùng lại phê duyệt, thay đổi ngoài tenant và các thao tác sai quyền khi trạng thái giao dịch thay đổi.

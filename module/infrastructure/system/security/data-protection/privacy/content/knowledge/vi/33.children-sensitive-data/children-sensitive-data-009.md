# Tăng cường quyền truy cập và audit đối với dữ liệu trẻ em và dữ liệu nhạy cảm

Trong một hệ thống giáo dục, y tế, dịch vụ số hoặc chăm sóc khách hàng, dữ liệu của trẻ em có thể được sử dụng bởi nhiều người: chính trẻ, cha mẹ hoặc người đại diện hợp pháp, giáo viên, nhân viên chuyên môn, người quản trị và bên cung cấp dịch vụ. Một tài khoản đăng nhập hợp lệ **không đồng nghĩa** với quyền xem mọi thông tin về mọi trẻ em. Đặc biệt, dữ liệu sức khỏe, vị trí, hoàn cảnh gia đình, thông tin hỗ trợ tâm lý hoặc hồ sơ bảo vệ trẻ em có thể gây tác hại lớn nếu bị xem hoặc chia sẻ sai ngữ cảnh.

**Tăng cường quyền truy cập và audit** là thiết kế hai khả năng phối hợp: (1) **chỉ cho phép thao tác có căn cứ, đúng phạm vi, đúng mục đích, đúng thời điểm**; và (2) **ghi nhận bằng chứng đủ để phát hiện, giải thích, điều tra và xử lý việc truy cập** mà không biến nhật ký thành một bản sao dữ liệu nhạy cảm. Đây là một phần của chương **Trẻ em và dữ liệu nhạy cảm** trong mô-đun **SECURITY_DATA_PROTECTION_PRIVACY**, gắn với Privacy by Design, tối thiểu hóa thu thập, chia sẻ có kiểm soát, minh bạch, lưu giữ, xóa và bảo vệ quyền của chủ thể dữ liệu xuyên suốt vòng đời.

> **Phạm vi pháp lý:** Quyền của trẻ, quyền và trách nhiệm của người đại diện, ngoại lệ bảo vệ trẻ, điều kiện xử lý dữ liệu nhạy cảm và thời hạn lưu giữ phụ thuộc pháp luật áp dụng, bối cảnh và quan hệ thực tế. Không tự suy ra mọi người được gắn nhãn “phụ huynh” đều có quyền xem mọi loại hồ sơ, hoặc mọi yêu cầu xóa đều phải được thực hiện ngay lập tức.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **xác thực danh tính**, **cấp quyền**, **điều kiện xử lý hợp pháp** và **audit**.
2. Thiết kế quyền theo vai trò (RBAC), thuộc tính (ABAC) và quan hệ (ReBAC) cho hồ sơ trẻ em và thuộc tính nhạy cảm.
3. Áp dụng nguyên tắc **least privilege**, **need-to-know**, **default deny**, kiểm tra quyền cấp đối tượng/trường và xác thực tăng cường cho thao tác rủi ro cao.
4. Thiết kế truy cập khẩn cấp (*break-glass*) có thời hạn, giới hạn phạm vi và kiểm tra độc lập.
5. Thiết kế audit event tối thiểu, nguyên vẹn, truy vấn được theo quyền và có thời hạn lưu giữ.
6. Kiểm thử truy cập chéo trẻ em, chéo cơ sở/tenant, quyền đại diện đã hết hạn, chia sẻ cho bên thứ ba và hành vi lạm dụng quyền.

## 2. Vì sao cần kiểm soát mạnh hơn?

Nguy cơ của dữ liệu trẻ em và dữ liệu nhạy cảm thường đến từ **khả năng ghép nhiều mảnh thông tin** và **bất cân xứng quyền lực giữa người truy cập và chủ thể dữ liệu**.

| Ví dụ dữ liệu | Rủi ro nếu truy cập sai | Cần xem xét bổ sung |
|---|---|---|
| Họ tên, ngày sinh, mã học sinh | Nhận diện hoặc liên kết nhiều hồ sơ. | Giảm số định danh xuất hiện trên từng màn hình và log. |
| Thời khóa biểu, lịch đón trả, vị trí | Suy đoán nơi trẻ hiện diện vào thời điểm cụ thể. | Kiểm soát truy cập theo thời gian và vai trò được giao. |
| Hồ sơ sức khỏe hoặc hỗ trợ tâm lý | Lộ thông tin nhạy cảm, kỳ thị, tác động lâu dài. | Cấp quyền theo mục đích chăm sóc và trường dữ liệu. |
| Thông tin gia đình, tranh chấp quyền chăm sóc | Chia sẻ sai người có thể gây nguy hiểm cho trẻ. | Xác minh **quyền đại diện hiện hành** và ngoại lệ bảo vệ an toàn. |
| Ảnh, video, giọng nói và tài liệu | Sao chép, phát tán, nhận dạng ngoài mục đích. | Giới hạn tải xuống, chia sẻ và retention. |
| Hồ sơ kỷ luật, đánh giá hoặc ghi chú nhạy cảm | Tiết lộ thông tin bất lợi, gán nhãn không công bằng. | Phân loại độ nhạy, rà soát người có quyền xem. |
| ID pseudonym và lịch sử truy cập | Nối hành vi để suy luận danh tính. | Giới hạn phạm vi ID, audit và quyền tra cứu ngược. |

**Một API chỉ kiểm tra “đã đăng nhập” có thể để lộ dữ liệu** qua việc đổi `child_id` trong URL. Một người quản trị kỹ thuật có quyền quản lý hệ thống cũng không đương nhiên cần nội dung hồ sơ tâm lý. Một nhân viên được phân công chăm sóc một trẻ trong tháng này có thể không còn quyền truy cập sau khi nhiệm vụ kết thúc.

### 2.1. Bốn lớp câu hỏi phải tách biệt

- **Authentication — xác thực:** Người thực hiện có đúng là chủ thể tài khoản đã đăng nhập? Cần MFA hoặc xác thực lại không?
- **Authorization — cấp quyền:** Người này có được thực hiện hành động *cụ thể* trên bản ghi/trường dữ liệu *cụ thể* trong ngữ cảnh hiện tại không?
- **Lawful/appropriate processing — điều kiện xử lý:** Mục đích, căn cứ pháp lý, thông báo, sự đồng ý hoặc điều kiện đại diện cần thiết đã được xem xét chưa?
- **Auditability — truy vết:** Có thể biết ai/ứng dụng nào đã yêu cầu, hệ thống đã cho phép hay từ chối, dữ liệu thuộc phạm vi nào, và kiểm soát có hoạt động không?

Một dấu tích “đã đồng ý” không tự cấp quyền cho mọi thao tác. Ngược lại, một tài khoản được gán role hợp lệ chưa chứng minh được việc sử dụng dữ liệu cho mục đích mới là phù hợp pháp luật.

## 3. Mô hình tác nhân, tài nguyên, hành động và ngữ cảnh

Thiết kế quyền bắt đầu từ **mô hình rõ ràng**, thay vì rải các câu lệnh `if (role === "admin")` vào nhiều endpoint.

| Thành phần | Ví dụ | Lưu ý |
|---|---|---|
| **Actor (người/ứng dụng truy cập)** | Trẻ, người đại diện, giáo viên, bác sĩ, nhân viên hỗ trợ, service account. | Danh tính phải được xác thực; phân biệt người dùng và quy trình tự động. |
| **Resource (đối tượng)** | Hồ sơ học sinh, bản tư vấn, đơn thuốc, ảnh, lịch trình, báo cáo. | Gắn chủ thể dữ liệu, tenant/cơ sở, mức nhạy cảm và chủ sở hữu. |
| **Action (thao tác)** | `view_summary`, `read_sensitive`, `update`, `export`, `share`, `delete`, `grant_access`. | Quyền đọc không bao hàm quyền export/chia sẻ/sửa/xóa. |
| **Relation (quan hệ)** | Người đại diện đã xác minh, giáo viên đang phụ trách, nhân viên thuộc nhóm chăm sóc. | Phải có nguồn xác minh, hiệu lực và khả năng thu hồi; không tin nhãn do client tự gửi. |
| **Purpose (mục đích)** | Chăm sóc, giảng dạy, bảo vệ an toàn, hỗ trợ tài khoản, tuân thủ. | Mục đích phải có căn cứ và được xác định trước; không dùng `other` vô hạn. |
| **Context (ngữ cảnh)** | Thời điểm, ca trực, MFA, thiết bị quản lý, mức rủi ro, trạng thái khẩn cấp. | Chỉ dùng tín hiệu đáng tin cậy đã được xác minh. |
| **Decision (quyết định)** | Allow, deny, yêu cầu xác thực lại hoặc phê duyệt bổ sung. | **Mặc định từ chối** khi thiếu bằng chứng cần thiết. |

### 3.1. Phân loại tài nguyên tới cấp trường

Một hồ sơ có thể được phân tầng thay vì để tất cả dữ liệu sau một quyền `read_profile`:

| Tầng thông tin | Ví dụ | Cách tổ chức quyền |
|---|---|---|
| **Thông tin điều phối** | Mã hồ sơ, nhóm lớp, trạng thái học vụ chung. | Chỉ những người cần điều phối được xem mức tối thiểu. |
| **Thông tin liên hệ** | Người liên hệ hợp lệ, kênh thông báo. | Chỉ người cần liên lạc cho công việc được phê duyệt. |
| **Thông tin sức khỏe** | Dị ứng, thuốc, chẩn đoán. | Phạm vi chuyên môn; một số thông tin an toàn thiết yếu có thể cần cung cấp giới hạn cho người phụ trách. |
| **Thông tin hỗ trợ chuyên sâu** | Ghi chú tham vấn, hoàn cảnh nhạy cảm. | Nhóm được chỉ định, mục đích cụ thể, có thể yêu cầu phê duyệt hoặc xác thực tăng cường. |
| **Tài liệu được bảo vệ đặc biệt** | Hồ sơ rủi ro an toàn, thông tin bảo vệ trẻ. | Cơ chế kiểm soát chặt và ngoại lệ tiết lộ phụ thuộc trách nhiệm bảo vệ, quy định áp dụng. |

**Ví dụ:** Nhân viên đưa đón chỉ cần danh sách người được phép đón trẻ và xác nhận giao nhận; không cần truy cập toàn bộ hồ sơ sức khỏe hoặc tư vấn tâm lý.

## 4. RBAC, ABAC và ReBAC phối hợp thế nào?

### 4.1. RBAC — kiểm soát theo vai trò

**RBAC** gán quyền cơ bản theo vai trò: giáo viên, nhân viên y tế, quản lý cơ sở, nhân viên bảo mật.

Ưu điểm: dễ giải thích, dễ quản trị nhóm. Giới hạn: role `teacher` không trả lời **giáo viên của lớp nào** hay **có được đọc hồ sơ chuyên sâu hay không**.

### 4.2. ABAC — kiểm soát theo thuộc tính

**ABAC** bổ sung điều kiện như cơ sở, phân loại dữ liệu, mục đích xử lý, ca trực, thời gian, MFA và trạng thái hợp đồng.

Ví dụ: nhân viên y tế `assigned_to_case = true` được xem mục liên quan chăm sóc khi đang làm nhiệm vụ và đã xác thực phù hợp.

### 4.3. ReBAC — kiểm soát theo quan hệ

**ReBAC** xác định quyền dựa trên quan hệ có hiệu lực giữa người và chủ thể/tài nguyên, ví dụ:

- Giáo viên **được phân công** lớp cụ thể.
- Nhân viên chuyên môn **thuộc nhóm điều trị** của một trẻ.
- Người đại diện **đã được xác minh** có quyền phù hợp đối với thông tin được yêu cầu.
- Người giám sát **được phân công đánh giá** sự kiện audit, nhưng không được đọc nội dung gốc ngoài phạm vi nhiệm vụ.

Thông tin quan hệ phải được quản trị như dữ liệu bảo mật: có nguồn chứng minh, ngày bắt đầu/kết thúc, người phê duyệt, log thay đổi và cơ chế thu hồi. Quan hệ gia đình ngoài đời thực có thể phức tạp; việc một người có thông tin đăng nhập của phụ huynh khác **không chứng minh họ có quyền đại diện**.

### 4.4. Quy tắc kết hợp

Một quyết định cấp quyền có thể được mô tả:

```text
ALLOW khi và chỉ khi:
  danh tính đã xác thực
  AND thuộc đúng tenant/cơ sở (hoặc được ủy quyền hợp lệ)
  AND vai trò cho phép loại hành động
  AND quan hệ với chủ thể/tài nguyên còn hiệu lực
  AND mục đích xử lý phù hợp
  AND phạm vi trường được yêu cầu là cần thiết
  AND điều kiện ngữ cảnh đủ an toàn
  AND không có hạn chế/thu hồi/quy tắc bảo vệ ưu tiên
Nếu thiếu điều kiện cần thiết: DENY hoặc yêu cầu bước xác minh/phê duyệt phù hợp.
```

**Không để UI quyết định quyền cuối cùng.** Ẩn nút “Xem hồ sơ” không ngăn người dùng gọi API trực tiếp. Backend phải xác minh quyền tại mọi điểm truy cập dữ liệu và thao tác có tác động.

## 5. Kiến trúc cấp quyền tập trung và bảo vệ theo từng ranh giới

```mermaid
flowchart TD
    A["Người dùng / service account"] --> B["Xác thực danh tính và phiên"]
    B --> C["API / Policy Enforcement Point (PEP)"]
    C --> D["Policy Decision Point (PDP)"]
    D --> E["Nguồn role, quan hệ, phân loại, mục đích"]
    E --> D
    D -->|"ALLOW + scope"| C
    D -->|"DENY / step-up"| C
    C -->|"Chỉ khi ALLOW"| F["Kho dữ liệu / dịch vụ nghiệp vụ"]
    C --> G["Audit collector: sự kiện tối thiểu"]
    F --> G
    G --> H["Kho audit hạn chế truy cập, retention và phát hiện bất thường"]
```

- **PEP** thực thi quyết định ở API, query hoặc luồng xuất dữ liệu.
- **PDP** xử lý chính sách từ vai trò, quan hệ, phân loại và ngữ cảnh đã xác minh.
- **Nguồn quan hệ** cần cập nhật kịp khi thay giáo viên, kết thúc ca, thay đổi trách nhiệm chăm sóc hoặc thu hồi quyền đại diện.
- **Audit collector** ghi các lần yêu cầu/cho phép/từ chối quan trọng theo schema, tách khỏi nội dung tài liệu được đọc.

Các dịch vụ phải tránh tái sử dụng kết quả **ALLOW** mãi mãi: quyền có thể thay đổi trong lúc token còn hạn. Với dữ liệu nhạy cảm, cần thời gian sống cache quyết định hợp lý, làm mất hiệu lực khi có thu hồi và kiểm tra lại ở hành động quan trọng.

### 5.1. Quyền ở cấp tài nguyên và cấp trường

Khi truy vấn danh sách, phải lọc theo quyền **trước khi** trả kết quả hoặc tính tổng số bản ghi. Nếu lọc sau khi tải toàn bộ dữ liệu về client, dữ liệu đã bị lộ qua network hoặc bộ nhớ ứng dụng.

Ví dụ những điều phải bảo vệ đồng thời:

- `GET /children/{childId}`: có quyền xem chính đối tượng này không?
- `GET /children?classId=...`: danh sách chỉ chứa trẻ thuộc phạm vi phân công?
- `GET /children/{childId}/support-notes`: người xem có quyền với **phân loại đặc biệt** của ghi chú?
- `POST /children/{childId}/export`: có quyền xuất dữ liệu sang bên nhận xác định, đúng mục đích?
- `PATCH /children/{childId}/guardian-relations`: người thay đổi quan hệ có được ủy quyền và có kiểm tra độc lập không?

Một người có quyền xem **thông tin tóm tắt** không tự có quyền tải **toàn bộ hồ sơ thô**. Trả về `403` hay `404` cho truy cập không được phép cần thiết kế nhất quán để không vô tình làm lộ sự tồn tại của một trẻ cụ thể; response không chứa tên, ngày sinh hoặc nội dung hồ sơ khi bị từ chối.

## 6. Xác thực tăng cường và quản lý phiên

Rủi ro cao thường đòi hỏi biện pháp bổ sung bên cạnh mật khẩu:

1. **MFA phù hợp** cho nhân viên chuyên môn, quản trị quyền, người xuất dữ liệu và người xử lý audit.
2. **Step-up authentication** khi xem tập hồ sơ nhạy cảm, xuất hàng loạt, đổi quyền đại diện hoặc thực hiện thao tác có tác động cao.
3. **Phiên giới hạn thời gian:** timeout khi không hoạt động, thời hạn tuyệt đối và thu hồi khi chuyển vai trò/kết thúc công việc; tránh dùng token lâu dài với quyền rộng.
4. **Môi trường thiết bị:** chính sách cho thiết bị được quản lý, tình trạng thiết bị và truy cập từ mạng lạ tùy mức rủi ro; không coi một tín hiệu đơn lẻ là bằng chứng tuyệt đối.
5. **Quyền đặc quyền có thời hạn:** cấp theo nhiệm vụ, tự hết hiệu lực, cần phê duyệt và audit khi nâng quyền.
6. **Tách nhiệm vụ:** người tạo quyền hoặc thay đổi policy không đương nhiên là người được tự phê duyệt, tự xóa dấu vết audit.

Đối với trẻ em, **trải nghiệm xác thực phải phù hợp khả năng và bối cảnh sử dụng**; không yêu cầu trẻ cung cấp thêm dữ liệu nhạy cảm chỉ để chứng minh một bước xác thực khi có cách ít xâm lấn hơn.

## 7. Quyền của trẻ, người đại diện và người phụ trách

Quản lý quyền liên quan trẻ em không thể giản lược thành một checkbox `is_parent: true`.

### 7.1. Quyền đại diện phải gắn với phạm vi cụ thể

Một bản ghi quan hệ có thể chứa:

```json
{
  "subject_ref": "child_demo_01",
  "representative_ref": "adult_demo_07",
  "relation_type": "verified_representative",
  "effective_from": "2026-09-01T00:00:00Z",
  "effective_until": "2027-08-31T23:59:59Z",
  "allowed_actions": ["view_schedule", "view_general_updates"],
  "verification_state": "active",
  "verification_reference": "restricted_verification_record"
}
```

Đây là **dữ liệu hoàn toàn giả lập** để mô tả contract. Danh sách hành động phải được cấp theo nhiệm vụ và căn cứ thực tế; không dùng quan hệ này để tự động cấp quyền với hồ sơ tâm lý hoặc những dữ liệu chịu hạn chế tiết lộ đặc biệt.

Nếu quy định và bối cảnh đòi hỏi quyền quyết định độc lập của trẻ trong một số hoạt động, cần đưa điều đó vào chính sách và luồng xử lý. Hệ thống có thể phải hạn chế tiết lộ đối với một người đại diện trong tình huống có nguy cơ gây hại cho trẻ hoặc có quyết định pháp lý liên quan; những tình huống này phải được xử lý bởi quy trình chuyên môn, không suy luận tự động từ một nhãn tài khoản.

### 7.2. Thu hồi quyền phải có hiệu lực thực tế

Khi quan hệ đại diện hoặc phân công thay đổi:

- Tắt quyền xem/tra cứu tại backend, vô hiệu hóa cache quyết định quyền.
- Thu hồi link chia sẻ hoặc quyền truy cập được cấp từ quan hệ cũ.
- Đánh giá token, phiên, bản dữ liệu offline và khả năng đồng bộ.
- Ghi sự kiện thay đổi quyền kèm người/phương thức phê duyệt.
- Thông báo cho các bên phù hợp trong phạm vi an toàn và quy định áp dụng.

Tài liệu đã tải xuống hoặc chia sẻ ra ngoài có thể không thu hồi được hoàn toàn. Vì vậy cần giới hạn khả năng export, watermark hoặc kiểm soát người nhận khi phù hợp và tránh chia sẻ quá rộng từ đầu.

## 8. Mẫu quyết định cấp quyền bằng TypeScript

Đoạn mã sau minh họa **logic chính sách**, dùng actor/context/relationship đã xác minh ở **phía máy chủ**. Nó không phải hệ thống pháp lý hoặc phân quyền đầy đủ và không tự chạy truy vấn dữ liệu.

```typescript
type Action = "view_summary" | "read_sensitive" | "export";
type Purpose = "education" | "care" | "family_support";
type Role = "teacher" | "clinician" | "representative" | "support";

type VerifiedContext = Readonly<{
  actorId: string;
  tenantId: string;
  role: Role;
  mfaRecent: boolean;
  onDuty: boolean;
}>;

type Resource = Readonly<{
  childRef: string;
  tenantId: string;
  classification: "general" | "sensitive";
}>;

type VerifiedRelation = Readonly<{
  actorId: string;
  childRef: string;
  kind: "assigned_teacher" | "care_team" | "legal_representative";
  active: boolean;
  disclosurePermitted: boolean;
}>;

type AccessRequest = Readonly<{
  action: Action;
  purpose: Purpose;
  resource: Resource;
}>;

type Decision = Readonly<{
  effect: "allow" | "deny";
  reasonCode: string;
}>;

const deny = (reasonCode: string): Decision => ({
  effect: "deny", reasonCode
});

function decide(
  ctx: VerifiedContext,
  relation: VerifiedRelation | null,
  req: AccessRequest
): Decision {
  // ctx, relation và resource phải được xác minh/lấy từ nguồn tin cậy.
  if (ctx.tenantId !== req.resource.tenantId) return deny("TENANT_SCOPE");
  if (!relation || !relation.active) return deny("NO_ACTIVE_RELATION");
  if (relation.actorId !== ctx.actorId ||
      relation.childRef !== req.resource.childRef) {
    return deny("RELATION_MISMATCH");
  }

  // Ví dụ chỉ cấp quyền rất hẹp. Không có "admin bypass".
  if (req.action === "view_summary" &&
      req.resource.classification === "general" &&
      ctx.role === "teacher" &&
      relation.kind === "assigned_teacher" &&
      req.purpose === "education") {
    return { effect: "allow", reasonCode: "ASSIGNED_TEACHER" };
  }

  if (req.action === "read_sensitive" &&
      req.resource.classification === "sensitive" &&
      ctx.role === "clinician" &&
      relation.kind === "care_team" &&
      req.purpose === "care" &&
      ctx.onDuty && ctx.mfaRecent) {
    return { effect: "allow", reasonCode: "ACTIVE_CARE_TEAM" };
  }

  if (req.action === "view_summary" &&
      req.resource.classification === "general" &&
      ctx.role === "representative" &&
      relation.kind === "legal_representative" &&
      relation.disclosurePermitted &&
      req.purpose === "family_support") {
    return { effect: "allow", reasonCode: "REPRESENTATIVE_SCOPED" };
  }

  return deny("POLICY_NOT_SATISFIED");
}
```

**Những giới hạn phải xử lý trong triển khai thật:**

- Không nhận `role`, `tenantId`, `relation.active`, `mfaRecent` hoặc `disclosurePermitted` từ body do client gửi. Tất cả phải được xác thực hoặc lấy qua nguồn đáng tin tại thời điểm quyết định.
- Không dùng mỗi `childRef` client cung cấp để kết luận quyền; phải kiểm tra cả quan hệ và phân loại tài nguyên từ backend.
- Ví dụ cố ý **không cấp quyền export**, không hỗ trợ mọi vai trò, ngoại lệ hay tình huống pháp lý; những chính sách đó cần xét riêng và kiểm thử.
- Một policy trả `allow` chưa đủ nếu query hoặc serializer vẫn đưa ra nhiều trường hơn phạm vi cho phép. Cần thực thi lọc đối tượng/trường ở đường dữ liệu.
- Nên sử dụng một điểm xử lý policy nhất quán, có version, kiểm thử và cơ chế thu hồi cập nhật.

### 8.1. Khi cần cấp quyền theo nhiều mức nhạy cảm

Một dịch vụ có thể tách thành các projection:

```text
GET /children/{id}/summary           -> các trường điều phối đã được duyệt
GET /children/{id}/health-alerts     -> cảnh báo an toàn thiết yếu theo vai trò
GET /children/{id}/care-records      -> nhóm chăm sóc có mục đích hợp lệ
POST /children/{id}/export           -> quy trình export được phê duyệt riêng
```

Chỉ thêm projection khi có nhu cầu sử dụng hợp lệ, nhưng tránh một endpoint `GET /children/{id}` mặc định trả toàn bộ hồ sơ rồi ẩn từng tab ở giao diện.

## 9. Audit cần chứng minh được điều gì?

**Audit trail** là tập bằng chứng cho biết hệ thống đã xử lý thao tác liên quan dữ liệu ra sao. Nó phục vụ điều tra truy cập trái phép, rà soát thay đổi quyền, xác định phạm vi sự cố và giải trình về kiểm soát.

Đối với dữ liệu trẻ em và dữ liệu nhạy cảm, audit cần trả lời được:

- **Ai hoặc service nào** yêu cầu truy cập, theo cơ chế xác thực nào?
- **Hành động gì** trên **loại tài nguyên nào**, ở phạm vi đối tượng nào?
- **Khi nào**, qua service/endpoint nào, kết quả **allow/deny/error** ra sao?
- **Mục đích và căn cứ nghiệp vụ được chỉ định** là gì? Có quan hệ hoặc quyền nào được kiểm tra?
- **Policy version** nào đưa ra quyết định; người được phê duyệt nâng quyền có được ghi nhận không?
- **Có xuất hoặc chia sẻ dữ liệu** ra bên ngoài không? Bên nhận thuộc loại nào?
- **Ai đã đọc hoặc xuất audit log**, đã có phê duyệt hay chưa?

Audit **không cần chứa nội dung hồ sơ mà người dùng vừa đọc**. Nó thường chỉ cần mã sự kiện, loại thao tác, mã tham chiếu được bảo vệ và phạm vi.

### 9.1. Ví dụ schema audit tối thiểu

```json
{
  "event_type": "sensitive_record.access_decision",
  "schema_version": 1,
  "time": "2026-11-30T03:30:00Z",
  "event_id": "evt_demo_42",
  "request_id": "req_demo_17",
  "service": "care-record-api",
  "actor_ref": "staff_ref_demo_5",
  "subject_ref": "child_ref_demo_8",
  "resource_type": "care_record",
  "resource_classification": "sensitive",
  "action": "read_sensitive",
  "purpose_code": "care",
  "decision": "denied",
  "reason_code": "NO_ACTIVE_RELATION",
  "policy_version": "policy-2026-11",
  "tenant_ref": "site_demo_1",
  "break_glass": false
}
```

Các mã là **giả lập**, không chứa ID trẻ thật, thông tin bệnh hoặc tên nhân viên. Trong hệ thống thực, `actor_ref` và `subject_ref` có thể vẫn là dữ liệu cá nhân **có thể liên kết**. Phải hạn chế khả năng tra ngược, bảo vệ bảng ánh xạ/khóa và đặt thời hạn lưu phù hợp.

### 9.2. Nên và không nên ghi gì?

| Nên ghi khi cần cho audit | Không ghi trong audit thông thường |
|---|---|
| Mã sự kiện, thời điểm, trạng thái, hành động. | Nội dung bài tư vấn, kết quả xét nghiệm, đoạn chat, thông tin sức khỏe nguyên văn. |
| Actor ref/subject ref có kiểm soát, loại tài nguyên. | Họ tên, địa chỉ, số giấy tờ, ảnh, tọa độ chính xác nếu không cần. |
| Mục đích theo mã, role/quan hệ được kiểm tra, policy version. | Token truy cập, refresh token, cookie, mật khẩu, OTP, khóa bí mật. |
| Phạm vi truy cập hoặc export, nhóm bên nhận được duyệt. | Toàn bộ request/response body, URL/query string chứa dữ liệu cá nhân. |
| Mã lỗi/deny hữu hạn. | Exception message có thể mang nội dung tài liệu và dữ liệu nhạy cảm. |
| Dấu vết người cấp quyền và người duyệt ngoại lệ. | Ghi chú tự do không kiểm soát chứa dữ liệu đời tư của trẻ. |

**Đánh đổi:** để kiểm tra lạm dụng một người cụ thể, có thể cần tham chiếu đủ ổn định để nối các lần truy cập. Nhưng một ID ổn định trong log có thể tạo hồ sơ hành vi; phải giới hạn mục đích, thời gian liên kết và người được tra cứu.

## 10. Từ request đến audit event: không bỏ qua các điểm thất bại

```mermaid
sequenceDiagram
    participant U as Người yêu cầu
    participant API as API/PEP
    participant POL as Policy service
    participant DB as Data store
    participant AUD as Audit sink
    U->>API: Yêu cầu đọc tài nguyên
    API->>POL: Actor + resource + action + context đã kiểm tra
    POL-->>API: ALLOW/DENY + reason/policy version
    API->>AUD: Access decision event (tối thiểu)
    alt ALLOW
        API->>DB: Truy vấn tài nguyên theo scope
        DB-->>API: Trường đã được duyệt
        API->>AUD: Kết quả truy xuất / phạm vi
        API-->>U: Dữ liệu được phép
    else DENY
        API-->>U: Lỗi chung phù hợp
    end
```

Phải có chiến lược rõ khi **audit sink không sẵn sàng**. Với thao tác cực kỳ nhạy cảm, có thể yêu cầu ghi bằng chứng đủ bền vững trước khi hoàn tất hoặc tạm từ chối thao tác; với một số kênh vận hành khác, có thể dùng hàng đợi an toàn với giới hạn mất dữ liệu và cơ chế phát lại. Không ghi log chứa PII vào kênh dự phòng không kiểm soát chỉ để “không mất audit”.

Để xử lý sự cố và truy vết, cần đồng bộ thời gian đáng tin cậy, event ID duy nhất, correlation ID an toàn, cơ chế phát hiện thiếu sự kiện và chống lặp khi retry. Sự kiện audit trên một request không chứng minh rằng mọi bản sao nội dung đều đã được bảo vệ: vẫn phải kiểm tra cache, log ứng dụng, trace, export và downstream.

## 11. Truy cập khẩn cấp (break-glass) có kiểm soát

Trong chăm sóc sức khỏe hoặc tình huống cần bảo vệ an toàn của trẻ, có thể phát sinh nhu cầu truy cập vượt quyền thông thường. **Break-glass không phải quyền admin không giới hạn**, mà là một quy trình ngoại lệ có giám sát.

Một luồng tham khảo:

1. Xác nhận người dùng đã định danh và có điều kiện đủ để yêu cầu ngoại lệ theo chính sách.
2. Người yêu cầu nêu **mã lý do khẩn cấp** và phạm vi tài nguyên cần thiết. Tránh ghi mô tả y tế/hoàn cảnh nhạy cảm vào trường lý do tự do.
3. Xác thực tăng cường hoặc phê duyệt trước theo mức rủi ro và khả năng thực tế; với tình huống cần hành động tức thì, quy trình có thể cho phép truy cập trước nhưng bắt buộc kiểm tra sau.
4. Cấp quyền **ngắn hạn, giới hạn trường/tài nguyên**, không mặc định quyền export hàng loạt.
5. Ghi đầy đủ việc bật ngoại lệ, sử dụng, đóng ngoại lệ và các thao tác có tác động.
6. Tạo cảnh báo tới nhóm có trách nhiệm và thực hiện **review độc lập** theo thời hạn được quy định trong chính sách.
7. Thực hiện thông báo phù hợp cho người liên quan khi an toàn, nghĩa vụ pháp lý và quy trình chuyên môn cho phép; không tự thông báo cho đối tượng có thể gây nguy hiểm cho trẻ.

```text
Normal access:
  role + relation + purpose + context -> ALLOW hoặc DENY

Emergency exception:
  xác thực + điều kiện khẩn cấp + phạm vi tối thiểu + TTL
  -> truy cập tạm thời + audit + giám sát + review sau sự kiện
```

**Không dùng đường khẩn cấp** để xem hồ sơ vì tò mò, vượt tranh chấp quyền truy cập hoặc tránh quy trình phê duyệt thông thường. Cần theo dõi tần suất sử dụng ngoại lệ và người có tỷ lệ bất thường.

## 12. Bảo vệ chính kho audit

Audit log chứa lịch sử ai đọc hồ sơ của trẻ nào và vào lúc nào; đây cũng là dữ liệu cá nhân có độ nhạy cao. Bảo vệ audit cần ngang với mục đích mà nó phục vụ.

| Kiểm soát | Cách triển khai |
|---|---|
| **Phân quyền theo vai trò và nhu cầu** | Chỉ điều tra viên/nhóm kiểm soát được phân công truy vấn raw audit; dashboard thường chỉ hiển thị tổng hợp. |
| **Tách nhiệm vụ** | Người quản trị hệ thống nghiệp vụ không có quyền tùy ý sửa hoặc xóa lịch sử audit của chính mình. |
| **Tính toàn vẹn** | Kho append-only/immutable theo chính sách, chữ ký hoặc chain integrity phù hợp; giám sát thay đổi cấu hình. |
| **Bảo mật truyền và lưu** | TLS, mã hóa lưu trữ, quản trị khóa riêng, giới hạn tích hợp bên thứ ba. |
| **Tối thiểu nội dung** | Schema cho phép, chặn body/secret, pseudonym ref có kiểm soát; không ghi nội dung nhạy cảm. |
| **Retention** | Thời hạn theo loại audit, nghĩa vụ, nguy cơ, khả năng điều tra; có chính sách dọn index, archive, backup. |
| **Audit của audit** | Ghi ai tìm, xem, xuất, thay đổi retention hoặc thay đổi quyền audit. |
| **Khả năng khôi phục/kiểm tra** | Kiểm tra thiếu sự kiện, thời gian, toàn vẹn, backup và quy trình truy vấn khi điều tra. |

**Không có quy tắc cố định “giữ audit càng lâu càng tốt”.** Lưu quá dài có thể tăng nguy cơ xây dựng hồ sơ hành vi. Thời hạn nên xuất phát từ yêu cầu pháp luật áp dụng, nhu cầu điều tra có căn cứ và mục đích cụ thể; việc lưu bất biến cũng phải được thiết kế đi kèm chính sách hết hạn.

### 12.1. Hạn chế việc xuất audit

Khi cần cung cấp bằng chứng cho quản lý, thanh tra hoặc điều tra viên:

- Chỉ xuất sự kiện liên quan và trường cần thiết.
- Xác nhận người nhận, căn cứ, mục đích và phạm vi.
- Che/giảm định danh của các trẻ hoặc nhân viên ngoài phạm vi vụ việc.
- Ghi log về việc export, thời điểm, số lượng và bên nhận ở mức cần thiết.
- Đặt thời hạn tồn tại file xuất, quyền truy cập và phương pháp chuyển an toàn.

Một CSV audit được gửi qua chat hoặc email có thể tạo ra thêm bản sao dữ liệu nhạy cảm ngoài hệ thống kiểm soát.

## 13. Giám sát dấu hiệu lạm dụng mà không giám sát trẻ quá mức

Monitoring giúp phát hiện bất thường về cách **nhân viên/hệ thống** truy cập dữ liệu. Tránh biến cơ chế này thành công cụ thu thập quá mức hành vi của trẻ.

| Tín hiệu | Ví dụ điều kiện cảnh báo | Cách giảm nhầm lẫn |
|---|---|---|
| Nhiều lần `DENY` theo tài nguyên | Một actor thử nhiều `child_ref` khác nhau trong thời gian ngắn. | So với nhiệm vụ được giao, khả năng lỗi UI hoặc tích hợp. |
| Truy cập ngoài phạm vi phân công | Nhân viên thường xuyên xem hồ sơ không thuộc nhóm trách nhiệm. | Kiểm tra quan hệ và lịch phân công cập nhật. |
| Export lớn | Xuất nhiều hồ sơ trong thời gian ngắn. | Xem lý do hợp lệ, phê duyệt và vai trò. |
| Đăng nhập/đọc từ bối cảnh lạ | Thiết bị/khung giờ khác thói quen, kết hợp thao tác nhạy cảm. | Tránh kết luận chỉ từ vị trí/IP; xem rủi ro tổng hợp. |
| Break-glass bất thường | Lặp nhiều lần hoặc không có review đúng hạn. | Phân biệt tình huống khẩn cấp thực với lạm dụng. |
| Thay đổi quyền diện rộng | Một tài khoản cấp quyền cho nhiều actor hoặc đổi nhiều quan hệ đại diện. | Yêu cầu phê duyệt độc lập, soát hoạt động nghiệp vụ. |
| Đọc audit bất thường | Một người xuất truy vấn audit vượt phạm vi được giao. | Có lý do điều tra/ticket, đối chiếu thời gian cấp quyền. |

**Cảnh báo nên tối thiểu:** nội dung như “Actor thuộc nhóm X có 75 lần truy cập bị từ chối trong 10 phút” thường đủ để bắt đầu điều tra; không gửi tên trẻ, thông tin sức khỏe hoặc nội dung hồ sơ ra kênh thông báo phổ thông.

Khi một cảnh báo có thể dẫn đến biện pháp kỷ luật hoặc xử lý con người, cần có **kiểm tra bối cảnh và review của người có trách nhiệm**, tránh tự động kết luận vi phạm chỉ từ tín hiệu thống kê.

## 14. Thay đổi quyền, xóa dữ liệu và đáp ứng quyền chủ thể

### 14.1. Vòng đời quyền truy cập

```mermaid
flowchart LR
    A["Yêu cầu quyền và mục đích"] --> B["Xác minh vai trò/quan hệ"]
    B --> C["Phê duyệt theo mức rủi ro"]
    C --> D["Cấp quyền có scope + expiry"]
    D --> E["Giám sát truy cập và audit"]
    E --> F["Rà soát định kỳ hoặc khi thay đổi"]
    F --> G["Gia hạn có căn cứ / thu hồi"]
    G --> H["Thu hồi token, cache, link, quyền export khi cần"]
```

Các sự kiện nên kích hoạt thu hồi hoặc rà soát ngay: thay đổi phân công, kết thúc hợp đồng, đổi cơ sở, hết hiệu lực ủy quyền, thay đổi người đại diện, phát hiện truy cập bất thường và thay đổi điều kiện an toàn của trẻ.

### 14.2. Tiếp nhận yêu cầu của trẻ hoặc người đại diện

Khi nhận yêu cầu truy cập, chỉnh sửa hoặc xóa:

1. Xác minh **danh tính và thẩm quyền** của người yêu cầu, xét khả năng thực hiện quyền của chính trẻ theo độ tuổi, hoàn cảnh và quy định áp dụng.
2. Xác định dữ liệu liên quan và quyền của các chủ thể khác có thể bị ảnh hưởng.
3. Kiểm tra các hạn chế công bố liên quan an toàn trẻ, nghĩa vụ chuyên môn, lưu giữ bắt buộc hoặc tranh chấp thẩm quyền; chuyển tình huống phức tạp tới quy trình được phân công.
4. Trả dữ liệu **đúng phạm vi**, tránh tiết lộ hồ sơ của trẻ khác hoặc người báo tin cần bảo vệ.
5. Thực hiện chỉnh sửa/xóa/giới hạn xử lý theo kết quả đánh giá áp dụng, bao gồm hệ thống phụ, log, dữ liệu xuất và đối tác khi phù hợp.
6. Ghi lại **bằng chứng xử lý yêu cầu** với thông tin tối thiểu; không sao chép toàn bộ hồ sơ nhạy cảm vào hệ thống ticket.

**Audit event và bản ghi dữ liệu gốc có vòng đời khác nhau.** Xóa một hồ sơ có thể không đồng nghĩa mọi bằng chứng về thao tác kiểm soát đều phải biến mất. Trường hợp cần giữ audit có căn cứ phải được xác định rõ và bảo vệ chặt, đồng thời xử lý những quyền và nghĩa vụ liên quan theo pháp luật áp dụng.

## 15. Chia sẻ dữ liệu cho đối tác, dịch vụ và hệ thống nội bộ

Một API nội bộ vẫn có thể là điểm chia sẻ dữ liệu giữa các mục đích; service account không phải “người dùng vô danh”. Cần đánh giá:

- **Scope cho từng dịch vụ:** service gửi thông báo chỉ cần thông tin liên hệ phù hợp, hệ thống analytics có thể chỉ cần chỉ số tổng hợp.
- **Quyền theo tenant/trẻ:** token có `audience` và `scope` phù hợp, không trao quyền rộng cho mọi hồ sơ chỉ vì dịch vụ “đáng tin”.
- **Nội dung response:** chỉ gửi trường dữ liệu cần thiết; không gửi cả hồ sơ rồi để bên nhận tự lọc.
- **Export/share:** giới hạn cỡ lô, bên nhận được phép, thời hạn link và mức giám sát.
- **Nhà cung cấp:** xác định mục đích, nghĩa vụ bảo vệ, dữ liệu thu thập thêm, thời hạn, kiểm soát sự cố và xóa sau kết thúc.
- **Đồng bộ/backup:** không phát tán bản sao đã thu hồi quyền tới cache, thiết bị ngoại tuyến hoặc dữ liệu phân tích ngoài mục đích.
- **Minh bạch:** thông báo về các nhóm xử lý dữ liệu theo phạm vi áp dụng, tránh nói “chỉ nội bộ” khi dữ liệu đã gửi cho nhà cung cấp.

Nếu một tính năng thực sự cần chia sẻ dữ liệu nhạy cảm để chăm sóc hoặc bảo vệ trẻ, cần ghi rõ lý do và cơ chế kiểm soát; nguyên tắc minimization giúp xác định **phạm vi đủ dùng**, không thay thế đánh giá chuyên môn.

## 16. Kiểm thử phân quyền và audit

### 16.1. Ma trận kiểm thử chức năng

| Tình huống | Kết quả mong đợi |
|---|---|
| Giáo viên được phân công xem hồ sơ chung của học sinh mình phụ trách. | Chỉ xem trường tổng quan đã cho phép; ghi audit allow. |
| Giáo viên sửa `child_id` sang trẻ thuộc lớp khác. | Deny tại backend, không trả data hoặc metadata nhạy cảm; ghi audit deny. |
| Nhân viên y tế được giao ca xem dữ liệu nhạy cảm đúng mục đích. | Cho phép trong scope sau các bước xác thực cần thiết; có audit. |
| Nhân viên y tế không còn trong nhóm chăm sóc. | Deny dù token cũ còn hiệu lực; cache quyết định quyền được vô hiệu. |
| Người đại diện đã hết hiệu lực xem lịch trình. | Deny; ghi lý do theo mã không lộ tình trạng gia đình. |
| Tài khoản thuộc cơ sở A truy vấn bản ghi cơ sở B. | Deny theo tenant và đối tượng, kể cả với API danh sách/export. |
| Người có quyền xem summary gửi `export=true`. | Không tự cấp quyền export; backend yêu cầu policy/approval riêng. |
| Người dùng đổi role trong client payload hoặc header tùy ý. | Không có tác dụng; server xác minh context từ nguồn tin cậy. |
| Truy cập khẩn cấp có lý do hợp lệ. | Chỉ mở scope tối thiểu với TTL, audit và review theo quy trình. |
| Truy cập khẩn cấp không có cơ sở hoặc quá hạn. | Deny, cảnh báo theo điều kiện kiểm soát. |
| Nhân viên hỗ trợ/điều tra truy vấn audit. | Chỉ đọc đúng phạm vi đã phê duyệt; hành động truy vấn audit cũng được ghi nhận. |
| Audit sink không sẵn sàng. | Hệ thống xử lý theo chính sách đã thiết kế, không âm thầm bỏ bằng chứng quan trọng. |

### 16.2. Kiểm tra độ phủ quyền truy cập

Một số lỗi cần thử có chủ đích:

1. **IDOR/BOLA:** đổi ID trẻ/giáo viên/tenant trong path, query, JSON body và ID trong event.
2. **Field-level leakage:** API danh sách hoặc GraphQL cho phép chọn field mà giao diện bình thường không hiển thị.
3. **Mass export:** truy cập batch endpoint, CSV/report và tính năng in; kiểm tra quyền export độc lập với quyền read.
4. **Async job:** báo cáo đã được đưa vào queue trước khi quyền bị thu hồi nhưng hoàn tất sau đó; phải xử lý quyết định quyền tại điểm phù hợp.
5. **Cache/offline:** người dùng A đăng xuất, B đăng nhập cùng thiết bị, dữ liệu của A có bị lộ không?
6. **Delegation:** thay đổi người đại diện, người phụ trách, ca làm; có duy trì quyền cũ qua session/token không?
7. **Policy lỗi/thông tin thiếu:** quan hệ không xác định, tài nguyên không phân loại, PDP timeout; mặc định deny hoặc xử lý fail-closed theo thiết kế an toàn.
8. **Audit integrity:** thử chỉnh sửa hoặc xóa bản ghi bằng vai trò nghiệp vụ, mất một sự kiện, retry tạo duplicate, clock skew; có phát hiện và xử lý không?

Trong kiểm thử, nên dùng **dữ liệu tổng hợp, tài khoản và trẻ giả lập**, không dùng hồ sơ thực để cố tình thử vượt quyền. Cần có người sở hữu kịch bản, môi trường được phép và cách thu thập bằng chứng không chứa dữ liệu nhạy cảm.

### 16.3. Ví dụ bộ test chính sách

```typescript
// Dùng hàm decide của phần 8 với dữ liệu giả lập.
const context: VerifiedContext = {
  actorId: "teacher_demo",
  tenantId: "school_demo",
  role: "teacher",
  mfaRecent: true,
  onDuty: true
};

const resource: Resource = {
  childRef: "child_demo",
  tenantId: "school_demo",
  classification: "general"
};

const assigned: VerifiedRelation = {
  actorId: "teacher_demo",
  childRef: "child_demo",
  kind: "assigned_teacher",
  active: true,
  disclosurePermitted: false
};

const ok = decide(context, assigned, {
  action: "view_summary",
  purpose: "education",
  resource
});
if (ok.effect !== "allow") throw new Error("Expected scoped access");

const wrongChild = decide(context, assigned, {
  action: "view_summary",
  purpose: "education",
  resource: { ...resource, childRef: "other_child_demo" }
});
if (wrongChild.effect !== "deny") throw new Error("Cross-child access allowed");

const sensitive = decide(context, assigned, {
  action: "read_sensitive",
  purpose: "education",
  resource: { ...resource, classification: "sensitive" }
});
if (sensitive.effect !== "deny") throw new Error("Sensitive access allowed");

const expired = decide(context, { ...assigned, active: false }, {
  action: "view_summary",
  purpose: "education",
  resource
});
if (expired.effect !== "deny") throw new Error("Revoked relation allowed");
```

Đây là các phép thử minh họa logic policy. Để nghiệm thu thực tế, cần kiểm tra **HTTP API, database query, cache, export, trace và audit event** theo từng trường hợp; một unit test có kết quả đúng chưa chứng minh toàn bộ đường dữ liệu đã an toàn.

## 17. Chỉ số quản trị và review định kỳ

| Chỉ số | Ý nghĩa | Cần tránh |
|---|---|---|
| Tỷ lệ quyền có owner, mục đích, expiry và người phê duyệt | Đo chất lượng cấp quyền. | Đếm quyền hợp lệ trên giấy nhưng không kiểm tra thực thi. |
| Số quyền quá hạn hoặc không còn quan hệ | Giúp ưu tiên thu hồi. | Tự kết luận vi phạm khi dữ liệu quan hệ chưa cập nhật. |
| Tỷ lệ truy cập bị deny theo loại chính sách | Phát hiện lỗi tích hợp hoặc dò quyền. | Tự gắn nhãn hành vi sai trái nếu chưa điều tra. |
| Số lần break-glass và thời gian chờ review | Đo kiểm soát ngoại lệ. | Chỉ đếm số lần mà không xem bối cảnh chuyên môn. |
| Tỷ lệ audit event đủ trường và không chứa dữ liệu cấm | Kiểm tra chất lượng bằng chứng. | Ghi thêm toàn bộ payload để “dễ kiểm tra”. |
| Tỷ lệ export có lý do và phạm vi được phê duyệt | Giảm chia sẻ diện rộng. | Để việc export nội bộ mặc nhiên không cần kiểm tra. |
| Thời gian xử lý thu hồi quyền | Đo khoảng rủi ro sau đổi phân công/quan hệ. | Bỏ qua cache, thiết bị offline và link được chia sẻ. |

Review nên có người chịu trách nhiệm rõ ràng: quản lý nghiệp vụ xác nhận quan hệ và nhu cầu, nhóm bảo mật kiểm soát kỹ thuật, nhóm riêng tư/pháp chế đánh giá căn cứ và nghĩa vụ áp dụng, kiểm toán/giám sát xác nhận bằng chứng độc lập. Chu kỳ rà soát theo rủi ro; các thay đổi quan hệ nhạy cảm cần được xử lý theo sự kiện thay vì chỉ chờ kỳ kiểm tra.

## 18. Các sai lầm thường gặp

| Khẳng định sai | Vì sao không đủ | Cách sửa |
|---|---|---|
| “Đã đăng nhập là có quyền đọc hồ sơ.” | Xác thực không xác minh đối tượng, mục đích hoặc quan hệ. | Policy theo actor–resource–action–context, default deny. |
| “Giáo viên được xem tất cả trẻ trong trường.” | Vai trò không phản ánh phân công và mức nhạy cảm. | Kết hợp RBAC, ReBAC, ABAC và quyền cấp trường. |
| “Có nhãn phụ huynh là được xem mọi thông tin.” | Quan hệ, thẩm quyền và hạn chế công bố có thể thay đổi. | Xác minh hiệu lực, scope và các quy định bảo vệ liên quan. |
| “Chỉ cần ẩn nút tải dữ liệu.” | API vẫn có thể gọi trực tiếp. | Kiểm tra quyền ở server và export riêng. |
| “Audit càng chi tiết càng tốt.” | Ghi nguyên nội dung hồ sơ có thể gây rò rỉ lần hai. | Log metadata tối thiểu, tách kho dữ liệu gốc. |
| “Quản trị viên được bỏ qua mọi kiểm tra.” | Quyền vận hành khác quyền đọc hồ sơ nhạy cảm. | Tách nhiệm vụ, quyền có thời hạn, break-glass kiểm soát. |
| “Đã mã hóa log nên ai cần cũng xem được.” | Mã hóa lưu/truyền không thay việc phân quyền và mục đích. | Phân quyền raw audit, audit truy vấn audit và export. |
| “Bỏ quyền trên UI là đã thu hồi.” | Token/cached decision/link và bản offline có thể còn hợp lệ. | Thu hồi toàn bộ đường truy cập, kiểm thử end-to-end. |
| “Audit log không phải dữ liệu cá nhân.” | Các ID và hành vi truy cập có thể liên kết về người/trẻ. | Bảo vệ và giới hạn vòng đời chính audit log. |
| “Một lần audit policy đạt là đủ.” | Quyền thay đổi theo phân công, độ tuổi, quan hệ, mục đích. | Review theo sự kiện và định kỳ, theo dõi sai lệch. |

## 19. Tình huống vận dụng

### Tình huống A — Giáo viên chuyển lớp

Một giáo viên từng phụ trách lớp A và có quyền xem danh sách học sinh. Sau khi chuyển sang lớp B, token vẫn còn hạn và API vẫn trả thông tin của lớp A.

**Phân tích:** Quyền phụ thuộc quan hệ phân công đã thay đổi. Role giáo viên không đủ. **Cách xử lý:** cập nhật và thu hồi quan hệ cũ, vô hiệu cache phân quyền, kiểm tra lại từng query/danh sách và ghi audit thời điểm thu hồi. Nếu thiết bị có dữ liệu offline, xử lý theo chính sách khi đồng bộ lại.

### Tình huống B — Người đại diện yêu cầu xem hồ sơ tham vấn

Một người có tài khoản “người giám hộ” yêu cầu toàn bộ ghi chú tham vấn tâm lý của trẻ. Hệ thống đã xác minh danh tính nhưng không kiểm tra phạm vi quyền tiết lộ.

**Phân tích:** Xác thực người yêu cầu không đồng nghĩa mọi nội dung có thể công bố. **Cách xử lý:** chuyển qua quy trình kiểm tra thẩm quyền, điều kiện pháp lý và an toàn của trẻ, phân loại tài liệu, chỉ chia sẻ phần được phép, có audit và bảo vệ thông tin về các bên liên quan.

### Tình huống C — Nhân viên y tế khẩn cấp

Một nhân viên y tế chưa thuộc nhóm chăm sóc hiện tại cần xem thông tin dị ứng thiết yếu của trẻ để xử lý tình huống khẩn cấp.

**Phân tích:** Từ chối tuyệt đối có thể cản trở an toàn, nhưng cấp quyền thường trực lại quá rộng. **Cách xử lý:** luồng break-glass được xác thực, giới hạn vào thông tin thiết yếu, thời hạn ngắn, ghi mã lý do, tạo cảnh báo và review độc lập sau sự kiện theo chính sách.

### Tình huống D — Dashboard audit lộ thông tin

Nhóm quản trị đưa vào dashboard tên trẻ, tên hồ sơ sức khỏe, người đã xem và lý do tự do. Dashboard mở cho tất cả quản lý chi nhánh.

**Phân tích:** Audit đang trở thành bản tóm tắt dữ liệu nhạy cảm và mở rộng chia sẻ không cần thiết. **Cách xử lý:** chuyển sang mã tham chiếu, lý do dạng mã, thống kê tổng hợp ở dashboard; raw audit chỉ cho nhóm được giao điều tra, có audit truy vấn và thời hạn lưu riêng.

### Tình huống E — API báo cáo của đối tác

Một nhà cung cấp phân tích cần thống kê số lượt tham gia hoạt động theo nhóm tuổi, nhưng API hiện gửi đầy đủ tên, mã trẻ, lịch trình và ghi chú chuyên môn.

**Phân tích:** Mục đích thống kê không chứng minh cần hồ sơ cấp cá nhân. **Cách xử lý:** cung cấp số liệu tổng hợp có kiểm tra nhóm nhỏ, giới hạn trường, người nhận và hạn lưu, đánh giá rủi ro tái nhận dạng; ghi nhận việc xuất và điều kiện chia sẻ.

## 20. Checklist trước khi đưa vào sử dụng

- [ ] Tài nguyên và trường dữ liệu đã được phân loại theo độ nhạy, mục đích và tác hại nếu bị lộ.
- [ ] Danh sách actor, role, relation, action, tenant, purpose và context được định nghĩa rõ.
- [ ] Tất cả API, query, list, search, export và async job thực thi **default deny** cùng kiểm tra cấp đối tượng/trường.
- [ ] Quan hệ người đại diện, nhóm chăm sóc và phân công có nguồn xác minh, hiệu lực, thu hồi và ngoại lệ an toàn được quản trị.
- [ ] Quyền read, export, share, delete, change-policy và audit-access được tách rõ.
- [ ] Có MFA/step-up và quyền đặc quyền theo thời hạn, mức rủi ro của thao tác.
- [ ] Break-glass có lý do, scope tối thiểu, TTL, audit, cảnh báo và review độc lập.
- [ ] Audit event có schema đã kiểm soát; không chứa nội dung hồ sơ, mật khẩu, token, request body hoặc thông tin nhạy cảm nguyên văn.
- [ ] Kho audit có tính toàn vẹn, hạn lưu, phân quyền, ghi log người xem/export và khả năng xử lý khi collector lỗi.
- [ ] Giám sát lạm dụng dựa trên metadata cần thiết, có review của người có trách nhiệm.
- [ ] Các luồng chia sẻ cho service/đối tác được tối thiểu hóa và gắn với mục đích, retention, điều kiện pháp lý thích hợp.
- [ ] Có quy trình xem xét quyền của trẻ, người đại diện và các bên liên quan theo hoàn cảnh thực tế và quy định áp dụng.
- [ ] Đã kiểm thử truy cập chéo trẻ, chéo tenant, quyền hết hạn, export, cache/offline, async và không có payload nhạy cảm trong audit.
- [ ] Có người sở hữu policy, quy trình review định kỳ, cảnh báo thay đổi quyền và hồ sơ giải trình phù hợp.

## 21. Ghi nhớ cốt lõi

**Bảo vệ dữ liệu trẻ em và dữ liệu nhạy cảm cần kiểm soát cả quyền làm việc với dữ liệu lẫn quyền kiểm tra lịch sử sử dụng dữ liệu.** Chỉ đăng nhập hợp lệ là chưa đủ; phải xác minh **đúng người – đúng quan hệ – đúng tài nguyên – đúng hành động – đúng mục đích – đúng thời điểm**. Mỗi lần truy cập quan trọng cần có bằng chứng phù hợp, nhưng log phải được tối thiểu hóa và bảo vệ như một nguồn dữ liệu nhạy cảm.

Khi thiết kế quyền và audit, hãy tự hỏi: **“Nếu người này đổi nhiệm vụ, nếu quan hệ đại diện hết hiệu lực, hoặc nếu một bản log bị xuất nhầm, hệ thống có còn bảo vệ được trẻ hay không?”** Câu trả lời phải thể hiện được trong chính sách, mã kiểm tra quyền, vận hành và kiểm thử thực tế.

### Tài liệu định hướng tìm hiểu thêm

- **NIST SP 800-53 — Access Control (AC) và Audit and Accountability (AU):** các họ kiểm soát hữu ích cho phân quyền, ghi nhận và giám sát sự kiện.
- **OWASP Application Security Verification Standard (ASVS):** cách kiểm tra xác thực, quản lý phiên, phân quyền và nhật ký bảo mật trong ứng dụng.
- **OWASP API Security Top 10:** những rủi ro như kiểm soát quyền cấp đối tượng không đầy đủ, xác thực không phù hợp và lộ dữ liệu qua API.
- **NIST Privacy Framework:** quản trị quyền riêng tư theo mục đích xử lý, rủi ro và trách nhiệm giải trình.

Các hướng dẫn kỹ thuật là nguồn tham khảo phương pháp. Quyền của trẻ em, người đại diện và trách nhiệm bảo vệ dữ liệu cần được đối chiếu với **quy định pháp luật áp dụng, đánh giá tác động quyền riêng tư khi cần và quy trình chuyên môn của tổ chức**.

# Attribute trust: độ tin cậy của thuộc tính trong ABAC

## Mục tiêu học tập

**Attribute-Based Access Control (ABAC)** quyết định quyền truy cập dựa trên thuộc tính của **chủ thể (subject)**, **hành động (action)**, **tài nguyên (resource)** và **ngữ cảnh (context/environment)**. Ví dụ, một giảng viên chỉ được cập nhật bản nháp mình sở hữu, trong tenant mà họ đang là thành viên, khi phiên xác thực vẫn đáp ứng yêu cầu.

Một điều kiện ABAC có thể rất chặt trên giấy nhưng trở nên vô nghĩa nếu các thuộc tính được đưa vào quyết định **không đáng tin**. Nếu server tin `role="admin"` từ HTTP body, `ownerId` từ client, hoặc `tenantId` do một job không được xác minh tự khai, kẻ tấn công có thể thay dữ liệu đầu vào để làm policy trả `Permit`.

**Attribute trust** là việc xác định và bảo đảm **nguồn gốc, thẩm quyền, tính toàn vẹn, tính hiện hành và sự gắn kết ngữ cảnh của thuộc tính** trước khi dùng thuộc tính đó làm căn cứ cấp quyền. Đây là nền tảng để ABAC thật sự có tác dụng tại server, chứ không chỉ là phép so sánh điều kiện trong policy.

Sau bài học, bạn có thể:

1. Phân biệt thuộc tính **có mặt**, **hợp lệ về định dạng** và **đáng tin cho một quyết định authorization cụ thể**.
2. Phân loại nguồn cung cấp thuộc tính từ client, identity provider, PIP, database, service nội bộ, thiết bị và hạ tầng.
3. Kiểm chứng thuộc tính theo **provenance, integrity, authority, freshness, scope và binding**.
4. Xử lý thuộc tính thiếu, lỗi xác minh, stale cache, dữ liệu mâu thuẫn và thay đổi đồng thời theo hướng **fail closed**.
5. Thiết kế PDP/PEP sử dụng subject–action–resource–context có nguồn tin cậy, kèm ví dụ TypeScript.
6. Kiểm thử các cách giả mạo role, tenant, owner, trạng thái tài nguyên, MFA, IP, workload identity và payload job.

## 1. Tại sao thuộc tính là điểm yếu tiềm ẩn của ABAC?

Xét chính sách:

```text
Permit document:update nếu:
  subject.role == editor
  AND subject.tenantId == resource.tenantId
  AND resource.ownerId == subject.id
  AND resource.status == draft
Ngược lại: Deny
```

Chính sách này có vẻ hợp lý. Tuy nhiên, nếu handler xây yêu cầu đánh giá như sau:

```ts
// SAI: nhận dữ kiện quyết định quyền trực tiếp từ request body.
const input = {
  subject: {
    id: req.body.userId,
    role: req.body.role,
    tenantId: req.body.tenantId,
  },
  action: "document:update",
  resource: {
    id: req.params.documentId,
    tenantId: req.body.resourceTenantId,
    ownerId: req.body.ownerId,
    status: req.body.status,
  },
};
```

người gửi có thể tự khai mọi điều kiện `true`. PDP đánh giá chính sách một cách nhất quán nhưng trên **thông tin bị giả mạo**. Vấn đề nằm ở **đường thu thập và tin cậy thuộc tính**, không nhất thiết nằm trong cú pháp policy.

Thay vào đó, server phải xác định:

- **Subject ID:** từ session/credential đã được xác thực.
- **Role/membership:** từ nguồn phân quyền tin cậy, đúng tenant của tài nguyên.
- **Resource ID:** client được phép yêu cầu ID nhưng không tự chứng minh quyền với ID đó.
- **Owner, tenant, status:** từ bản ghi tài nguyên đáng tin cậy ở backend.
- **Context:** từ đồng hồ server, thông tin xác thực đã kiểm chứng, trạng thái phê duyệt hoặc nguồn có thẩm quyền tương ứng.

**Nguyên tắc cốt lõi:** dữ liệu có thể do client *đề nghị* hoặc *tham chiếu*, nhưng **không được tự trở thành bằng chứng cấp quyền** chỉ vì nó xuất hiện trong request.

## 2. Có dữ liệu không đồng nghĩa có thuộc tính đáng tin

Hãy phân biệt ba tầng:

| Tầng | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Presence** | Có một giá trị để sử dụng | Header `X-Tenant-Id: tenant-A` |
| **Validity** | Giá trị đúng kiểu, định dạng và phạm vi dữ liệu | `tenant-A` là một mã tenant hợp lệ |
| **Trustworthiness for authorization** | Giá trị được xác minh từ nguồn có thẩm quyền, đúng subject/resource/context và còn hiệu lực | Backend kiểm tra user đang có membership trong tenant A và tài nguyên thuộc A |

Một header `X-Tenant-Id` có thể hợp lệ về cú pháp nhưng **không có thẩm quyền xác nhận membership**. Một JWT được ký hợp lệ có thể chứa role đã bị thu hồi; chữ ký chứng minh token không bị sửa sau khi phát hành, **không tự chứng minh role đang còn hiệu lực tại thời điểm hiện tại**.

Cùng một trường dữ liệu cũng có thể đáng tin cho mục đích này nhưng **không đủ tin cậy cho mục đích khác**:

- `displayName` do người dùng tự nhập có thể phù hợp để hiển thị.
- `displayName` đó không nên được dùng để quyết định ai có quyền quản trị.
- `deviceName` có thể dùng cho tiện ích giao diện.
- `deviceName` không chứng minh thiết bị tuân thủ chính sách bảo mật.

**Độ tin cậy luôn gắn với yêu cầu cụ thể của policy**, không phải một nhãn “trusted/untrusted” vĩnh viễn cho mọi dữ liệu.

## 3. Bốn nhóm thuộc tính ABAC và nguồn tin cậy

| Nhóm | Ví dụ thuộc tính | Nguồn có thể có thẩm quyền | Rủi ro nếu lấy sai nguồn |
| --- | --- | --- | --- |
| **Subject** | `userId`, role, membership, department, account status | Session được xác thực; hệ thống IAM và kho membership/HR đã xác minh | Giả mạo admin hoặc dùng role tenant khác |
| **Action** | `document:read`, `document:update`, `report:export` | Handler/command được server chuẩn hóa | Client tự chọn action ít đặc quyền hơn để né kiểm tra |
| **Resource** | `tenantId`, `ownerId`, `classification`, `status`, ACL | Resource repository, storage metadata hoặc source-of-truth đã xác minh | Thay ID/owner/status để vượt quyền cấp đối tượng |
| **Environment/context** | Thời điểm, MFA/step-up, IP nguồn, device posture, approval | Đồng hồ server; authentication service; trusted proxy; service quản lý thiết bị/phê duyệt | Giả thông tin thiết bị, MFA, IP hoặc thời hạn |

Bảng này mô tả **nguồn có thể phù hợp**, không phải mọi giá trị lấy từ những hệ thống đó đều mặc định an toàn. Ví dụ HR có thẩm quyền về phòng ban nhưng có thể **không** là nguồn quyết định role truy cập cụ thể trong ứng dụng; hệ thống audit có thể biết ai đã truy cập nhưng không có quyền phê chuẩn membership hiện tại.

### Một thuộc tính có thể được sao chép qua nhiều hệ thống

```mermaid
flowchart LR
    I[Identity provider] -->|Claim đã ký| S[Session service]
    H[HR / Directory] -->|Thông tin phòng ban| M[Membership service]
    S --> P[Attribute resolver / PIP]
    M --> P
    R[Resource database] -->|Owner, tenant, status| P
    C[Client request] -->|ID mục tiêu, payload| E[PEP / Handler]
    E --> P
    P --> D[PDP: đánh giá chính sách]
    D -->|Permit/Deny| E
    E -->|Permit + guards| DB[Database / Service được bảo vệ]
```

Khi một claim hoặc thuộc tính di chuyển qua nhiều hệ thống, cần biết **ai phát hành ban đầu, ai có quyền thay đổi, bên nhận đã xác minh gì, phiên bản/thời gian nào và dùng được cho phạm vi nào**. Sao chép giá trị sang một service nội bộ không tự biến giá trị do client khai báo thành chứng cứ có thẩm quyền.

## 4. Sáu câu hỏi xác định mức độ tin cậy của thuộc tính

### 4.1. Provenance — nguồn gốc

Giá trị bắt nguồn từ đâu? Nó được đọc từ record chủ trong database, do identity provider phát hành, do một admin được ủy quyền duyệt hay chỉ do người gửi request nhập?

Ví dụ:

```text
role=teacher từ:
  A. req.body.role
  B. JWT claim đã kiểm tra chữ ký, issuer và audience
  C. Membership store hiện hành của tenant thuộc course
```

Nguồn A không thể làm căn cứ phân quyền. Nguồn B có thể xác nhận claim được phát hành hợp lệ nhưng có thể **stale**; nguồn C thường thích hợp hơn để xác minh membership hiện hành, miễn là store thật sự là nguồn có thẩm quyền và truy vấn đúng tenant.

### 4.2. Integrity — tính toàn vẹn

Có bằng chứng rằng dữ liệu không bị thay đổi trái phép trên đường truyền hoặc trong kho lưu không? Có thể là chữ ký số, mTLS, quyền truy cập DB, chữ ký message hoặc kiểm soát thay đổi. Tuy nhiên **tính toàn vẹn khác tính đúng đắn và thẩm quyền**.

Một message `isAdmin=true` được ký bởi service không có quyền cấp admin vẫn không phải quyết định phân quyền hợp lệ. Chữ ký chỉ giúp xác nhận thông điệp đến từ người giữ khóa tương ứng; phải đánh giá **người phát hành có quyền khẳng định thuộc tính đó không**.

### 4.3. Authority — thẩm quyền

Nguồn này có quyền phát biểu về thuộc tính cụ thể hay không?

| Thuộc tính | Nguồn có thẩm quyền phù hợp |
| --- | --- |
| User đã đăng nhập là ai | Authentication/session service sau khi xác minh token |
| User thuộc tenant nào, role gì | Membership/IAM có thẩm quyền tại tenant |
| Document thuộc tenant nào, status gì | Resource repository/source-of-truth |
| MFA hoàn thành khi nào | Authentication provider/session service xác minh |
| Phê duyệt xuất bản có hiệu lực không | Approval workflow service |
| Hệ thống đang ở thời điểm nào | Đồng hồ server đáng tin cậy |
| Job được phép làm thay ai | Hệ thống ủy nhiệm/authorization đã xác minh |

Một nguồn có thể đúng về thông tin nhân sự nhưng không được quyền quyết định thuộc tính resource. **Không có một nhà cung cấp thuộc tính luôn là nguồn có thẩm quyền cho mọi claim.**

### 4.4. Freshness — tính hiện hành

Thuộc tính được ghi nhận khi nào, có bị quá hạn hoặc bị thu hồi không? Quyền admin hoặc membership có thể thay đổi sau khi user nhận token. Status của tài liệu có thể đổi từ `draft` sang `published` ngay sau khi kiểm tra.

Với action nhạy cảm, policy cần định nghĩa:

- Thuộc tính nào bắt buộc cập nhật gần thời điểm đánh giá?
- Cache TTL hoặc phiên bản dữ liệu nào được chấp nhận?
- Có cơ chế invalidation khi role, owner, status và policy thay đổi không?
- Có cần kiểm tra lại tại điểm ghi/commit hay không?

Thời hạn cache **không tự là bảo đảm thu hồi** nếu hệ thống cần chặn tức thì.

### 4.5. Binding — gắn đúng chủ thể, đối tượng và yêu cầu

Một claim/ủy nhiệm có thể đúng nhưng **thuộc đối tượng khác**. Ví dụ token quyền `report:export` cho tenant A bị dùng để xuất dữ liệu tenant B; một kết quả PDP `Permit` của `doc-42` bị cache sai và tái dùng cho `doc-43`.

Phải gắn quyết định và thuộc tính với **subject, action, resource, tenant, điều kiện và thời hạn**. Không được tách rời rồi dùng trong một request khác chỉ vì tên role hoặc action trùng nhau.

### 4.6. Scope và semantics — phạm vi và ý nghĩa

`role=editor` có nghĩa gì và ở đâu? Role editor của tenant A không tương đương editor của tenant B. `approved=true` có thể là approval của bài học nhưng action cần approval của **toàn khóa học**. `MFA=true` có thể là một session từng dùng MFA, không chắc MFA còn mới theo yêu cầu “step-up trong 10 phút”.

Thuộc tính cần có **định nghĩa, namespace, kiểu dữ liệu, đơn vị đo và phạm vi áp dụng** nhất quán. Không dùng hai thuộc tính trùng tên nhưng khác ý nghĩa như thể tương đương.

## 5. Ranh giới tin cậy: client, gateway và server

Một request HTTP có thể chứa:

```http
PATCH /api/tenants/tenant-A/documents/doc-42
Authorization: Bearer <token>
X-User-Role: tenant_admin
X-Tenant-Id: tenant-A
X-MFA-Verified: true
Content-Type: application/json

{
  "ownerId": "u-17",
  "status": "draft",
  "title": "Bản sửa mới"
}
```

Các giá trị `X-User-Role`, `X-Tenant-Id`, `X-MFA-Verified` và thuộc tính đối tượng trong body đều có thể do client tạo. Một backend an toàn có thể dùng path tenant như **định danh mục tiêu**, nhưng phải xác minh:

- token/session thuộc principal nào;
- principal có membership/role hợp lệ trong tenant đó không;
- `doc-42` thực sự thuộc tenant nào;
- owner và status hiện tại là gì;
- MFA có xảy ra trong phiên tin cậy và còn đáp ứng yêu cầu policy không.

**Chỉ validate cú pháp header không chứng minh nội dung header đáng tin.**

### Nếu gateway thêm header danh tính?

Có hệ thống đặt reverse proxy/API gateway xác thực token rồi truyền `X-Authenticated-User` cho service. Điều này chỉ an toàn khi **gateway là ranh giới tin cậy được bảo vệ**: kết nối nội bộ xác thực, gateway xóa/ghi đè header cùng tên do client gửi, service không thể bị truy cập trực tiếp qua đường không tin cậy và có hợp đồng rõ về dữ liệu được chuyển tiếp.

Nếu không có những bảo đảm đó, kẻ tấn công có thể tự gửi header được dự kiến cho gateway. Dù gateway đã xác thực user, role/resource context nhạy cảm vẫn cần được lấy theo nguồn có thẩm quyền và cập nhật tương ứng.

## 6. Claims từ token: đã ký không đồng nghĩa đúng mọi thời điểm

Một JWT có thể chứa:

```json
{
  "iss": "https://identity.example.test",
  "aud": "learning-api",
  "sub": "u-17",
  "tenant_id": "tenant-A",
  "roles": ["editor"],
  "iat": 1795800000,
  "exp": 1795803600
}
```

Ví dụ trên chỉ minh họa dữ liệu claim; không coi đây là token đã được xác minh. Server phải kiểm tra **chữ ký/thuật toán được phép, issuer, audience, thời gian hiệu lực và các điều kiện áp dụng khác** trước khi dùng claim.

Sau đó vẫn cần hỏi:

1. `roles` do ai cấp, có thẩm quyền cho ứng dụng/tenant này không?
2. Role có thể bị thu hồi trước lúc token hết hạn không?
3. Token có bị dùng ngoài audience/phạm vi không?
4. Có cần xác minh membership hiện hành cho action nhạy cảm không?
5. Claim `tenant_id` biểu thị active tenant, tenant phát hành hay một danh sách membership? Policy phải hiểu đúng semantics.

Một token ký hợp lệ **không phải vé thông hành cho mọi resource**. Nếu tài nguyên thuộc tenant B, một claim editor của A không cho phép sửa B.

### Token role dài hạn và yêu cầu thu hồi

Nếu role bị gỡ lúc 10:00 nhưng JWT còn hạn đến 11:00, PEP **chỉ kiểm tra token** có thể tiếp tục chấp nhận quyền cũ. Tùy mức độ nhạy cảm, giải pháp gồm: kiểm tra membership server-side, session/permission version, token introspection, TTL ngắn và invalidation/thu hồi credential. Cần xác định rõ **độ trễ thu hồi được chấp nhận**; không khẳng định “thu hồi tức thì” nếu triển khai không hỗ trợ.

## 7. Thuộc tính của resource và quyền cấp đối tượng

Với endpoint `PATCH /documents/doc-42`, client có thể chỉ định `doc-42` nhưng không được tự khẳng định nó thuộc tenant A, owner là mình hay đang ở trạng thái draft.

Ví dụ source-of-truth:

```text
Document từ repository:
  id       = doc-42
  tenantId = tenant-A
  ownerId  = u-90
  status   = published
  version  = 18

Body client:
  ownerId  = u-17
  status   = draft
```

PDP phải đánh giá theo bản ghi từ repository: `ownerId=u-90` và `status=published`. Nếu dùng body, một user có quyền đọc có thể sửa owner/status giả để đạt điều kiện ABAC.

### BOLA/IDOR bắt nguồn từ thiếu binding

Một user có role editor trong tenant A có thể thay path `/documents/doc-42` thành ID `/documents/doc-99`. Nếu server chỉ xét role mà không tải tenant/owner của resource `doc-99`, user có thể truy cập đối tượng không thuộc quyền. **ID khó đoán không thay thế object-level authorization.**

Nên tải resource theo ID và ranh giới tenant đã xác minh, rồi kiểm tra điều kiện owner/assignment/trạng thái trên đúng resource. Với resource chưa tồn tại (create), kiểm tra trên **virtual resource/collection hoặc parent** đã được xác minh, không nhận tùy ý `ownerId`/`tenantId` từ body làm dữ kiện cấp quyền.

## 8. Context/environment: dữ liệu dễ bị hiểu nhầm nhất

Một số thuộc tính ngữ cảnh nhìn có vẻ khách quan nhưng vẫn có thể bị giả mạo hoặc lỗi thời.

| Thuộc tính | Cách thu thập an toàn hơn | Cạm bẫy |
| --- | --- | --- |
| Thời điểm đánh giá | Đồng hồ server đã đồng bộ | Tin `clientTimestamp` để xét hết hạn |
| MFA/step-up | Session/IdP đã xác minh, kèm thời điểm xác thực | Tin `mfa=true` trong body/header |
| IP thực tế | Kết nối socket hoặc thông tin từ **trusted reverse proxy** đã chuẩn hóa | Tin mọi `X-Forwarded-For` do client tự gửi |
| Thiết bị được quản lý | Attestation/posture từ hệ thống quản lý thiết bị có thẩm quyền | Tin user-agent hoặc tên thiết bị |
| Mức nhạy cảm của dữ liệu | Classification từ kho dữ liệu/metadata được quản lý | Tin `classification=public` do client đặt |
| Trạng thái phê duyệt | Workflow/approval service có thẩm quyền | Tin `approved=true` trong payload |
| Vị trí địa lý | Nguồn có độ tin cậy và sai số được đánh giá | Coi GPS client hoặc định vị IP là bằng chứng tuyệt đối |

### IP và proxy chain

Một header `X-Forwarded-For` có thể chứa nhiều IP; client thường có thể chèn giá trị nếu proxy không xử lý đúng. Server chỉ nên dùng thông tin forwarded từ **chuỗi proxy được cấu hình tin cậy**, có quy tắc trích IP thực rõ ràng; nếu không xác định được, không nên coi IP đó thỏa chính sách allowlist nhạy cảm.

### MFA gần đây khác “đã từng MFA”

Policy “phải hoàn tất MFA trong 10 phút” cần thời điểm xác thực đáng tin cậy từ session/authentication service và so với thời gian server. Một boolean `mfaVerified=true` không mang thông tin freshness; một claim xác thực cũ không chứng minh step-up gần đây.

### Không biến nguồn xác suất thành chứng cứ tuyệt đối

Định vị IP, device posture hoặc phân loại nội dung có thể có sai số và độ trễ. Nếu action nhạy cảm cần chứng cứ mạnh hơn những nguồn đó cung cấp, cần áp biện pháp bổ sung (xác thực mạnh, phê duyệt) hoặc từ chối an toàn theo policy; không tự nâng mức tin cậy chỉ vì API trả giá trị.

## 9. Contract cho PIP: không chỉ trả chuỗi thuộc tính

**Policy Information Point (PIP)** cung cấp dữ liệu cho PDP, nhưng cần có hợp đồng rõ về **nguồn và thời gian hiệu lực**. Một response mô hình có thể gồm:

```json
{
  "name": "membership.role",
  "value": "editor",
  "subjectId": "u-17",
  "tenantId": "tenant-A",
  "source": "membership-service",
  "observedAt": "2026-11-28T09:00:00Z",
  "version": "membership-rev-42"
}
```

Đây là cấu trúc minh họa, không phải định dạng ABAC chung. Các trường này **không tự tạo lòng tin** nếu được lấy nguyên từ một payload chưa xác minh. Service nhận phải xác thực nguồn/đường truyền, kiểm tra đối tượng gắn với attribute và quyền phát biểu của source.

### Một hợp đồng đáng tin cần nêu

- **Schema:** tên, kiểu, đơn vị, giới hạn giá trị, khả năng null/missing.
- **Authority:** service nào có quyền cung cấp thuộc tính.
- **Binding:** subject/resource/tenant nào được nhắc tới.
- **Temporal rules:** observed time, TTL, version và quy tắc stale.
- **Error semantics:** phân biệt `not found`, `not member`, timeout và lỗi hệ thống.
- **Conflict policy:** khi hai nguồn mâu thuẫn, nguồn nào là authoritative, hoặc phải dừng.
- **Auditability:** có thể truy vết source, policy version và reason mà không ghi dữ liệu nhạy cảm quá mức.

Không dùng chiến lược **“nguồn nào cho quyền thì chọn nguồn đó”** nếu các nguồn mâu thuẫn. Việc hợp nhất nhiều nguồn phải được định nghĩa trước, tránh mở quyền ngoài ý muốn.

## 10. Luồng PIP → PDP → PEP với dữ liệu đáng tin

Các bước điển hình:

1. **PEP** nhận command từ route và xác định action nghiệp vụ, ví dụ `document:update_content`.
2. Lớp authentication xác minh credential, xây principal có định danh đáng tin cậy.
3. Backend tìm resource theo ID và tenant, tải owner, trạng thái, version đáng tin.
4. **PIP/attribute resolver** lấy membership, role và quan hệ phân công từ source có thẩm quyền.
5. Xác minh freshness, binding, schema và ngữ nghĩa thuộc tính; thiếu thông tin thiết yếu thì không dựng một request giả “được phép”.
6. **PDP** đánh giá theo policy và context đúng phiên bản.
7. **PEP** chỉ thực hiện khi có `Permit` hợp lệ; áp field scope, row filter và nghĩa vụ bắt buộc.
8. Tại thao tác ghi, bảo vệ TOCTOU bằng transaction/guard; audit quyết định và kết quả thực tế.

### PDP không nên tự “đoán” dữ liệu khi thiếu

Một số lỗi nguy hiểm:

```ts
// Sai: role chưa tải được thì cấp quyền admin.
const role = membership?.role ?? "tenant_admin";

// Sai: thiếu thông tin owner thì coi là tài liệu của user.
const ownerId = document?.ownerId ?? actor.userId;

// Sai: không rõ status thì giả định draft.
const status = document?.status ?? "draft";

// Sai: nguồn role trả lỗi thì bỏ qua luôn điều kiện role.
if (rolesUnavailable || userHasEditorRole) {
  return "Permit";
}
```

Thiếu thuộc tính cần thiết không tự tạo quyền. Hệ thống phải phân biệt **Deny do chính sách** với **không thể đánh giá do hạ tầng lỗi**, nhưng cả hai đều **không được thực hiện thao tác có bảo vệ** khi thiếu Permit đáng tin cậy.

## 11. Ví dụ TypeScript: tách dữ liệu request khỏi thuộc tính được xác minh

Giả sử chính sách: chỉ editor có membership đang hoạt động trong **tenant chứa tài liệu** mới được sửa nội dung bản nháp mà họ sở hữu. Với nghiệp vụ đòi hỏi phân công theo từng tài liệu hoặc trường hợp nhạy cảm hơn, cần bổ sung kiểm tra assignment, MFA/approval tương ứng.

### 11.1. Types và source-of-truth

```ts
type Role = "viewer" | "editor" | "tenant_admin";

type VerifiedSession = {
  userId: string;
  sessionId: string;
  // Được xây sau khi xác minh credential/session, không lấy body.
};

type Membership = {
  userId: string;
  tenantId: string;
  role: Role;
  active: boolean;
  revision: number;
};

type Document = {
  id: string;
  tenantId: string;
  ownerId: string;
  status: "draft" | "published";
  version: number;
};

type AuthzInput = {
  subject: {
    userId: string;
    tenantId: string;
    role: Role;
  };
  action: "document:update_content";
  resource: Document;
  context: {
    evaluatedAtMs: number;
    membershipRevision: number;
  };
};

type Decision = { effect: "Permit" } | { effect: "Deny" };
```

`VerifiedSession` chỉ được tạo bởi lớp authentication sau xác minh. `Membership` do repository membership trả về, còn `Document` do repository tài nguyên trả về. Các kiểu TypeScript **không tự xác minh nguồn dữ liệu**: vẫn cần ranh giới trust ở runtime, kiểm soát database/service và xác thực input.

### 11.2. Resolver xác minh binding và lấy thuộc tính

```ts
// Các repository và request là interface minh họa.
// req.params.documentId và req.params.tenantId là ĐÍCH YÊU CẦU,
// không phải bằng chứng user có quyền.
async function resolveUpdateAuthzInput(
  session: VerifiedSession,
  requestedTenantId: string,
  documentId: string,
): Promise<AuthzInput | null> {
  const doc = await documentRepo.findById(documentId);
  if (!doc) return null;

  // Resource authoritative, không tin tenant trong body.
  if (doc.tenantId !== requestedTenantId) return null;

  const membership = await membershipRepo.findByUserAndTenant(
    session.userId,
    doc.tenantId,
  );
  if (!membership || !membership.active) return null;

  // Không cho phép ghép nhầm membership của user/tenant khác.
  if (
    membership.userId !== session.userId ||
    membership.tenantId !== doc.tenantId
  ) {
    return null;
  }

  return {
    subject: {
      userId: session.userId,
      tenantId: membership.tenantId,
      role: membership.role,
    },
    action: "document:update_content", // Server quyết định.
    resource: doc,
    context: {
      evaluatedAtMs: Date.now(),        // Thời gian từ server.
      membershipRevision: membership.revision,
    },
  };
}
```

Trong code minh họa, `doc` và `membership` đến từ repository tin cậy, có hợp đồng về dữ liệu. Triển khai thực tế phải phân biệt **không tìm thấy**, **không có membership** và **repository/PIP gặp sự cố** để phản hồi/audit phù hợp; lỗi kỹ thuật không được tự chuyển thành `Permit`.

### 11.3. PDP chỉ đánh giá thông tin đã được xác minh

```ts
function decideDocumentUpdate(input: AuthzInput): Decision {
  const { subject, action, resource } = input;

  if (action !== "document:update_content") {
    return { effect: "Deny" };
  }

  if (
    subject.tenantId !== resource.tenantId ||
    subject.role !== "editor" ||
    resource.ownerId !== subject.userId ||
    resource.status !== "draft"
  ) {
    return { effect: "Deny" };
  }

  return { effect: "Permit" };
}
```

Chức năng này không biết dữ liệu ban đầu đến từ client hay backend. **Điểm đảm bảo trust là resolver và các repository/authentication boundary trước đó**; nếu gọi PDP với đối tượng do client tự tạo thì policy vẫn có thể bị đánh lừa.

### 11.4. PEP áp quyết định và bảo vệ điểm ghi

```ts
async function updateDocumentContent(
  req: RequestContext,
  res: ResponseContext,
) {
  // Hàm bắt buộc xác thực token/session và không tự tin role claim.
  const session = await authn.requireVerifiedSession(req);
  if (!session) return res.sendStatus(401);

  const patch = validateContentPatch(req.body);
  // Chỉ cho title/description; cấm ownerId, tenantId, status.
  if (!patch.ok) return res.sendStatus(400);

  let input: AuthzInput | null;
  try {
    input = await resolveUpdateAuthzInput(
      session,
      req.params.tenantId,
      req.params.documentId,
    );
  } catch {
    await auditAuthzFailure(req, "ATTRIBUTE_SOURCE_UNAVAILABLE");
    return res.sendStatus(503); // Không ghi dữ liệu.
  }

  if (!input) return res.sendStatus(404);

  const decision = decideDocumentUpdate(input);
  if (decision.effect !== "Permit") {
    await auditAuthzDenial(req, "document:update_content");
    return res.sendStatus(403);
  }

  // Hợp đồng bắt buộc: repository phải tái kiểm tra role,
  // membership revision/current status, owner, tenant và version
  // trong transaction hoặc guard nhất quán với thay đổi grant.
  const outcome = await documentRepo.updateContentWithAuthzGuards({
    actorId: session.userId,
    action: "document:update_content",
    tenantId: input.resource.tenantId,
    documentId: input.resource.id,
    expectedVersion: input.resource.version,
    expectedMembershipRevision: input.context.membershipRevision,
    patch: patch.value,
  });

  if (outcome === "forbidden") return res.sendStatus(403);
  if (outcome === "conflict") return res.sendStatus(409);
  if (outcome !== "updated") return res.sendStatus(503);

  await auditAuthzApplied(req, "document:update_content");
  return res.sendStatus(204);
}
```

**Lưu ý quan trọng:** tên hàm `updateContentWithAuthzGuards` hoặc việc truyền `expectedMembershipRevision` không tự bảo đảm an toàn. Repository phải thực sự xác minh quyền hiện hành và các điều kiện tài nguyên trong cơ chế giao dịch thích hợp. Nếu dữ liệu từ các nguồn riêng không thể đọc cùng transaction, cần định nghĩa rõ độ nhất quán, cơ chế version/lease hoặc tái xác minh tại điểm thực thi.

Ví dụ trên chọn cách từ chối `404` khi không có resource/membership để tránh lộ thông tin; một API khác có thể dùng `403` sau khi xác minh tài nguyên. **Điều phải giữ là không ghi hay trả dữ liệu vượt quyền**, đồng thời phân biệt lỗi PIP/DB trên đường quan sát nội bộ.

## 12. Freshness, cache và lỗi TOCTOU

Có hai loại stale đáng chú ý:

1. **Stale trước PDP:** PIP/cache trả role, owner, status hoặc policy cũ; quyết định tính trên dữ liệu đã lỗi thời.
2. **Stale sau PDP:** thông tin đúng ở thời điểm kiểm tra nhưng thay đổi **trước khi thao tác thật được thực hiện**.

Ví dụ:

```text
t0: An là editor của tenant A, doc-42 ở draft và owner=An.
t1: PDP trả Permit cho document:update_content.
t2: Admin thu hồi editor hoặc người khác publish doc-42.
t3: Request ban đầu ghi nội dung, không kiểm tra lại điều kiện.
```

Đây là lỗi **time-of-check/time-of-use (TOCTOU)**. Một guard SQL có thể giữ các điều kiện resource:

```sql
UPDATE documents
SET title = :new_title,
    version = version + 1
WHERE id = :document_id
  AND tenant_id = :verified_tenant_id
  AND owner_id = :verified_actor_id
  AND status = 'draft'
  AND version = :expected_document_version;
```

Đoạn SQL trên **chưa chứng minh membership/role hiện hành**. Chúng phải được kiểm tra thêm trong cùng mô hình nhất quán của transaction hoặc qua chứng cứ ủy quyền còn hiệu lực. Không nên phát event thành công khi số hàng cập nhật bằng 0 hoặc guard quyền thất bại.

### Cache attribute không chỉ cần TTL

Cache cần được thiết kế theo:

- Subject, tenant và resource mà thuộc tính mô tả.
- Action/context nếu kết quả cache là quyết định authorization.
- Phiên bản membership, owner/status, classification hoặc policy khi liên quan.
- Thời hạn và chiến lược invalidation khi role/grant/assignment đổi.
- Hành vi khi cache hết hạn nhưng PIP/PDP không khả dụng.

Cache key bỏ tenant có thể khiến role editor ở A bị dùng cho B. Cache thiếu resource ID có thể cho `Permit` ở `doc-42` bị dùng nhầm cho `doc-43`. Cache không theo version có thể dùng role đã thu hồi.

**Không biến lỗi cache/mất kết nối thành “role=admin” hoặc “Permit theo bản cũ vô thời hạn”.** Với action nhạy cảm, fail closed và báo lỗi dịch vụ phù hợp thường an toàn hơn.

## 13. Mâu thuẫn thuộc tính, dữ liệu thiếu và quyết định không xác định

Một yêu cầu có thể nhận thông tin mâu thuẫn:

```text
Request path:        tenant-A
Document repository: tenant-B
Membership service:  user-17 là editor tenant-A
```

Không được “chọn tenant A vì client yêu cầu” để làm cho phép so sánh khớp. Tài liệu thuộc B, còn quyền editor của user ở A không cấp quyền sửa B. PEP phải từ chối/che giấu tài nguyên và không ghi.

Ví dụ khác: identity provider nói user có role `editor`, membership store hiện hành nói user đã bị thu hồi. Nếu policy quy định membership store là nguồn có thẩm quyền cho role hiện hành, phải theo dữ liệu đó. Nếu hai nguồn cùng được công nhận nhưng không có quy tắc hợp nhất an toàn, **không tự chọn nguồn cho phép**.

### Phân biệt ba trạng thái dữ liệu

| Tình trạng | Ý nghĩa | Xử lý minh họa |
| --- | --- | --- |
| Thuộc tính tồn tại, chứng minh không đủ quyền | Role `viewer` khi yêu cầu cập nhật | `Deny` |
| Không có thuộc tính bắt buộc | Không xác minh được membership/resource owner | Không cấp quyền; có thể `Deny` hoặc lỗi theo hợp đồng |
| Nguồn thuộc tính không khả dụng | PIP timeout, DB lỗi, chữ ký invalid | Không thực thi; có thể trả `503`/lỗi thích hợp |

Một số policy engine có quyết định `Permit`, `Deny`, `NotApplicable`, `Indeterminate`. PEP phải chỉ cho phép khi có **Permit hợp lệ theo policy combining**, kèm các obligations được thực hiện. `NotApplicable` hoặc `Indeterminate` không phải căn cứ cho phép.

## 14. Thực thi ở nhiều đường: REST, GraphQL, worker và service nội bộ

Nguồn thuộc tính có thể thay đổi theo đường vào, nhưng chính sách cuối cùng phải giữ cùng ranh giới quyền.

| Đường thực thi | Thuộc tính dễ bị tin sai | Yêu cầu bảo vệ |
| --- | --- | --- |
| REST/HTTP | `role`, `ownerId`, `tenantId` trong body/header | Gắn action ở server, lấy role/resource từ backend |
| GraphQL | Argument của mutation, nested resolver, alias field | Kiểm tra action/resource/field ở resolver hoặc domain service |
| WebSocket | Dữ liệu role gửi ở message, session cũ | Xác thực kết nối và kiểm tra action/resource của message nhạy cảm |
| Worker/queue | `actorId`, `tenantId`, `isAuthorized` trong job payload | Xác minh nguồn job, ủy nhiệm, TTL và phạm vi dataset |
| RPC nội bộ | Header `actingForUser`, service name | Xác thực workload và quyền hành động thay user |
| File download | ID export và signed URL | Giới hạn owner/tenant/TTL/capability, không tự tin ID |
| Database query | Tenant filter do client cung cấp | Dùng context tenant đã xác minh và row/field guards |

### Job đã được phép lúc enqueue có còn được chạy sau khi thu hồi?

Không nên giả định có. Một job có thể vào queue lúc người dùng còn quyền nhưng chạy sau khi role bị thu hồi. Hệ thống phải chọn quy tắc:

- Worker **đánh giá lại** quyền actor và scope khi chạy; hoặc
- Sử dụng **ủy nhiệm/capability có giới hạn, được bảo vệ tính toàn vẹn và còn hiệu lực** nếu nghiệp vụ cho phép tiếp tục; hoặc
- Hủy những job bị ảnh hưởng theo chính sách thu hồi.

Dù mô hình nào, worker vẫn phải giữ ranh giới tenant, hàng/cột và action. Service account có quyền hạ tầng rộng không phải lý do để bỏ qua authorization của người ủy nhiệm (**confused deputy**).

## 15. Độ tin cậy của attribute được quản trị như một policy

Attribute trust không chỉ nằm trong code resolver. Cần quản trị **định nghĩa, nguồn và người được thay đổi** thuộc tính.

Ví dụ thuộc tính `course.approvalState` chỉ nên cập nhật qua workflow phê duyệt hợp lệ. Nếu giảng viên được sửa nội dung có thể trực tiếp gửi `approvalState="approved"` vào PATCH, thì dù PDP lấy trạng thái từ database, dữ liệu đó vẫn có thể bị “đầu độc” từ đường ghi thiếu authorization.

Điều này dẫn đến hai nguyên tắc bổ sung:

1. **Bảo vệ cả đường ghi thuộc tính**: role, ACL, ownership, approval, classification và tenant mapping phải có action riêng và quyền quản trị đúng.
2. **Không coi database luôn đúng về thẩm quyền**: dữ liệu có thể đã bị nhập sai hoặc bị thay đổi từ đường không kiểm soát; cần provenance/audit và cơ chế sửa lỗi.

### Thay đổi attribute source cần review

Nếu hệ thống thay membership source từ database sang claim token, đó là **thay đổi bảo mật**, không chỉ thay implementation. Cần đánh giá stale window, revocation, issuer/role semantics, binding tenant và kiểm thử. Tương tự, đổi nguồn MFA từ session sang một header mới cần bảo đảm header được phát hành và bảo vệ đúng ranh giới.

### Trusted attribute không có nghĩa bất biến

Một thuộc tính có thể được cập nhật hợp pháp: user chuyển nhóm, document đổi owner, course được duyệt hoặc khóa học chuyển tenant theo quy trình. Nguồn có thẩm quyền phải hỗ trợ phiên bản/thời gian để các consumer nhận ra thay đổi, và mọi quyết định authorization phải tuân theo thời điểm hiệu lực đã định.

## 16. Các kiểu tấn công và sai sót điển hình

### 16.1. Role spoofing

Client gửi `role=tenant_admin` để được quyền `membership:assign_role`. **Khắc phục:** chỉ dùng role từ nguồn IAM/membership được xác minh, đúng tenant và thời hạn.

### 16.2. Tenant spoofing

Client thay `X-Tenant-Id` hoặc path tenant để dùng role của tenant A trên resource của tenant B. **Khắc phục:** kiểm tra đồng thời principal membership, tenant nguồn của resource và action.

### 16.3. Owner/status spoofing

Client gửi `ownerId=me` hoặc `status=draft` để sửa bản ghi thuộc người khác hoặc đã xuất bản. **Khắc phục:** lấy thuộc tính resource từ repository tin cậy và giới hạn field cập nhật.

### 16.4. Stale claim/permission cache

Role bị thu hồi nhưng JWT/cache còn `editor`. **Khắc phục:** chính sách TTL, permission revision, introspection hoặc kiểm tra hiện hành cho action nhạy cảm.

### 16.5. Spoofing MFA và device posture

Client gửi `mfaVerified=true` hoặc `deviceCompliant=true`. **Khắc phục:** lấy bằng chứng từ authentication/MDM service có thẩm quyền; kiểm tra thời điểm và scope.

### 16.6. Forged forwarded headers

Client trực tiếp gửi `X-Forwarded-For: 10.0.0.1` để giả IP nội bộ. **Khắc phục:** chỉ tin forwarded chain từ proxy được cấu hình, tránh dựa vào IP như tín hiệu duy nhất cho quyền nhạy cảm.

### 16.7. Attribute collision hoặc semantic mismatch

Cùng tên `role` nhưng ở một service là role phòng ban, ở service khác là role quyền truy cập. **Khắc phục:** namespace rõ ràng và mapping được review; không tự coi tương đương.

### 16.8. Confused deputy qua queue

Worker có quyền đọc toàn hệ thống thực hiện job do người dùng quyền yếu tạo, chỉ vì payload chứa `isAuthorized=true`. **Khắc phục:** xác minh chứng cứ ủy nhiệm và giữ scope dữ liệu tại worker.

### 16.9. Dữ liệu có thẩm quyền nhưng bị ô nhiễm

Một endpoint cập nhật profile vô tình cho sửa `tenantId` hoặc `role` trong database. PDP lấy từ DB nhưng dữ liệu đã bị sửa trái phép. **Khắc phục:** hạn chế write path, input allowlist, giao dịch có guard và audit các trường ảnh hưởng quyền.

### 16.10. Fail open khi source lỗi

PIP timeout và service tự gán role `editor` để đảm bảo trải nghiệm. **Khắc phục:** phân biệt lỗi kỹ thuật với thiếu quyền; không thực hiện thao tác khi chưa có Permit hợp lệ.

## 17. Audit và khả năng giải thích quyết định

Một bản ghi audit phù hợp nên giúp trả lời:

- **Ai** yêu cầu hành động?
- **Action** và **resource/tenant** nào đã được dùng?
- Chính sách/phiên bản nào trả quyết định?
- Những thuộc tính quan trọng đến từ **nguồn có thẩm quyền nào**, với version và mức hiện hành nào?
- PEP đã **thực thi, từ chối hay gặp xung đột** khi thao tác?

Ví dụ:

```json
{
  "timestamp": "2026-11-28T09:30:00Z",
  "actorId": "u-17",
  "action": "document:update_content",
  "tenantId": "tenant-A",
  "resourceId": "doc-42",
  "attributeSources": {
    "subject.role": "membership-service",
    "resource.ownerId": "document-repository",
    "resource.status": "document-repository"
  },
  "membershipRevision": 42,
  "resourceVersion": 18,
  "policyVersion": "abac-v9",
  "authorizationDecision": "Deny",
  "reasonCode": "NOT_RESOURCE_OWNER",
  "executionOutcome": "NotExecuted",
  "traceId": "req-xyz"
}
```

Đây là mẫu minh họa. Audit nên ghi **tên nguồn/version** khi hữu ích, không cần sao chép token, mật khẩu, secret hoặc toàn bộ thuộc tính cá nhân. Log cần được kiểm soát quyền đọc, bảo vệ tính toàn vẹn và lưu giữ theo chính sách.

Một lỗi PIP gây `Indeterminate` cần được phân biệt với `Deny` vì người dùng thực sự thiếu quyền. Tương tự, nếu PDP trả `Permit` nhưng transaction bị xung đột do resource đổi trạng thái, audit cần ghi **Permit + Conflict**, không báo như thể đã ghi thành công.

## 18. Kiểm thử Attribute trust từ nguồn đến điểm thực thi

Kiểm thử PDP theo giá trị đúng là **cần nhưng chưa đủ**. Cần kiểm tra cả đường thu thập thuộc tính và đường thực thi trên server.

### 18.1. Ma trận tình huống

| Tình huống | Thuộc tính bị tác động | Kỳ vọng |
| --- | --- | --- |
| Editor A sửa bản nháp mình sở hữu tại A | Role, tenant, owner, status đều đáng tin | Có thể `Permit` |
| Viewer A tự gửi `role=editor` | Role từ body | `Deny`; không cập nhật |
| Editor A thay `tenantId=B` trong body | Tenant client khai báo | `Deny` nếu resource thuộc B hoặc không có membership B |
| Editor A tự gửi `ownerId=me` | Owner trong body | Không được thay owner của resource; từ chối thao tác trái quyền |
| Editor A gửi `status=draft` trong khi DB là published | Status client khai báo | `Deny` |
| Role đã bị thu hồi, token cũ còn `editor` | Freshness membership | Từ chối theo cam kết hiệu lực thu hồi |
| PIP membership timeout | Thiếu thuộc tính thiết yếu | Không thực thi, lỗi dịch vụ phù hợp |
| Resource repo trả tenant khác path | Binding resource/tenant | Không dùng membership tenant A cho B |
| Client gửi `X-MFA-Verified=true` | Context MFA chưa tin cậy | Không coi là bước xác thực mạnh |
| Client giả `X-Forwarded-For` | Context IP | Không dựa vào header không tin cậy |
| GraphQL nested resolver đọc field nhạy cảm | Field + subject/resource binding | Không trả field ngoài quyền |
| Worker nhận `isAuthorized=true` với tenant B | Ủy nhiệm và scope job | Không truy vấn dữ liệu tenant B |
| Status/role đổi giữa check và commit | Freshness tại điểm ghi | Guard không commit trái quyền |
| Chính sách/nguồn dữ liệu mâu thuẫn | Provenance và authority | Không tự chọn kết quả mở quyền |

### 18.2. Unit test cho resolver và PDP

Ví dụ pseudocode:

```text
Given: session xác thực user u-17
And:   documentRepo trả doc-42 tenant A owner u-17 status draft
And:   membershipRepo trả editor của u-17 trong tenant A
When:  resolveUpdateAuthzInput(u-17, tenant A, doc-42)
Then:  input có owner/status/role từ backend
And:   action được cố định là document:update_content
And:   decideDocumentUpdate(input) là Permit

Given: membershipRepo trả viewer
When:  client gửi role=editor trong body
Then:  resolver không thay role từ client
And:   decideDocumentUpdate(input) là Deny

Given: documentRepo trả doc-99 thuộc tenant B
When:  client yêu cầu doc-99 dưới tenant A
Then:  resolver không dựng input cho phép

Given: membershipRepo timeout
When:  server kiểm tra quyền cập nhật
Then:  không tạo fake membership editor
And:   PEP không ghi dữ liệu
```

### 18.3. Integration test cho PEP và điểm ghi

Gửi request thật qua REST/GraphQL/job và xác minh:

1. **Database:** không thay đổi row, owner, status, tenant hoặc version khi bị từ chối.
2. **Event/side effects:** không phát `DocumentUpdated`, không enqueue job, không gửi thông báo trái phép.
3. **Response:** không trả dữ liệu khác tenant hoặc field nhạy cảm.
4. **Audit:** có source, decision/outcome và trace phù hợp mà không log secret.
5. **Cache:** thay role hoặc owner khiến quyết định cũ không bị tái dùng sai theo cam kết thời gian.
6. **Fault injection:** PDP/PIP/DB timeout không khiến code fallback sang `Permit`.
7. **Proxy boundary:** client không thể tự gửi header đại diện cho gateway để trở thành user khác.
8. **Concurrency:** kiểm thử role bị thu hồi hoặc resource chuyển draft→published trước khi ghi.

Đặc tả quan trọng:

```text
Given: user u-17 là editor tenant A, doc-42 là draft do u-17 sở hữu
And:   API đã xác minh thuộc tính và PDP trả Permit
When:  role của u-17 bị thu hồi trước transaction ghi
Then:  update guard không commit khi chính sách yêu cầu thu hồi có hiệu lực
And:   không phát event DocumentUpdated

Given: người dùng chỉ có role viewer trong tenant A
When:  gọi API với header X-User-Role: tenant_admin
Then:  server không coi header là chứng cứ
And:   request bị từ chối nếu action yêu cầu admin

Given: worker có DB credential đọc nhiều tenant
When:  message chứa tenantId=tenant-B nhưng actor chỉ có ủy nhiệm A
Then:  worker không xuất dữ liệu tenant B
And:   audit ghi nhận job bị từ chối
```

**Tiêu chí thành công:** không chỉ unit test `role == editor`, mà phải chứng minh thuộc tính đáng tin đi đến PDP/PEP và truy cập trái quyền **thực sự bị chặn**.

## 19. Bài tập thực hành: bản đồ nguồn tin cậy cho nền tảng đào tạo

Một sản phẩm có các chức năng:

- `course:update_content`: giảng viên được phân công sửa bản nháp đúng tenant.
- `course:publish`: người xuất bản công bố khóa học đã được phê duyệt.
- `membership:assign_role`: tenant admin chỉ gán role thấp cho thành viên đúng tenant.
- `report:export`: analyst được xuất dữ liệu trong tenant với những field đã duyệt.

Hệ thống nhận request từ web/mobile, dùng identity provider phát JWT, có membership store, course database, approval workflow và queue worker.

Hãy thực hiện:

1. **Lập bảng thuộc tính ABAC:** với mỗi action, liệt kê subject, action, resource, context và nguồn có thẩm quyền.
2. **Xác định trust boundary:** trường nào client chỉ được đề nghị (ID, payload), trường nào phải lấy/kiểm chứng từ backend?
3. **Thiết kế role/membership source:** JWT chứa role cũ trong 30 phút nhưng admin có thể thu hồi ngay; chọn phương án kiểm tra hiệu lực cho admin action.
4. **Thiết kế resource check:** khóa học có `tenantId`, `ownerId`, `status`, `approval`; xác định cách chống thay ID, tenant và trạng thái.
5. **Thiết kế PIP contract:** version, freshness, error, authority, binding cho membership và approval.
6. **Thiết kế PEP:** khi PIP không khả dụng, khi policy `NotApplicable`, khi cache stale và khi transaction ghi xảy ra sau khi role bị thu hồi.
7. **Kiểm thử:** viết ít nhất tám test bao gồm giả role, giả MFA, forged forwarded IP, tenant mismatch, old JWT, job sai tenant, thiếu owner và TOCTOU.
8. **Audit:** đề xuất bản ghi giải thích source, phiên bản thuộc tính, quyết định và kết quả thực thi.

**Tự đánh giá:** Một user gửi `{"role":"publisher","approved":true}`, backend kiểm tra điều kiện ABAC rồi cho phép xuất bản khóa học dù source-of-truth cho biết user chỉ là viewer và course chưa approved. Lỗi nằm ở đâu? **PDP nhận thuộc tính không có thẩm quyền**. Cần xây input từ principal, membership và approval được kiểm chứng; PEP phải chặn khi không có `Permit` hợp lệ dựa trên các thuộc tính đó.

## Ghi nhớ

**Attribute trust là điều kiện tiên quyết để ABAC đáng tin cậy.** Không đủ để viết policy so sánh `role`, `tenantId`, `ownerId` hoặc `mfaVerified`; phải biết **ai cung cấp thuộc tính, nguồn có thẩm quyền hay không, dữ liệu có nguyên vẹn, còn hiệu lực và gắn đúng subject–action–resource–context không**. Token đã ký, header nội bộ, cache hay database chỉ đáng tin **trong phạm vi và theo hợp đồng được xác minh**. Thiết kế đúng kết hợp PIP quản lý nguồn thuộc tính, PDP ra quyết định, PEP chặn tại server và guard ở điểm ghi, cùng cơ chế fail closed, audit và kiểm thử giả mạo/stale/TOCTOU. Khi thuộc tính sai hoặc thiếu, một quyết định `Permit` không có căn cứ sẽ gây truy cập trái quyền dù biểu thức ABAC nhìn có vẻ chính xác.

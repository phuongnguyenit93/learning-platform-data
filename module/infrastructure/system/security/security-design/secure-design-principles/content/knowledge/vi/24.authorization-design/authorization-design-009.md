# Ủy quyền có thời hạn

## 1. Một quyền tạm thời trở thành quyền vĩnh viễn như thế nào?

Một nền tảng học tập cần cho giảng viên thỉnh giảng xem bảng điểm của lớp `course-42` trong một tuần để hỗ trợ đánh giá. Quản trị viên tạo quyền:

```json
{
  "userId": "teacher-temp",
  "role": "grade-reviewer",
  "courseId": "course-42",
  "expiresAt": "2027-01-15T00:00:00Z"
}
```

Giao diện quản trị hiển thị “Quyền hết hạn ngày 15/01”. Nhưng backend chỉ kiểm tra `role=grade-reviewer`, bỏ qua `expiresAt`. Một worker đã được xếp hàng trước ngày hết hạn vẫn tiếp tục xuất toàn bộ bảng điểm sau ngày đó. Một link tải báo cáo được ký có thời hạn dài hơn quyền của người tạo. Trong khi đó, cache quyền của API không có cơ chế hết hạn.

**Một trường `expiresAt` không tự biến quyền thành có thời hạn.** Chỉ khi mọi đường sử dụng quyền đều kiểm tra hiệu lực đúng thời điểm, và những năng lực phát sinh không sống lâu hơn giới hạn được phép, hệ thống mới thực sự hạn chế được quyền tạm thời.

**Ủy quyền có thời hạn** (*time-bound authorization/delegation*) là thiết kế trong đó một chủ thể được trao **một tập hành động có phạm vi xác định, có điểm bắt đầu/kết thúc rõ và có quy tắc thu hồi**, thay vì nhận đặc quyền vô hạn. Tính có thời hạn phải được thể hiện ở cả **cấp quyền, đánh giá quyền, sử dụng quyền và chấm dứt quyền**.

Bài học thuộc chương **Authorization design** của module `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES`. Chủ đề áp dụng các nguyên tắc **đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu, xử lý lỗi an toàn, xác định ranh giới tin cậy và giảm bề mặt tấn công** ngay từ quyết định kiến trúc trước triển khai.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **ủy quyền có thời hạn**, **token hết hạn**, **session hết hạn**, **phân công công việc** và **quyền thường trực**.
2. Thiết kế grant có `subject`, `action`, `resource`, `scope`, `issuer`, `notBefore`, `expiresAt`, lý do và trạng thái thu hồi.
3. Ràng buộc quyền được ủy quyền không rộng hơn, không dài hơn **thẩm quyền của bên cấp** theo chính sách.
4. Chọn cách kiểm tra quyền cho HTTP request, job/queue, WebSocket, API nội bộ, file download và truy vấn dữ liệu.
5. Giải thích giới hạn của JWT, token ký, pre-signed URL, cache, clock skew và cơ chế thu hồi.
6. Lập ma trận kiểm thử expiry, revocation, scope, thời điểm, TOCTOU và các tình huống fail-secure.

## 2. Phân biệt quyền, credential, session và capability

Những khái niệm dưới đây liên quan nhưng không đồng nhất:

| Khái niệm | Thể hiện | Điều không được suy ra |
| --- | --- | --- |
| **Authorization grant** | Quyền thực hiện action trong resource/scope và khoảng thời gian | Chỉ cần có bản ghi là mọi API sẽ kiểm tra đúng |
| **Authentication credential** | Mật khẩu, certificate, bearer token, key | Xác thực thành công nghĩa là được phép mọi action |
| **Session** | Phiên đăng nhập có vòng đời riêng | Session còn sống nghĩa là mọi delegated grant còn sống |
| **Access token** | Bằng chứng để API xác minh identity/scope theo giao thức | Token chưa hết hạn nghĩa là quyền đã được cấp không thể bị thu hồi |
| **Refresh token** | Cơ chế nhận credential mới theo policy | Tự động gia hạn một grant đã hết hạn |
| **Capability** | Bằng chứng có thể dùng để thực hiện năng lực cụ thể | Chỉ cần có chuỗi là không cần xét audience/scope/expiry |
| **Pre-signed URL** | URL mang quyền truy cập tài nguyên có giới hạn theo chữ ký/chính sách | Có thể luôn thu hồi tức thời sau khi phát |
| **Job authorization** | Thẩm quyền để thực hiện công việc bất đồng bộ | Job tạo trước hạn được thực thi vô thời hạn |

Ví dụ, giảng viên thỉnh giảng có session còn hiệu lực vào ngày 16/01 nhưng quyền xem lớp đã hết hạn lúc `2027-01-15T00:00:00Z`. API phải từ chối xem lớp nếu không có một căn cứ quyền khác hợp lệ. Ngược lại, user có thể còn quyền xem lớp nhưng access token đã hết hạn và cần xác thực/nhận token mới theo giao thức.

**Time-bound authorization giới hạn năng lực nghiệp vụ; TTL của credential chỉ là một trong các công cụ có thể hỗ trợ.**

## 3. Tại sao quyền nên có hạn?

### 3.1. Giảm thời gian một quyền bị lạm dụng

Một role quản trị để hỗ trợ sự cố nếu để thường trực sẽ mở ra cơ hội sử dụng sai trong nhiều tháng. Quyền có thời gian ngắn giới hạn **cửa sổ rủi ro**, đặc biệt khi tài khoản hoặc token bị lộ.

### 3.2. Làm đúng mục đích ủy quyền

Người được mời chấm một đợt kiểm tra không tự có quyền xem bài nộp của kỳ sau. Một grant rõ thời gian làm mục đích và điểm kết thúc có thể kiểm toán.

### 3.3. Giảm tài khoản và quyền bị bỏ quên

Nhà thầu, giảng viên thỉnh giảng, người ứng cứu sự cố hoặc dịch vụ thử nghiệm có thể hoàn thành công việc rồi rời hệ thống. Grant tự hết hiệu lực giúp giảm **standing privilege** và phụ thuộc vào việc con người nhớ thu hồi thủ công.

### 3.4. Giới hạn hệ quả của delegation

Một service nhận năng lực xuất báo cáo một lớp trong 10 phút không nên tự tạo URL hoặc token có quyền đọc mọi trường trong 30 ngày.

### 3.5. Hỗ trợ quy trình phê duyệt

Quyền cao có thể chỉ được cấp khi có yêu cầu, phê duyệt, lý do, phạm vi và hạn dùng rõ (**just-in-time access**, hoặc JIT access), giúp giữ mặc định là ít quyền.

**Giới hạn:** TTL ngắn chỉ giảm thời gian, không tự sửa policy sai, thiếu object-level authorization, token bị lộ ngay lập tức, hay hệ thống không kiểm tra expiry.

## 4. Cấu trúc của một grant có thể kiểm chứng

Không nên đại diện một ủy quyền quan trọng bằng `isTemporary: true` và `role: admin` không có scope.

### Mẫu grant khái niệm

```json
{
  "grantId": "grant-1842",
  "subjectId": "teacher-temp",
  "issuerId": "training-admin-7",
  "action": "grades.review",
  "resourceType": "course",
  "resourceId": "course-42",
  "tenantId": "school-a",
  "notBefore": "2027-01-08T00:00:00Z",
  "expiresAt": "2027-01-15T00:00:00Z",
  "status": "ACTIVE",
  "parentGrantId": null,
  "reasonRef": "support-case-73",
  "createdAt": "2027-01-07T10:30:00Z"
}
```

| Trường | Ý nghĩa | Kiểm soát |
| --- | --- | --- |
| `grantId` | Định danh cấp quyền | Không coi ID là proof of authorization |
| `subjectId` | Ai nhận quyền | Xác minh đúng subject của request |
| `issuerId` | Ai cấp quyền | Kiểm tra issuer được phép cấp loại quyền này |
| `action` | Năng lực được cấp | Không cho caller tự đổi sang action rộng hơn |
| `resourceType/resourceId` | Tài nguyên được phép | Nạp resource có thẩm quyền và ràng buộc scope |
| `tenantId` | Phạm vi tenant | Đối chiếu từ resource/membership đáng tin |
| `notBefore` | Thời điểm bắt đầu | Chưa đến hạn thì không có hiệu lực |
| `expiresAt` | Thời điểm kết thúc | Đến hạn thì không có hiệu lực |
| `status` | ACTIVE/REVOKED theo lifecycle | Thu hồi có thể kết thúc sớm |
| `parentGrantId` | Nguồn delegation nếu có | Không vượt quyền/thời hạn của grant cha |
| `reasonRef` | Lý do/ticket được cấp | Audit và review, không tự là quyền |

**Hợp đồng quan trọng:** metadata trong grant là dữ liệu do hệ thống có thẩm quyền quản lý. Người được cấp quyền không được tự thay `expiresAt`, `issuerId`, `action` hoặc `status` qua request profile.

## 5. Ngữ nghĩa thời gian: điểm đầu, điểm cuối và múi giờ

Hãy định nghĩa khoảng hiệu lực như một **nửa khoảng thời gian**:

\[
\text{validTime}(g,t) = (g.\text{notBefore} \le t) \land (t < g.\text{expiresAt})
\]

và yêu cầu `notBefore < expiresAt` cùng giới hạn duration tối đa theo loại grant.

### Ví dụ cụ thể

```text
notBefore = 2027-01-08T00:00:00Z
expiresAt = 2027-01-15T00:00:00Z

2027-01-07T23:59:59Z -> chưa hợp lệ.
2027-01-08T00:00:00Z -> hợp lệ nếu các điều kiện khác đúng.
2027-01-14T23:59:59Z -> còn hợp lệ.
2027-01-15T00:00:00Z -> đã hết hạn.
```

### Những quyết định phải làm rõ

- **Nguồn thời gian:** server/PDP dựa trên đồng hồ đáng tin, không nhận `now` từ client.
- **Múi giờ:** lưu và so sánh timestamp có timezone rõ ràng; UTC thường giúp tránh nhầm múi giờ.
- **Giao diện:** nếu người quản trị nhập ngày theo giờ địa phương, chuyển đúng timezone và xử lý ngày chuyển giờ mùa hè khi khu vực có DST.
- **Đơn vị:** không trộn giây Unix epoch với milliseconds, không lưu `expiresAt` dưới dạng chuỗi định dạng ngày mơ hồ.
- **Đồng hồ lệch:** có cơ chế đồng bộ thời gian, theo dõi drift và xác định giới hạn clock skew phù hợp.
- **Thời điểm sử dụng:** có cần quyền tại lúc bắt đầu, lúc commit, trong suốt stream hay đến khi phát capability tải?

Một quyền “đến hết ngày 14/01 ở Việt Nam” không giống “đến 00:00 UTC ngày 15/01”. Đừng dùng định dạng ngày không múi giờ cho quyết định bảo mật.

## 6. TTL, not-before và expiry không thể được chọn tùy tiện

Grant thường có `notBefore`, `expiresAt` hoặc `ttlSeconds`. Nếu nhận TTL từ caller, hệ thống phải đặt **giới hạn tối đa** và tính thời điểm hết hạn bằng đồng hồ server.

```text
requestedTtl = 48h
maxTtlFor(temporary-grade-reviewer) = 8h

Không được:
  expiresAt = now + requestedTtl (không giới hạn)

Cần:
  requestedTtl hợp lệ theo policy?
  thời hạn <= max TTL được cấp?
  thời hạn <= grant của người cấp (nếu bắt buộc)?
  thời hạn <= giới hạn của resource và quy trình?
```

Nếu người cấp quyền yêu cầu một khoảng quá dài, có thể **từ chối** và yêu cầu sửa yêu cầu theo hợp đồng, thay vì âm thầm rút ngắn rồi người dùng hiểu nhầm. Trường hợp policy quy định tự rút ngắn, cần trả về expiry thực đã cấp và ghi audit.

### Không cho `expiresAt=null` trở thành quyền vĩnh viễn

Với loại grant bắt buộc có hạn, thiếu timestamp, timestamp không parse được hoặc không thể xác minh phải bị từ chối; không mặc định `null = never expires`.

### Thời hạn tối đa phụ thuộc mức nhạy cảm

Một quyền chỉ đọc metadata không nhạy cảm và một quyền sửa bảng điểm đã công bố có mức rủi ro khác nhau. Không cần có một TTL cho mọi action; chọn theo dữ liệu, hậu quả, khả năng thu hồi, tốc độ thực hiện và policy tổ chức.

## 7. Scope: thời hạn ngắn chưa bù cho quyền quá rộng

Một token có thời hạn năm phút nhưng được phép `grades.*` trên mọi tenant vẫn có thể gây thiệt hại lớn trong năm phút.

### Sáu chiều thường phải giới hạn

1. **Subject:** user hoặc workload cụ thể nhận quyền.
2. **Action:** `grades.review` khác `grades.publish`, `grades.edit` hoặc `roles.assign`.
3. **Resource:** một lớp, report hoặc tập bản ghi có điều kiện rõ.
4. **Tenant/organization:** chỉ phạm vi mà issuer có quyền cấp.
5. **Audience/recipient:** service nào chấp nhận credential/capability tương ứng.
6. **Time:** không trước `notBefore`, không từ `expiresAt`, cộng chính sách thu hồi.

Có thể cần thêm **purpose, môi trường, trạng thái đối tượng, loại dữ liệu và mức độ nhạy cảm**. Chọn đúng các chiều phục vụ nghiệp vụ, không tạo super-token chứa mọi permission.

### Ví dụ điều kiện chặt

```text
Subject: teacher-temp
Action: grades.review
Resource: course-42
Tenant: school-a
Audience: learning-grades-api
Time: 2027-01-08T00:00:00Z <= now < 2027-01-15T00:00:00Z
Additional:
  account ACTIVE
  grade not permanently deleted
  no explicit REVOKE on grant or parent
```

Một principal có quyền rộng ở nơi khác **không tự động** hợp lệ cho action/resource này; PDP phải đánh giá theo các căn cứ quyền thực sự áp dụng.

## 8. Cấp quyền: người cấp phải có thẩm quyền hợp lệ

Không chỉ kiểm tra người được cấp; **hành động cấp quyền cũng là action nhạy cảm**.

```text
Actor/issuer: admin-A
Action: grants.create
Subject: teacher-temp
Requested privilege: grades.review on course-42
Requested window: 7 ngày
```

PEP của `grants.create` cần xem:

- Người cấp có được cấp `grades.review` trong course/tenant này không?
- Người cấp có được **ủy quyền lại** quyền đó hay chỉ được dùng cho bản thân?
- Role/resource được yêu cầu có nằm trong allowlist quyền có thể cấp?
- Thời hạn có dưới maximum và không vượt thẩm quyền cha theo policy?
- Có cần phê duyệt độc lập, lý do, ticket và separation of duties?
- Có chống tự nâng quyền và xung đột nhiệm vụ không?
- Có ghi audit về ai yêu cầu, ai phê duyệt, ai được cấp, scope và expiry?

**Một người được phép xem điểm không đương nhiên được phép cấp quyền xem điểm cho người khác.** Việc delegation cần một năng lực riêng.

## 9. Ủy quyền dẫn xuất: child grant không rộng hoặc dài hơn parent

Giả sử người A có quyền xuất điểm lớp X đến 10:00. A được phép ủy quyền cho một worker thực hiện một tác vụ; worker không được nhận quyền đến 12:00 hoặc truy cập lớp Y.

### Bất biến delegation

```text
child.actions  subset of parent.delegatableActions
child.resource subset of parent.resourceScope
child.tenant   within parent.tenantScope
child.audience allowed by parent delegation policy
child.notBefore >= parent.notBefore
child.expiresAt <= parent.expiresAt
child.maxDepth   constrained by policy
```

**Chỉ áp dụng phép ràng buộc cha–con khi mô hình chính sách yêu cầu phụ thuộc vào thẩm quyền cha.** Một quyết định được phê duyệt độc lập bởi tổ chức có thể có hiệu lực riêng dù người đề xuất nghỉ việc; không được trộn hai mô hình.

### Vấn đề delegation chain

```mermaid
flowchart LR
    O["Tổ chức: nguồn policy"] --> A["Admin A: quyền có hạn"]
    A -->|"grants.create theo policy"| G["Grant cho Teacher T"]
    G -->|"ủy quyền xuất đúng scope"| W["Job/worker capability"]
    W --> R["Report giới hạn"]
    A -.->|"Không cho vượt action/expiry"| X["Quyền ngoài scope"]
    G -.->|"Không tự kéo dài TTL"| X
```

Mỗi lần tạo quyền dẫn xuất cần **bảo toàn attenuation**: chỉ được hẹp đi trong những chiều mà policy yêu cầu. Nếu parent bị thu hồi, cách invalid hóa child phải được định nghĩa và có khả năng thực thi.

## 10. Một timeline ủy quyền từ cấp đến thu hồi

```mermaid
sequenceDiagram
    participant A as Administrator
    participant P as Grant use case + PEP
    participant D as PDP / policy
    participant G as Grant store
    participant U as Temporary teacher
    participant R as Grades API
    A->>P: Đề nghị cấp grades.review, course-42, 7 ngày
    P->>D: Issuer có quyền grants.create scope này?
    D-->>P: ALLOW
    P->>G: Tạo grant ACTIVE có notBefore/expiresAt
    U->>R: GET grade trong course-42
    R->>D: Kiểm tra actor/action/resource/time/grant
    D->>G: Nạp trạng thái + hiệu lực grant
    G-->>D: ACTIVE, chưa hết hạn
    D-->>R: ALLOW theo scope
    R-->>U: Chỉ dữ liệu được phép xem
    Note over A,R: Tới expiresAt hoặc revoke
    A->>P: Thu hồi grant
    P->>G: Đánh dấu REVOKED và cập nhật version
    U->>R: Thử đọc lại
    R->>D: Kiểm tra lại quyền
    D-->>R: DENY
    R-->>U: Từ chối, không trả dữ liệu
```

Sơ đồ không tự cam kết thu hồi tức thời: nếu có token/cache/offline delegation thì **độ trễ hiệu lực** phải được mô tả và kiểm chứng. Thu hồi trong grant store chỉ ảnh hưởng các đường thực sự xem xét trạng thái đó.

## 11. Trạng thái của grant: chưa bắt đầu, active, hết hạn, bị thu hồi

Một thiết kế rõ không cần cho client quyền tự đặt `ACTIVE` hay `REVOKED`. Trạng thái hiệu lực có thể được suy ra từ **stored status + time + policy**.

| Tình huống | Kết quả sử dụng | Lý do |
| --- | --- | --- |
| `now < notBefore` | DENY | Chưa đến thời điểm |
| `notBefore <= now < expiresAt` và ACTIVE | Có thể tiếp tục đánh giá quyền | Còn phải kiểm tra scope, issuer, resource, policy |
| `now >= expiresAt` | DENY | Hết hạn |
| REVOKED dù chưa hết hạn | DENY | Thu hồi sớm |
| Issuer/parent không còn thẩm quyền theo mô hình phụ thuộc | DENY | Nguồn quyền mất hiệu lực |
| Resource bị xóa hoặc chuyển trạng thái không được phép | DENY | Điều kiện đối tượng không thỏa |
| Không đọc được grant store/PDP | UNAVAILABLE | Không chứng minh được quyền |

Có thể lưu `status=EXPIRED` phục vụ truy vấn/UX, nhưng **không được phụ thuộc vào cron job chuyển status sang EXPIRED đúng giờ** mới từ chối được. Kiểm tra `expiresAt` tại PEP/PDP phải đủ để chặn ngay cả khi background cleanup chưa chạy.

### Lệnh gia hạn không phải tự động sửa timestamp

Gia hạn `expiresAt` là **một action cấp quyền mới hoặc sửa quyền cần chính sách**, có thể yêu cầu approval, reason và kiểm tra lại issuer. Đừng để `PATCH /grant/:id {expiresAt: farFuture}` đi qua quyền sửa hồ sơ thông thường.

## 12. Authorization tại request và tại nơi thực thi

Tại **request entrypoint** cần:

1. Xác thực subject và ràng buộc tenant/resource.
2. Xác định action từ use case, không từ cờ tự khai.
3. Tìm grant hợp lệ, kiểm tra scope/time/revocation và các rule khác.
4. Nếu `ALLOW`, mới đọc/ghi hoặc phát năng lực dẫn xuất.

Nhưng một request có thể đi qua nhiều tầng: Gateway → Grades API → worker → object storage. **Mỗi nơi sử dụng năng lực mới có thể cần PEP**, đặc biệt khi dữ liệu/quyền thay đổi theo thời gian.

### Ví dụ lỗi

```text
t1: Export API xác minh grant còn hạn, tạo job.
t2: Grant hết hạn.
t3: Worker đọc job và xuất dữ liệu vì "job có sẵn".
```

Điều này chỉ hợp lệ nếu policy **chủ đích** coi job được phê duyệt tại `t1` là một ủy quyền độc lập với giới hạn riêng; nếu policy yêu cầu người tạo vẫn còn quyền tại `t3`, worker đã bỏ kiểm tra.

**Phải chọn ngữ nghĩa tại điểm sử dụng**, không để worker suy diễn.

## 13. Token có `exp` chưa chắc có quyền cho tới `exp`

JWT hoặc token ký thường có những claim thời gian như `exp` (expiration), `nbf` (not before) và `iat` (issued at). Chúng chỉ có giá trị khi token được **xác minh chữ ký/issuer, audience, thuật toán được phép, hiệu lực và các claim theo hợp đồng**.

### Những điều token chứng minh hoặc không chứng minh

| Có thể chứng minh khi xác minh đúng | Không tự chứng minh |
| --- | --- |
| Token được phát bởi issuer đáng tin và chưa tới `exp` | User chưa bị đình chỉ hoặc quyền không bị thu hồi |
| Token dành cho audience/mục đích phù hợp | User được truy cập mọi object của API |
| Scope/claim được issuer xác nhận tại một thời điểm | Quan hệ phân công hoặc trạng thái đối tượng còn y nguyên |
| Một credential được thiết kế có TTL | Quyền con hoặc pre-signed URL không sống quá hạn |

Không tự viết thuật toán ký/verify JWT. Dùng thư viện đã được hỗ trợ, cấu hình rõ issuer, audience, algorithms, key rotation và claim validation theo chuẩn của giao thức.

### Khi token có thời hạn dài

Token tự chứa (**self-contained**) có thể vẫn được chấp nhận cho đến `exp` nếu verifier không hỏi trạng thái thu hồi hiện hành. Với quyền nhạy cảm cần thu hồi nhanh, có thể dùng access token ngắn hạn, introspection, denylist/revocation version hoặc lookup trạng thái ở nguồn tin cậy, với đánh đổi hiệu năng/khả dụng.

**Token chưa hết hạn chỉ là một điều kiện đầu vào, không phải kết quả ALLOW cuối cùng.**

## 14. Refresh token, gia hạn session và cấp lại quyền

Một lỗi tinh vi là nhầm cơ chế refresh credential với quyền được ủy quyền:

```text
Grant grades.review hết hạn 10:00.
Access token hết hạn 09:55.
Client dùng refresh token lúc 09:54 và nhận access token mới tới 10:54.
API chỉ kiểm tra role/exp của access token.
```

Nếu token mới giữ scope của grant đã hết hạn mà API không ràng buộc grant, quyền bị kéo dài không chủ đích.

### Quy tắc phù hợp

- Khi phát token mới, issuer phải kiểm tra policy và grant có hiệu lực theo yêu cầu.
- Nếu token đại diện grant, thời hạn và khả năng sử dụng phải được ràng buộc với grant theo thiết kế, có thể dùng `grantId` và giới hạn `exp`.
- Resource server phải kiểm tra scope/action/resource và xử lý thu hồi theo mô hình đã chọn; không chỉ dựa vào thời hạn session.
- Refresh token có vòng đời riêng và có thể bị thu hồi/rotate. Nó **không phải quyền tự động gia hạn** delegated grant.
- Session hết hạn không nhất thiết thu hồi một job đã được duyệt độc lập; policy phải nói rõ quan hệ này.

## 15. Pre-signed URL: ủy quyền tải tệp có giới hạn

Một API xác minh giảng viên được tải báo cáo rồi tạo pre-signed URL. URL này có thể là **bearer capability**: người nhận URL có thể dùng URL theo phạm vi và thời hạn mà chữ ký/chính sách cho phép.

### Trình tự đúng hướng

```text
1. User yêu cầu report R.
2. Download PEP kiểm tra reports.download trên R.
3. API xác định object key có thẩm quyền và policy TTL.
4. Storage signer cấp URL chỉ cho object/action cần thiết.
5. API trả URL; bảo vệ khỏi log, analytics và chia sẻ không mong muốn.
6. Storage kiểm tra chữ ký, điều kiện và thời hạn khi có request.
```

### Những điểm dễ sai

- URL hết hạn sau grant gốc, trong khi policy yêu cầu không cho quyền dẫn xuất sống quá grant.
- URL ký cho cả prefix/bucket thay vì một object được phép.
- URL hiện trong log, `Referer`, email rộng hoặc hệ thống phân tích.
- User bị thu hồi nhưng URL vẫn hoạt động đến hết TTL.
- Storage object bị chuyển sang public để tránh lỗi signature.
- URL được cache/nhúng vào HTML nơi bên khác có thể đọc.

**Thu hồi trước TTL không luôn tức thời hoặc đơn giản.** Tùy storage/provider, có thể phải vô hiệu hóa object, thay chính sách, credential ký, proxy tải qua PEP, hoặc chấp nhận cửa sổ tồn tại theo contract. Không hứa khả năng thu hồi ngay nếu hệ thống không thể thực hiện.

## 16. Quyền tạm thời cho background job và queue

Một export job có hai thời điểm quan trọng: **tạo yêu cầu** và **thực thi**. Nếu job chạy sau `expiresAt`, cần rõ ai có thẩm quyền quyết định.

### Ba mô hình, không nên trộn

| Mô hình | Ý nghĩa | Cần kiểm tra |
| --- | --- | --- |
| **Revalidate at execution** | Người tạo phải còn quyền tại lúc worker chạy | Grant active, scope, resource/state, policy |
| **Bounded delegated job** | Tạo job cấp quyền có hạn độc lập theo chính sách | Job capability scope, expiry, issuer, revocation |
| **Approved immutable snapshot** | Quyết định tại thời điểm duyệt có thể cho phép hoàn thành công việc | State, approval, input snapshot, hạn xử lý, provenance |

### Bản ghi job có thể lưu

```text
jobId, createdByPrincipal, action=grades.export,
tenantId, courseId, format,
authorizationMode,
grantId hoặc delegationRef nếu áp dụng,
createdAt, expiresAt, state, version
```

Queue chỉ cần gửi `jobId` và `eventId` khi worker có thể nạp bối cảnh cần thiết từ job store đã xác minh. **Một job ID không tự là quyền**; worker còn phải kiểm tra workload identity, scope, trạng thái và mô hình thời hạn.

### Tình huống cụ thể

```text
09:55: Teacher hợp lệ tạo job xuất điểm.
10:00: Grant của teacher hết hạn.
10:07: Worker nhận job.
```

Theo revalidate-at-execution, worker phải từ chối/không xuất. Theo bounded delegation, worker có thể tiếp tục **chỉ nếu job có ủy quyền riêng hợp lệ tới 10:15 và policy cho phép**. Nếu không quy định, không được mặc định `jobCreatedBeforeExpiry=true` là quyền vô hạn.

## 17. Just-in-time access (JIT) và quyền đặc biệt

JIT access cấp đặc quyền **chỉ khi có nhiệm vụ thực**, trong khoảng thời gian tối thiểu, thay vì gán role admin thường trực.

Ví dụ một cán bộ vận hành cần sửa một lỗi công bố điểm:

```text
Request:
  actor = support-operator
  action = grades.correctPublished
  resource = grade-91, tenant-A
  reason = incident-227
  duration = 30 phút

Policy:
  người yêu cầu có quyền đề nghị?
  có yêu cầu approver độc lập?
  có bị cấm tự phê duyệt?
  có quota/time window/maintenance window?

Grant:
  role/capability tạm thời, scope đúng đối tượng
  expiresAt = min(policy max, approved window)
  audit và khả năng thu hồi.
```

### Các kiểm soát không được thiếu

- **Approval** đúng người; tránh tự duyệt quyền nhạy cảm nếu policy cấm.
- **Separation of duties** cho thao tác có hậu quả cao.
- **Giới hạn action và resource**, không cấp role “superadmin mọi tenant” chỉ vì công việc kéo dài 30 phút.
- **Kết thúc quyền có thể xác minh**, không chỉ ẩn nút UI.
- **Quan sát và audit** trước, trong và sau lúc quyền có hiệu lực.
- **Emergency/break-glass** nếu có phải là luồng riêng, có lý do/kiểm soát, không phải `skipAuth=true` khi PDP lỗi.

## 18. PEP, PDP và nguồn thời gian phải đặt đúng trust boundary

```mermaid
flowchart TB
    CLIENT["Browser/partner: request chưa tin cậy"] --> API["API/Use case: PEP"]
    API --> PDP["PDP: actor-action-resource-context"]
    PDP --> GRANT[("Grant store: scope, time, state, parent")]
    PDP --> CLOCK["Nguồn thời gian server đáng tin"]
    PDP --> REL[("Membership/assignment/resource state")]
    API --> DB[("DB: scoped query/conditional update")]
    API --> JOB[("Job store")]
    JOB --> WORKER["Worker PEP tại t2"]
    WORKER --> PDP
    WORKER --> STORAGE[("Private storage")]
    CLIENT -.->|"expiresAt do caller tự khai"| PDP
```

**Gateway hoặc frontend có thể kiểm tra và hiển thị expiry để nâng trải nghiệm**, nhưng chúng không thay thế PEP tại nơi đọc/ghi. Một SDK chạy trên máy người dùng không được quyết định `now`, `isActive` hay gia hạn quyền từ localStorage.

Nếu PDP tập trung, các consumer cần chính sách timeout, cache, version và sự cố. Nếu PDP nằm trong service, phải quản lý nhất quán logic thời hạn ở REST/GraphQL/worker/download và cập nhật khi policy đổi.

## 19. Pseudocode TypeScript: đánh giá một grant có thời hạn

Ví dụ sau minh họa cách tách **ngữ nghĩa hiệu lực** khỏi HTTP controller. Đối tượng `actor` là principal đã được xác thực, `resource` được nạp từ nguồn có thẩm quyền, còn `clock` là nguồn thời gian của server.

```ts
type Action = "grades.review" | "grades.export";
type GrantState = "ACTIVE" | "REVOKED";

type VerifiedPrincipal = Readonly<{
  id: string;
  activeTenantId: string;
}>;

type Resource = Readonly<{
  id: string;
  tenantId: string;
  type: "course";
  state: "OPEN" | "ARCHIVED";
}>;

type GrantRecord = Readonly<{
  id: string;
  subjectId: string;
  action: Action;
  resourceId: string;
  tenantId: string;
  notBeforeMs: number;
  expiresAtMs: number;
  status: GrantState;
  parentGrantId: string | null;
  version: number;
}>;

type Decision =
  | { kind: "ALLOW"; grantId: string; grantVersion: number }
  | { kind: "DENY"; reasonCode: string }
  | { kind: "UNAVAILABLE" };

interface TrustedClock {
  nowMs(): number;
}

interface GrantRepository {
  findApplicable(input: {
    subjectId: string;
    action: Action;
    resourceId: string;
    tenantId: string;
  }): Promise<readonly GrantRecord[]>;
}

interface DelegationPolicy {
  // Kiểm tra trạng thái/hiệu lực chuỗi cha, giới hạn độ sâu,
  // scope cha–con và các deny khác từ nguồn có thẩm quyền.
  chainIsValid(grant: GrantRecord, nowMs: number): Promise<boolean>;
}

async function decideGrantAccess(
  actor: VerifiedPrincipal,
  action: Action,
  resource: Resource,
  grants: GrantRepository,
  delegation: DelegationPolicy,
  clock: TrustedClock
): Promise<Decision> {
  if (actor.activeTenantId !== resource.tenantId) {
    return { kind: "DENY", reasonCode: "WRONG_TENANT" };
  }
  if (resource.state !== "OPEN") {
    return { kind: "DENY", reasonCode: "RESOURCE_CLOSED" };
  }

  const nowMs = clock.nowMs();
  if (!Number.isSafeInteger(nowMs)) {
    return { kind: "UNAVAILABLE" };
  }

  let candidates: readonly GrantRecord[];
  try {
    candidates = await grants.findApplicable({
      subjectId: actor.id,
      action,
      resourceId: resource.id,
      tenantId: resource.tenantId
    });
  } catch {
    return { kind: "UNAVAILABLE" };
  }

  for (const grant of candidates) {
    if (grant.subjectId !== actor.id ||
        grant.action !== action ||
        grant.resourceId !== resource.id ||
        grant.tenantId !== resource.tenantId ||
        grant.status !== "ACTIVE") {
      continue;
    }
    if (!Number.isSafeInteger(grant.notBeforeMs) ||
        !Number.isSafeInteger(grant.expiresAtMs) ||
        grant.notBeforeMs >= grant.expiresAtMs ||
        nowMs < grant.notBeforeMs ||
        nowMs >= grant.expiresAtMs) {
      continue;
    }

    let parentValid: boolean;
    try {
      parentValid = await delegation.chainIsValid(grant, nowMs);
    } catch {
      return { kind: "UNAVAILABLE" };
    }
    if (!parentValid) continue;

    return {
      kind: "ALLOW",
      grantId: grant.id,
      grantVersion: grant.version
    };
  }
  return { kind: "DENY", reasonCode: "NO_VALID_GRANT" };
}
```

### Điều đúng trong thiết kế

- Không dùng `req.body.expiresAt`, `req.body.actorId` hoặc đồng hồ browser.
- Kiểm tra **chính xác** subject/action/resource/tenant, state và khoảng thời gian.
- Từ chối khi grant thiếu mốc thời gian hợp lệ; không coi `NaN` hay `null` là không giới hạn.
- Xem chuỗi cha–con như một điều kiện riêng; không để child tự sống sau parent khi policy cấm.
- Phân biệt `DENY` với `UNAVAILABLE`; không biến exception thành `ALLOW`.

### Những gì ví dụ chưa đủ cho production

- Cần kiểm tra toàn bộ **deny rules**, phân công, trạng thái tài khoản, action/resource đặc biệt và quy tắc kết hợp nhiều grant theo policy.
- Nếu có một grant `ALLOW` nhưng một explicit deny ưu tiên cao hơn, vòng lặp “thấy ALLOW là trả” trong ví dụ **phải được thay** bằng engine áp đúng precedence. Không dùng nó như PDP tổng quát.
- `chainIsValid` chỉ là hợp đồng minh họa; code thật cần chống vòng lặp, giới hạn độ sâu và kiểm tra nguồn issuer, parent revocation, scope và mốc thời gian.
- Không bảo đảm quyền vẫn đúng khi thao tác cuối cùng commit. Cần PEP/data guard tại thời điểm sử dụng.
- `nowMs` là timestamp nhận được từ server clock; hệ thống phân tán vẫn cần xử lý drift và nhất quán theo yêu cầu.

## 20. TypeScript: cấp quyền có thời hạn mà không cho caller kéo dài tùy ý

Một API cấp quyền cần **xác thực người cấp** và yêu cầu có giới hạn. Request không được tự khai `approvedBy` hoặc `issuerRole` làm nguồn quyền.

```ts
type GrantRequest = Readonly<{
  subjectId: string;
  action: "grades.review";
  courseId: string;
  durationSeconds: number;
  reasonRef: string;
}>;

const MAX_REVIEW_SECONDS = 8 * 60 * 60;

async function requestTemporaryReviewGrant(
  issuer: VerifiedPrincipal,
  input: GrantRequest,
  deps: IssueGrantDeps
): Promise<{ status: number; grantId?: string }> {
  if (!Number.isSafeInteger(input.durationSeconds) ||
      input.durationSeconds <= 0 ||
      input.durationSeconds > MAX_REVIEW_SECONDS) {
    return { status: 400 };
  }

  const course = await deps.courses.findWithinTenant(
    issuer.activeTenantId, input.courseId
  );
  if (!course) return { status: 404 };

  // Hành động grants.create là quyền riêng, không được suy ra từ
  // việc issuer có thể grades.review cho bản thân.
  const decision = await deps.policy.authorizeGrantCreation({
    issuerId: issuer.id,
    subjectId: input.subjectId,
    action: input.action,
    courseId: course.id,
    tenantId: course.tenantId,
    durationSeconds: input.durationSeconds
  });
  if (decision.kind === "DENY") return { status: 403 };
  if (decision.kind !== "ALLOW") return { status: 503 };

  // Clock, expiry và parent-bound được tính theo nguồn tin cậy.
  // Repo phải validate lại các invariant tại điểm lưu.
  const grant = await deps.grants.createWithPolicyBounds({
    issuerId: issuer.id,
    subjectId: input.subjectId,
    action: input.action,
    resourceId: course.id,
    tenantId: course.tenantId,
    maxDurationSeconds: input.durationSeconds,
    parentGrantId: decision.parentGrantId,
    reasonRef: input.reasonRef
  });

  return { status: 201, grantId: grant.id };
}
```

### Điểm cần lưu ý

1. Schema HTTP phải allowlist `subjectId`, `courseId`, `durationSeconds`, `reasonRef` theo use case; không cho field `isAdmin`, `overrideExpiry` hay `skipApproval`.
2. `issuer` được tạo từ authentication server. Việc lựa chọn tenant và quyền cấp cũng phải có nguồn thẩm quyền.
3. Policy đánh giá **grants.create** và quan hệ issuer–subject–resource.
4. Repository tính `notBefore/expiresAt` theo clock đáng tin, đối chiếu giới hạn parent và xử lý race giữa phê duyệt–ghi.
5. Quy trình nhạy cảm có thể yêu cầu trạng thái `PENDING_APPROVAL`, không tạo ACTIVE ngay sau request.
6. Ví dụ thiếu audit/outbox/idempotency, error handling từ dependency và triển khai workflow phê duyệt; cần bổ sung trước production.

## 21. SQL: kiểm tra thời hạn ở thời điểm sử dụng dữ liệu

Giả sử `temporary_grants` chứa grant có scope chính xác trên course. Có thể dùng điều kiện quyền **trong cùng thao tác DB** khi dữ liệu và grant nằm trong cùng nguồn giao dịch tin cậy:

```sql
-- Minh họa PostgreSQL: subject và tenant đến từ principal đã xác thực.
-- Tham số :actor_id, :tenant_id ... phải do server/PEP cấp.
SELECT g.id, g.score
FROM grades AS g
JOIN temporary_grants AS tg
  ON tg.tenant_id = g.tenant_id
 AND tg.course_id = g.course_id
WHERE g.tenant_id = :verified_tenant_id
  AND g.id = :grade_id
  AND tg.subject_id = :verified_actor_id
  AND tg.action = 'grades.review'
  AND tg.status = 'ACTIVE'
  AND tg.not_before <= CURRENT_TIMESTAMP
  AND CURRENT_TIMESTAMP < tg.expires_at;
```

### Điều kiện cần thêm trong thiết kế thật

- Bảng grant phải có constraints: `not_before < expires_at`, phạm vi, trạng thái và các khóa ngoại phù hợp.
- Truy vấn cần xét explicit deny/parent nếu policy có; chỉ join một grant `ACTIVE` không chứng minh tất cả điều kiện.
- Nếu một actor có nhiều grant hợp lệ, query có thể tạo **dòng trùng**; cần dùng `EXISTS`, `DISTINCT` hoặc mô hình query đúng ngữ nghĩa.
- Với quyền chỉ đọc, field-level protection và kiểm tra `published`/resource state vẫn phải rõ.
- Với principal có thể đặt session variable tùy ý hoặc DB role có quyền rộng, câu SQL này không tự thay IAM/authorization boundary.

### Ghi có điều kiện

Khi hệ thống cho phép thao tác ghi theo grant cùng DB:

```sql
UPDATE grades AS g
SET score = :next_score,
    version = version + 1
WHERE g.id = :grade_id
  AND g.tenant_id = :verified_tenant_id
  AND g.state = 'DRAFT'
  AND g.version = :expected_version
  AND EXISTS (
    SELECT 1
    FROM temporary_grants AS tg
    WHERE tg.subject_id = :verified_actor_id
      AND tg.action = 'grades.edit'
      AND tg.tenant_id = g.tenant_id
      AND tg.course_id = g.course_id
      AND tg.status = 'ACTIVE'
      AND tg.not_before <= CURRENT_TIMESTAMP
      AND CURRENT_TIMESTAMP < tg.expires_at
  );
```

Với PostgreSQL, `CURRENT_TIMESTAMP` có ngữ nghĩa theo **thời điểm bắt đầu transaction**, không phải “đồng hồ liên tục cập nhật ở mọi dòng”. Nếu transaction kéo dài qua `expiresAt` và yêu cầu hiệu lực chính xác tại commit, phải chọn transaction/clock/locking model đáp ứng yêu cầu đó (chẳng hạn cân nhắc `clock_timestamp()` đúng cách và consistency của grant, nhưng không tự coi một lần đọc thời gian là đủ chống race).

**Quan trọng:** truy vấn minh họa chỉ bảo vệ tập con chính sách; không tự xử lý parent revocation ở hệ khác, role theo nguồn ngoài DB hoặc policy precedence. Muốn bảo đảm thời hạn nghiêm ngặt khi phân tán nhiều store, cần đưa ra mô hình nhất quán và chấp nhận giới hạn rõ.

## 22. Race condition và TOCTOU khi quyền hết hạn ngay lúc commit

Xét thao tác sửa điểm:

```text
09:59:58 — API xác minh grant còn hạn.
09:59:59 — API nạp grade, kiểm tra DRAFT.
10:00:00 — grant hết hạn hoặc bị thu hồi.
10:00:01 — API ghi điểm.
```

Nếu chính sách yêu cầu **“không được commit sau 10:00”**, kiểm tra ở đầu request là chưa đủ.

### Ba câu hỏi phải chốt trước khi code

1. **Authorization time semantics:** quyền phải còn hiệu lực lúc nhận request, bắt đầu tác vụ, ghi DB, hay cả lúc cấp báo cáo?
2. **Atomicity:** expiry, revocation, resource state và thao tác ghi có cùng transaction/nguồn nhất quán không?
3. **Revocation guarantee:** có chấp nhận cửa sổ cuối cùng một số giây/millisecond hay đòi ràng buộc nghiêm ngặt hơn?

### Thiết kế thường dùng

- **Read/write trong cùng DB:** dùng predicate/locking/transaction phù hợp để kiểm tra grant và resource state tại điểm ghi; đánh giá isolation level và timestamp semantics.
- **Policy store và DB khác nhau:** thiết kế authorization lease/capability có phiên bản và cơ chế commit phù hợp, hoặc xác định rõ giới hạn nhất quán. Không khẳng định “gọi PDP ngay trước UPDATE” giải quyết tuyệt đối race ở hai hệ thống.
- **Long-running operation:** chia nhỏ thành bước có thể kiểm soát quyền, hủy nếu cần; quyết định xem một hành động đã được duyệt trước hạn có được hoàn tất sau hạn không.
- **Idempotency/retry:** retry phải đánh giá lại điều kiện, không lấy `ALLOW` cũ vô thời hạn.

### Chọn phép so sánh biên

Nếu contract nói `now < expiresAt`, thời điểm **bằng đúng** `expiresAt` đã hết hiệu lực. Các bước kiểm thử phải bao gồm biên này, không chỉ “trước một giờ/sau một giờ”.

## 23. Clock skew và đồng bộ thời gian là một phần của mô hình đe dọa

Trong hệ thống phân tán:

- API clock có thể sớm hơn hoặc muộn hơn PDP.
- Job được tạo ở một datacenter, thực thi ở datacenter khác.
- JWT verifier và issuer có cấu hình leeway khác nhau.
- Database timestamp có semantics khác timer của worker.

### Khi cho phép clock tolerance

Nhiều thư viện token cho cấu hình **clock tolerance/leeway**. Nếu cho phép thêm 60 giây khi kiểm tra `exp`, token có thể còn được chấp nhận trong khoảng sau thời hạn ghi trên token, tùy cách verifier áp dụng.

Đó là **đánh đổi an toàn–khả dụng**, không nên tùy tiện bật leeway lớn. Với một quyền nghiệp vụ phải kết thúc tuyệt đối lúc 10:00, cần xác định đồng hồ quyết định có thẩm quyền và quy tắc expiry độc lập với leeway của bearer token.

### Khuyến nghị thực hành

1. Dùng timestamp có timezone rõ, thường UTC.
2. Giám sát drift và đồng bộ đồng hồ ở server/DB/PDP.
3. Dùng monotonic timer để tính **duration trong cùng process** khi phù hợp, không dùng nó trực tiếp so sánh timestamp UTC giữa nhiều host.
4. Đặt giới hạn clock skew được review theo mức nhạy cảm.
5. Test time boundaries bằng **fake clock được tiêm vào** hoặc môi trường test riêng, không thay đổi đồng hồ production.
6. Khi clock/source time không thể tin cậy, không mặc định grant còn hạn.

## 24. Thu hồi sớm: `expiresAt` là giới hạn trên, không phải hợp đồng sống tới đó

Người cấp có thể cần thu hồi quyền trước giờ hết hạn khi:

- Người được cấp rời tổ chức hoặc đổi nhiệm vụ.
- Thiết bị/credential bị lộ.
- Một lớp hoặc báo cáo chuyển trạng thái riêng tư hơn.
- Quy trình phê duyệt bị hủy.
- Phát hiện grant bị cấp sai scope.

### Ba lớp cần xem xét

**Grant store:** ghi trạng thái `REVOKED`, thời điểm và actor thu hồi theo chính sách; chống caller tự thay.

**Enforcement:** PEP/PDP phải đọc trạng thái hoặc dựa vào cache/phiên bản với độ mới được định nghĩa. Nếu chỉ sửa DB nhưng worker dùng JWT 24 giờ không introspect, chưa thể khẳng định quyền đã mất ngay.

**Derived capabilities:** child grant, job, signed URL, phiên streaming hoặc token đã phát có thể còn sống; phải có chiến lược invalidation hoặc chấp nhận thời hạn còn lại đã được duyệt.

### Thu hồi hàng loạt

Khi thu hồi quyền parent, cần xác định có cascade xuống tất cả child và job không. Một cơ chế có thể dùng `grantVersion`, revocation epoch hoặc tham chiếu parent được kiểm tra tại điểm sử dụng; các phương án khác nhau về consistency và chi phí.

**Đừng xem “đã nhấn nút Thu hồi” là bằng chứng mọi nơi đã ngừng chấp nhận.** Cần test trên API, worker, cache và storage thực tế.

## 25. Caching quyền có hạn: TTL của cache phải gắn TTL của grant

Caching giúp giảm latency nhưng dễ giữ `ALLOW` quá lâu. Một cache key `allowed:teacher-temp` là quá rộng; nó có thể tái sử dụng kết quả cho action, resource hoặc tenant khác.

### Những yếu tố cache key

```text
subjectId
action
resourceId / resource scope
tenant context
policy version
grant ID / version hoặc revocation epoch
additional attributes thật sự ảnh hưởng quyết định
```

Khi có permission theo thời gian, **TTL của quyết định `ALLOW` không được vượt thời hạn mà grant còn hiệu lực** theo hợp đồng. Một cận trên có thể tính:

\[
\text{cacheTTL} \le \min(
\text{policyMaxTTL},
\text{grantExpiresAt}-\text{now},
\text{attributeFreshnessLimit}
)
\]

Đây chỉ là **giới hạn thời gian cache**; nó không tự giải quyết thu hồi sớm. Có thể cần invalidation, version check, event propagation, TTL rất ngắn hoặc không cache quyền nhạy cảm.

### Không làm cache “nới thời hạn” do stale clock

Nếu cache còn `ALLOW` theo TTL trong khi grant đã hết hạn ở PDP, PEP phải chặn theo expiry cứng hoặc điều kiện thời gian đã lưu và xác minh. Phải làm rõ trường hợp cache store hết hạn trễ, lỗi invalidation và process restart.

**Default an toàn:** khi không thể xác định grant còn hiệu lực hoặc dữ liệu quyền đủ mới, kết quả cho hành động nhạy cảm không được trở thành ALLOW.

## 26. WebSocket, stream và thao tác kéo dài qua thời điểm hết hạn

Một WebSocket có thể mở lúc 09:50 khi grant hợp lệ và tiếp tục gửi sự kiện bảng điểm lúc 10:30, sau khi grant đã hết hạn.

```text
09:50  User subscribe grades.course-42 -> ALLOW.
10:00  Grant hết hạn.
10:30  Server tiếp tục đẩy điểm mới qua socket vì chỉ auth ở handshake.
```

Xác thực ban đầu của socket chưa đủ nếu chính sách yêu cầu **quyền nhận từng event hoặc trong toàn bộ phiên**.

### Lựa chọn theo ứng dụng

| Đường sử dụng | Thời điểm cần xét quyền |
| --- | --- |
| Subscribe | Khi thiết lập subscription trên resource cụ thể |
| Gửi event nhạy cảm | Theo thời điểm event/refresh hoặc một lease có hạn được kiểm soát |
| Mở stream đọc dữ liệu | Trước khi trả byte đầu tiên; nếu luồng kéo dài, xác định revalidate/hủy |
| Xử lý batch hàng giờ | Trước job và tại những checkpoint/commit phù hợp |
| Webhook callback muộn | Khi nhận callback, xác minh job/delegation còn hiệu lực |
| Download pre-signed URL | Khi cấp capability và theo chính sách kiểm tra của storage lúc dùng |

### Kỹ thuật triển khai

- Subscription gắn `actor`, `action`, `resource`, expiry và revocation version, không chỉ socket ID.
- Hết hạn thì **ngừng phát event**, hủy subscription hoặc yêu cầu authorization mới theo policy.
- Khi role/assignment thay đổi, dùng event invalidation hoặc bounded revalidation.
- Tránh để một kết nối đã authenticated tiếp tục dùng cached `ALLOW` không hạn.
- Không cố dùng một timer phía browser làm điểm chặn cuối; server phải cưỡng chế.

**Không phải mọi stream đều cần ngắt byte đúng bằng millisecond expiry.** Cần một ngữ nghĩa được quyết định, kiểm chứng và chấp nhận rủi ro: quyền lúc bắt đầu hay quyền trong suốt thời gian nhận dữ liệu.

## 27. OAuth, consent và token exchange: delegation có hạn không chỉ là copy bearer token

Với hệ thống tích hợp, một service có thể gọi thay mặt user tới service khác. Đừng chuyển nguyên access token của user cho mọi downstream service nếu chúng có audience khác.

### Một mô hình tách bạch

```text
User / original client:
  đã xác thực, cho phép request nghiệp vụ.

Grants service:
  xác định user được ủy quyền gì, resource nào, tới khi nào.

Delegation service:
  cấp token/capability audience=report-worker,
  action=grades.export, resource=course-42, thời hạn ngắn.

Report worker:
  xác minh issuer, audience, scope, expiry, revocation policy;
  kiểm tra job/resource và workload identity;
  không lấy quyền bằng token dành cho learning-api.
```

OAuth và các giao thức liên quan có thể hỗ trợ delegated authorization, consent, token exchange hoặc ràng buộc audience theo hệ thống áp dụng. Tuy nhiên **scope trong token không tự mô tả đầy đủ quyền trên từng đối tượng**; resource server vẫn cần kiểm tra quan hệ và policy theo resource.

### Consent khác quyền của tổ chức

Người dùng có thể đồng ý cho một ứng dụng truy cập dữ liệu của mình, nhưng không thể “consent” thay cho người khác hoặc vượt quyền của tổ chức/tenant. Tương tự, một quản trị viên có thể phê duyệt tích hợp nhưng còn cần giới hạn action, resource, thời hạn và quyền hạ tầng.

### Bearer token và proof-of-possession

Bearer token có thể bị sử dụng bởi bên nắm giữ token trong phạm vi mà verifier chấp nhận. Một số kiến trúc dùng sender-constrained token hoặc mTLS/DPoP-style proof-of-possession để giảm khả năng dùng lại ở nơi khác; các cơ chế này **không thay** scope/expiry/ủy quyền nghiệp vụ. Chọn theo threat model và đặc tính client, không sao chép private key vào token.

## 28. Quyền thời hạn ở tầng IAM, database và storage

Ứng dụng có thể từ chối request khi grant hết hạn, nhưng nếu một worker vẫn giữ role DB hoặc cloud IAM đủ rộng, một đường code khác có thể bỏ qua PEP.

### Phòng vệ chiều sâu

| Lớp | Kiểm soát | Giới hạn |
| --- | --- | --- |
| Application PEP/PDP | Grant expiry, parent, resource/action/tenant | Có thể bị bypass nếu API/raw DB khác còn mở |
| Workload identity | Chỉ service phù hợp được gọi API | Không tự chứng minh quyền end-user |
| Short-lived infrastructure credential | Credential có TTL và rotation | Không thay business policy; TTL không chứng minh object scope |
| DB grants/RLS | Giới hạn operation, row/tenant theo mô hình | DB admin/BYPASSRLS hoặc context tự đặt có thể vượt một số chính sách |
| Object storage IAM | Private objects, action/prefix được phép | Một signed URL đã phát có thể còn hiệu lực |
| Queue ACL | Giới hạn producer/consumer | Message hợp lệ về nguồn vẫn có thể stale hoặc trái job |
| Audit/monitoring | Phát hiện quyền kéo dài, cố dùng grant hết hạn | Không thay enforcement |

### Tài khoản quản trị tạm thời

Nếu cloud/IAM cung cấp cơ chế session hoặc role có thời hạn, không nên cấp credential dài hạn chỉ để mô phỏng JIT. Nhưng cần xem xét **ai có quyền mint credential mới**, thời hạn tối đa, permission boundaries, việc thu hồi session đã cấp và quyền thực tế của workload.

Một session IAM sống thêm vài phút sau khi quyền tổ chức bị gỡ là vấn đề cần đưa vào contract, không được tuyên bố “đã xóa role nên session lập tức vô hiệu” nếu nền tảng không bảo đảm.

## 29. Fail-secure và sự cố trong hệ thống cấp quyền

| Sự cố | Fallback nguy hiểm | Hành vi thiết kế nên có |
| --- | --- | --- |
| Grant store timeout | Tin `isActive=true` do client gửi | UNAVAILABLE, không cho thao tác nhạy cảm |
| PDP không phản hồi | Dùng cached ALLOW vô hạn | Chỉ dùng cơ chế đã có policy về freshness/TTL, nếu không deny/defer |
| Clock không đáng tin | Coi quyền chưa hết hạn | Không mở rộng hạn; xử lý sự cố time source |
| Token hết hạn | Tự kéo `exp` ở API | Yêu cầu cơ chế refresh/reauthorize hợp lệ |
| Parent grant bị thu hồi | Giữ child grant active vì chưa có cron cleanup | Kiểm tra parent/revocation version theo policy |
| Người cấp quyền rời tổ chức | Child quyền vô thời hạn theo mặc định | Áp đúng mô hình phụ thuộc hoặc độc lập đã duyệt |
| Worker chạy muộn | Bỏ `expiresAt` vì job tạo đúng giờ | Revalidate hoặc bounded delegation theo contract |
| Storage signer lỗi | Trả public bucket URL | Không xuất báo cáo ngoài quyền |
| Cache unavailable | Bỏ authorization cho giảm latency | Đọc nguồn thẩm quyền hoặc deny/defer |
| Thu hồi không phát event | Tin state cache cũ mãi mãi | TTL giới hạn và cơ chế phát hiện/invalidation |
| Renew request thất bại | Giữ quyền cũ thêm vô hạn | Hết hạn đúng hợp đồng; không gia hạn ngầm |
| Grant ghi dở trước khi approval | Coi PENDING là ACTIVE | Chỉ active khi đủ điều kiện/approval |

**`DENY` và `UNAVAILABLE` có thể khác về mã lỗi và cách retry**, nhưng đều không được biến thành `ALLOW` cho hành động nhạy cảm. Có thể trả `403`, `404`, `409`, `503` tùy hợp đồng; trạng thái HTTP không thay bằng chứng **không side effect**.

## 30. Audit, quan sát và chứng minh thời hạn được thực thi

Một hệ thống chỉ hiển thị “Grant expired” trên UI chưa chứng minh enforcement. Cần đủ bằng chứng tại điểm sử dụng:

### Audit event có thể chứa

```json
{
  "eventType": "authorization.decision",
  "principalRef": "teacher-temp",
  "action": "grades.review",
  "resourceRef": "course-42",
  "grantRef": "grant-1842",
  "grantVersion": 3,
  "decision": "DENY",
  "reasonCode": "GRANT_EXPIRED",
  "policyVersion": "grades-review-v4",
  "correlationId": "req-802"
}
```

Các trường trên là ví dụ; định dạng thật phải tuân thủ phân loại dữ liệu, audit policy, quyền đọc log và thời gian giữ log. Không ghi token, cookie, private key, toàn bộ dữ liệu học viên hoặc thông tin nhạy cảm không cần thiết.

### Metrics hữu ích

- Số grant được cấp, gia hạn, hết hạn, thu hồi theo action/owner.
- Số lần gọi API bằng grant hết hạn, chưa bắt đầu, sai scope hoặc bị thu hồi.
- Độ trễ từ `revoke` tới lúc tất cả PEP/worker dừng chấp nhận theo SLA.
- Số job chờ xử lý mà authorization sắp hết hạn.
- Tỷ lệ lỗi PDP/grant store, cache stale hoặc policy version mismatch.
- Số pre-signed URL/capability còn hiệu lực sau grant gốc nếu policy không cho phép.
- Các trường hợp JIT/break-glass vượt TTL hoặc thiếu approval.

### Audit sự kiện cấp quyền

Cần lưu thông tin phù hợp về **issuer, approver, subject, action, resource, lý do, mốc thời gian, gia hạn/thu hồi**. Đối với quyền cao, phải biết cả việc ai cấp quyền và người nhận đã sử dụng quyền làm gì.

Không dùng audit log làm nơi lưu credential; logs phải được bảo vệ và không thể bị sửa trái phép theo mô hình tuân thủ.

## 31. Ma trận kiểm thử quyền có thời hạn

| ID | Tình huống | Kỳ vọng | Bằng chứng |
| --- | --- | --- | --- |
| TB-01 | Đúng subject/action/course/tenant, trong hạn, ACTIVE | ALLOW | Thực thi đúng scope |
| TB-02 | `now = notBefore - 1ms` | DENY | Không đọc/ghi |
| TB-03 | `now = notBefore` | Có thể ALLOW nếu các điều kiện khác đúng | Kiểm tra biên bắt đầu |
| TB-04 | `now = expiresAt - 1ms` | Có thể ALLOW | Kiểm tra biên cuối trước expiry |
| TB-05 | `now = expiresAt` | DENY | Không có side effect |
| TB-06 | `now = expiresAt + 1ms` | DENY | Không có side effect |
| TB-07 | Grant thiếu/invalid `expiresAt` | DENY hoặc reject grant theo contract | Không grant vô hạn |
| TB-08 | Client tự gửi `now` trước hạn | Không thay thời gian PDP | Server-clock test |
| TB-09 | Caller sửa `expiresAt` qua profile API | Không gia hạn quyền | DB grant không đổi |
| TB-10 | Grant bị REVOKED trước expiry | DENY theo contract | Test sau revoke |
| TB-11 | Parent bị revoke khi child còn hạn | Theo dependency policy, không vượt quyền | Child/job effective decision |
| TB-12 | Child expiry lớn hơn parent | Từ chối hoặc rút ngắn theo policy minh bạch | Stored grant đúng bound |
| TB-13 | Child action/resource rộng hơn parent | DENY tại bước cấp | Không tạo grant |
| TB-14 | Issuer có quyền dùng nhưng không có quyền delegate | DENY `grants.create` | Không tạo grant |
| TB-15 | Bật `force=true`/`isAdmin=true` từ body | Không tăng quyền | Request/runtime checks |
| TB-16 | Đúng grant nhưng sai subject | DENY | Không lộ resource |
| TB-17 | Đúng subject nhưng resource tenant khác có thật | DENY | Fixture đa tenant |
| TB-18 | Đúng grant nhưng action `grades.export` khác `grades.review` | DENY | Không tạo report |
| TB-19 | Token chưa hết hạn nhưng grant đã hết hạn | DENY nếu grant bắt buộc | PDP/resource server |
| TB-20 | Refresh token sau grant expiry | Không hồi sinh grant cũ | Token/grant state |
| TB-21 | Signed URL TTL vượt grant gốc trái policy | Không được cấp quá bound | URL expiry |
| TB-22 | User bị revoke sau khi đã nhận URL | Hành vi đúng SLA/TTL đã công bố | Storage access test |
| TB-23 | Job tạo trước hạn, chạy sau hạn | Đúng mô hình revalidate/delegation đã chọn | Worker + report state |
| TB-24 | Job bị hủy hoặc message replay | Không thực thi trái policy | Idempotency/job state |
| TB-25 | WebSocket được subscribe trước hạn | Ngừng nhận dữ liệu sau hiệu lực được phép | Stream event test |
| TB-26 | PDP/grant store lỗi | UNAVAILABLE, không ALLOW | Fault injection |
| TB-27 | Cache giữ ALLOW sau expiry | Không cho action mới | Cache integration |
| TB-28 | Revocation invalidation bị trễ | Trong SLA được xác định; không vượt cam kết | Delay/freshness test |
| TB-29 | Clock lệch giữa API/PDP | Theo contract clock policy | Test thời gian có kiểm soát |
| TB-30 | Quyền hết hạn giữa check và DB UPDATE | Không commit trái hợp đồng đã chọn | Concurrency test |
| TB-31 | Policy mới đổi max TTL | Không tạo grant vượt max hiện hành | Version/migration test |
| TB-32 | Thao tác bị từ chối vẫn tạo queue event | Không được có side effect | DB/queue before–after |
| TB-33 | JIT grant đòi approver độc lập | Không tự phê duyệt trái policy | Approval workflow |
| TB-34 | API legacy/CLI dùng grant hết hạn | Không bypass qua entrypoint khác | Integration/DB grants |
| TB-35 | Workload có mTLS nhưng job expired | Không xuất dữ liệu | Service + business PEP |
| TB-36 | Client đúng scope nhận grant còn hạn rồi khóa resource | Policy/resource state được kiểm tra | Không sửa trạng thái đã khóa |

### Đọc kết quả đúng

- Test biên phải dùng **cùng clock source của PDP** hoặc fake clock đáng tin trong môi trường test.
- Negative test cross-tenant phải dùng tài nguyên có thật; không suy ra từ ID không tồn tại.
- Khi kiểm tra worker, phải xác minh **worker đã nhận và xử lý/từ chối job** trước khi kết luận.
- Với pre-signed URL, thử trên storage thật hoặc môi trường tương đương; một mock trả `403` không chứng minh URL đã phát bị chặn.
- Với concurrency, cần tái hiện được race và kiểm tra commit/side effects, không chỉ response.
- Positive baseline cho người có quyền là bắt buộc; mọi test đều thất bại vì service down không chứng minh quyền thời hạn.

## 32. Jest/Vitest: kiểm tra đúng điểm hết hạn và thu hồi

Các helper là **pseudocode kiểm thử tích hợp**, cần được triển khai trong codebase. Không dùng dữ liệu người dùng hoặc credential thật.

```ts
describe("Ủy quyền có thời hạn", () => {
  let fx: TemporaryGrantFixture;

  beforeEach(async () => {
    fx = await createTemporaryGrantFixture({
      tenantIds: ["school-a", "school-b"],
      useControllableServerClock: true,
      captureSideEffects: true
    });
  });

  afterEach(async () => {
    await fx.cleanup();
  });

  it("cho phép đúng scope khi grant còn hiệu lực", async () => {
    const grant = await fx.createReviewGrant({
      subject: fx.temporaryTeacherA,
      course: fx.courseA,
      notBeforeMs: 1000,
      expiresAtMs: 9000
    });
    fx.clock.setTime(2000);

    const result = await fx.gradesApi.as(fx.temporaryTeacherA)
      .reviewCourse(fx.courseA.id);

    expect(result.status).toBe(200);
    expect(result.usedGrantId).toBe(grant.id);
  });

  it("tại chính expiresAt thì không còn quyền", async () => {
    await fx.createReviewGrant({
      subject: fx.temporaryTeacherA,
      course: fx.courseA,
      notBeforeMs: 1000,
      expiresAtMs: 9000
    });
    fx.clock.setTime(9000);
    const before = await fx.sideEffects.snapshot();

    const result = await fx.gradesApi.as(fx.temporaryTeacherA)
      .reviewCourse(fx.courseA.id);

    expect([403, 404]).toContain(result.status);
    expect(await fx.sideEffects.snapshot()).toEqual(before);
  });

  it("thu hồi trước hạn chặn request kế tiếp", async () => {
    const grant = await fx.createReviewGrant({
      subject: fx.temporaryTeacherA,
      course: fx.courseA,
      notBeforeMs: 1000,
      expiresAtMs: 9000
    });
    fx.clock.setTime(2000);
    await fx.adminRevoke(grant.id);
    await fx.awaitRevocationPropagationWithinContract();

    const result = await fx.gradesApi.as(fx.temporaryTeacherA)
      .reviewCourse(fx.courseA.id);
    expect([403, 404]).toContain(result.status);
  });

  it("token còn hạn không làm sống lại grant hết hạn", async () => {
    await fx.createReviewGrant({
      subject: fx.temporaryTeacherA,
      course: fx.courseA,
      notBeforeMs: 1000,
      expiresAtMs: 9000
    });
    const token = await fx.issueTestAccessToken({
      subject: fx.temporaryTeacherA,
      expiresAtMs: 30000
    });
    fx.clock.setTime(10000);

    const result = await fx.gradesApi.withToken(token)
      .reviewCourse(fx.courseA.id);
    expect([403, 404]).toContain(result.status);
  });

  it("worker không xuất khi job hết hiệu lực", async () => {
    const job = await fx.createExportJob({
      requestedBy: fx.temporaryTeacherA,
      course: fx.courseA,
      mode: "REVALIDATE_AT_EXECUTION",
      expiresAtMs: 9000
    });
    fx.clock.setTime(9000);
    const before = await fx.reports.snapshot();

    await fx.queue.publish({ jobId: job.id, eventId: "event-1" });
    await fx.worker.waitForDecision(job.id);

    expect(await fx.reports.snapshot()).toEqual(before);
  });

  it("PDP lỗi không mở quyền hay phát báo cáo", async () => {
    fx.policy.simulateUnavailable();
    const before = await fx.sideEffects.snapshot();

    const result = await fx.gradesApi.as(fx.temporaryTeacherA)
      .requestExport(fx.courseA.id);
    expect(result.status).toBe(503);
    expect(await fx.sideEffects.snapshot()).toEqual(before);
  });
});
```

### Giới hạn của bộ test minh họa

Các timestamp `1000`, `9000` là thời gian test nhân tạo. Fixture phải kiểm soát cùng nguồn thời gian được use case/PDP dùng; không chỉ sửa đồng hồ của browser. Cần thêm test actual DB transaction, JWT validation và storage signed URL tùy kiến trúc.

Nếu test sử dụng cache quyền hoặc cơ chế thu hồi bất đồng bộ, hãy cấu hình **SLA/TTL cụ thể** và xác minh bên nhận đã nhận cập nhật. Không coi một request lỗi do mạng là bằng chứng expiry hoặc revoke đúng.

## 33. Case study: ủy quyền một tuần cho giảng viên thỉnh giảng

### 33.1. Bối cảnh

Trường A cho giảng viên thỉnh giảng T đánh giá bài nộp của một lớp trong bảy ngày. T có thể **đọc bài nộp và ghi nhận xét** nhưng không được thay điểm công bố, cấp role hoặc xem lớp khác.

Hệ thống có web/API, grading worker, queue, export service, cache permission và storage báo cáo. Người phụ trách cấp quyền bằng giao diện quản trị.

### 33.2. Thiết kế ban đầu

```text
Admin UI:
  Ghi role=reviewer, expiresAt=2027-01-15.

Grades API:
  Chỉ kiểm tra role=reviewer, không kiểm tra expiresAt.

Export API:
  Tin roles[] từ JWT được phát một lần trong 24 giờ.

Queue:
  Lưu approved=true và tenantId từ request.

Worker:
  Dùng admin DB role, không kiểm tra grant theo giờ chạy.

Download:
  Phát URL ký 30 ngày, dù grant chỉ còn một giờ.

Cache:
  ALLOW có TTL cố định 24 giờ.
```

### 33.3. Các rủi ro

| Rủi ro | Nguyên nhân | Tác động |
| --- | --- | --- |
| R1: Quyền không tự kết thúc | API bỏ `expiresAt` | T vẫn xem/sửa ngoài hạn |
| R2: Token kéo dài grant | API chỉ xét JWT `exp` | Quyền còn sau khi grant hết hạn |
| R3: Sai resource/tenant | Job dùng scope tự khai | Truy cập ngoài lớp/trường được phép |
| R4: Worker bỏ kiểm tra tại t2 | Queue bypass HTTP PEP | Xuất dữ liệu sau hạn |
| R5: Capability tải quá dài | Signed URL 30 ngày | Tiếp tục tải sau khi mất quyền |
| R6: Cache stale | ALLOW TTL lớn hơn grant | Cho truy cập sau expiry/revoke |
| R7: Parent delegation không giới hạn | Người được cấp tự mời người khác | Quyền lan vượt scope/thời gian |
| R8: DB role rộng | Worker có admin DB | Bypass logic use case |
| R9: Cleanup bị trễ | Đợi cron đổi status | Quyền không được chặn đúng biên |
| R10: Clock drift | API/PDP lệch giờ | Grant có thể sống quá thời hạn hợp đồng |

### 33.4. Thiết kế lại

1. **Grant store:** chứa subject/issuer/action/resource/tenant/`notBefore`/`expiresAt`/status/version, với constraints và audit.
2. **Issuance PEP:** kiểm tra `grants.create`, ngăn tự cấp rộng hơn và yêu cầu approval đúng policy.
3. **Grades API PEP:** kiểm tra grant theo resource/time/revocation, phân biệt `grades.review` với `grades.publish`.
4. **Export API:** nếu T được phép xuất một phần dữ liệu, cấp action `grades.export` riêng; không suy ra chỉ từ `review`.
5. **Job store:** lưu scope có thẩm quyền và authorization mode; queue chỉ gửi reference.
6. **Worker:** có workload identity riêng, xác minh job và thời điểm sử dụng; không dùng `approved=true` từ message.
7. **Download PEP:** kiểm tra action/report và phát capability không vượt thời hạn cho phép; nếu cần thu hồi nhanh thì chọn đường tải có kiểm tra online.
8. **Cache:** không cho ALLOW sống vượt grant; có invalidation/revocation version theo SLA.
9. **Data layer:** grants/IAM/RLS/conditional query giảm đường bypass; không dùng DB admin trong worker thông thường.
10. **Observability:** theo dõi expired/revoked grant bị thử sử dụng, job chạy muộn và signed URL còn hiệu lực.

### 33.5. Luồng quyết định mới

```mermaid
flowchart TD
    REQUEST["T yêu cầu review/export"] --> AUTHN["Xác thực subject"]
    AUTHN --> RES["Nạp resource/tenant/state"]
    RES --> POLICY["PDP: action+resource+scope+time+revocation"]
    POLICY --> DEC{"Decision"}
    DEC -->|"ALLOW"| EXEC["PEP: thực thi action có giới hạn"]
    DEC -->|"DENY"| STOP["Không đọc/ghi"]
    DEC -->|"UNAVAILABLE"| STOP
    EXEC --> DB[("Scoped DB / private storage")]
    EXEC --> JOB["Nếu async: job có scope + expiry"]
    JOB --> WORK["Worker PEP đánh giá theo mode"]
    WORK --> POLICY
```

### 33.6. Một quyết định nghiệp vụ phải làm rõ

Giả sử T yêu cầu xuất báo cáo lúc 09:55 và grant hết hạn lúc 10:00. Worker nhận job lúc 10:05.

**Lựa chọn A:** doanh nghiệp yêu cầu quyền còn hiệu lực khi worker bắt đầu → job bị từ chối/hủy hoặc cần quyền mới.

**Lựa chọn B:** doanh nghiệp cho phép tạo một bounded export capability đến 10:10, được phê duyệt tại 09:55 → worker có thể xuất trong phạm vi và cửa sổ này; capability có nguồn cấp và chính sách riêng, không phải việc bỏ qua expiry.

Cả hai có thể hợp lý tùy nghiệp vụ, nhưng **phải được quyết định trước** và test đúng hợp đồng, không để worker tự quyết.

### 33.7. Rủi ro còn lại và đánh đổi

Kiểm tra quyền tại thời điểm sử dụng tăng truy vấn/latency và phụ thuộc vào PDP/grant store. Token ngắn hạn tăng nhu cầu refresh; thu hồi nhanh làm cache phức tạp hơn. Các signed URL đã phát có thể có cửa sổ tiếp tục hoạt động, và transaction quyền–dữ liệu phân tán khó bảo đảm chặn tại đúng millisecond.

Đổi lại, tổ chức có thể chỉ ra **quyền nào đang tồn tại, hết khi nào, ai cấp, ai sử dụng và đường nào vẫn có quyền sau khi thu hồi**. Rủi ro còn lại phải được ghi nhận, không che bằng nhãn “temporary”.

## 34. Mẫu ADR: ủy quyền có thời hạn cho quyền nhạy cảm

```text
ADR ID: AUTHZ-009
Title: Time-bound delegation cho lớp và báo cáo

Context:
  Temporary teachers, JIT support, export jobs và signed URLs.

Assets:
  Grades, submissions, reports, role assignment, tenant data.

Threats:
  Overbroad grant, expiry ignored, stale ALLOW, wrong-tenant,
  token refresh extends authority, delayed jobs, URL leakage.

Decision:
  - Grant: issuer, subject, action, resource, tenant,
    notBefore, expiresAt, state, parent, version.
  - Issuance PEP kiểm tra grants.create và policy TTL/scope.
  - Explicit DENY/REVOKED và parent dependency theo policy.
  - Resource PEP kiểm tra grant + policy tại điểm sử dụng.
  - Không tin thời gian/role/tenant do client tự khai.
  - Không có grant thiếu expiry cho loại quyền này.
  - Token/capability audience/scope/expiry ràng buộc đúng.
  - Worker có authorizationMode được phê duyệt.
  - Download bảo vệ report và capability TTL.
  - DB/IAM/storage hạn chế quyền hiệu lực.

Time semantics:
  - UTC, [notBefore, expiresAt).
  - Định nghĩa quyền tại request/commit/stream/job.
  - Đồng bộ server clock, clock skew policy rõ.

Revocation:
  - Nguồn grant có thẩm quyền, event/invalidation/TTL.
  - SLA chấm dứt quyền tại mọi PEP.
  - Quy tắc thu hồi child grant, job, URL được xác định.

Failure:
  - PDP, grant store, time source lỗi -> không mở quyền.
  - Không dùng cached ALLOW vô hạn hoặc admin fallback.

Verification:
  - Positive/negative tests theo subject/action/resource/tenant.
  - Test biên nbf/exp, revoke, parent, TTL, refresh token.
  - Job delay, WebSocket, URL, cache, DB TOCTOU.
  - Đo side effects và revocation latency ở runtime.

Trade-offs:
  - Availability của policy store, latency, token/cache rollout,
    transactional consistency và thời hạn signed URL.

Residual risks:
  - Clock drift trong cửa sổ được chấp nhận.
  - Token hoặc URL đã phát sống tới TTL có thể còn dùng.
  - Policy sai, compromised admin hoặc bypass DB.

Owners/review triggers:
  Business owner, Security, Backend, Platform.
  Thay grant type, max TTL, policy, job, revocation SLA,
  token issuer, storage URL hoặc trust boundary.
```

## 35. Quy trình triển khai trước khi mở quyền tạm thời

1. **Xác định tài sản và action**: xem, nhận xét, sửa, công bố, xuất, tải, cấp quyền.
2. **Chọn chủ sở hữu policy** và ai có quyền yêu cầu/phê duyệt/cấp.
3. **Định nghĩa grant schema**: subject, issuer, action, resource, tenant, nbf, exp, status, parent, version.
4. **Xác định nguồn thời gian** và cách xử lý timezone/clock drift.
5. **Đặt TTL tối đa và giới hạn scope** theo độ nhạy cảm.
6. **Thiết kế cấp quyền/ủy quyền lại**: không vượt quyền issuer hoặc parent theo policy.
7. **Thiết kế thu hồi**: trạng thái, cascade, cache invalidation, token/job/URL và SLA.
8. **Đặt PEP** ở REST, GraphQL, worker, stream, download và mọi đường tới tài sản.
9. **Quy định thời điểm kiểm tra**: request, execute, commit, read/stream và cấp capability.
10. **Thiết kế consistency** khi expiry/revoke cạnh tranh với DB write.
11. **Hạn chế credential runtime**: scoped DB grants, IAM, queue ACL và storage.
12. **Chọn cơ chế quan sát**: audit grant lifecycle, decision reason, revocation latency.
13. **Viết positive/negative/fault tests**, nhất là biên thời gian, parent và đường bất đồng bộ.
14. **Chạy runtime validation** bằng identities, token, storage và network thực tế.
15. **Review ADR và residual risk**, giới hạn bất kỳ ngoại lệ hoặc grace period nào.

## 36. Bài tập thực hành: quyền đánh giá bài trong bảy ngày

Hệ thống nhiều tenant có giảng viên thỉnh giảng T ở School-A. Quản trị viên tạo một quyền `grades.review` cho `course-A1` từ `2027-02-01T00:00:00Z` tới `2027-02-08T00:00:00Z`. T được đọc bài và ghi nhận xét, không được sửa điểm công bố, xuất danh sách học viên hoặc cấp quyền.

Hiện trạng:

```text
Web API:
  kiểm tra role=reviewer nhưng bỏ expiresAt.

JWT:
  exp=2027-02-09; refresh endpoint tiếp tục cấp scope review.

Worker:
  nhận message {courseId, tenantId, approved=true};
  tạo report kể cả khi nhận job sau ngày 08/02.

Signed URL:
  cấp quyền tải report 14 ngày.

PDP:
  cache ALLOW 24 giờ, không invalidation khi revoke.

Database:
  worker có role SELECT mọi tenant.
```

### Câu hỏi

1. Xác định **ít nhất tám lỗi hoặc rủi ro** liên quan thời gian, scope, authority và đường bypass.
2. Định nghĩa grant đầy đủ và phép kiểm tra hiệu lực `[notBefore, expiresAt)`.
3. Thiết kế PEP cho API review, worker và download; phân biệt action của từng nơi.
4. Đề xuất cách cấp quyền dẫn xuất nếu T cần gọi một công cụ hỗ trợ trong 20 phút.
5. Chọn mô hình job chạy sau khi T hết quyền và giải thích lý do.
6. Thiết kế thu hồi tại 15:00 ngày 04/02 với SLA rõ; xem xét cache, token, URL và job.
7. Viết **hai positive tests, mười negative/fault tests** và các side effects cần đo.
8. Nêu trade-off nếu quyền phải chặn đúng thời điểm commit khi grant store ở DB khác.

### Hướng giải tham khảo

**Rủi ro:** API bỏ expiry; JWT sống quá grant; refresh cấp lại scope; worker tin context tự khai; job chạy sau expiry; signed URL dài hơn grant; cache ALLOW stale; revoke không có propagation; DB role quá rộng; thiếu action `export` riêng; tenant từ message có thể giả.

**Grant:** subject=T, issuer=quản trị viên có thẩm quyền, action=`grades.review`, resource=`course-A1`, tenant=School-A, nbf/exp nêu trên, status ACTIVE, revocation/version và lý do. Mọi PEP cần xác minh identity, tenant/resource, thời gian và policy; tại `2027-02-08T00:00:00Z` phải hết hạn.

**Derived grant:** công cụ hỗ trợ chỉ được nhận action/resource nằm trong tập được ủy quyền, audience đúng và `expiresAt` không muộn hơn parent; nếu T không có quyền delegate, cần issuer/approver hợp lệ riêng.

**Worker:** nếu business đòi revalidate ở execution, job tới sau hạn bị từ chối. Nếu có bounded delegation độc lập, phải ghi capability/scope/TTL/approval riêng và chọn điểm kiểm tra hiệu lực. **Không suy ra quyền từ `approved=true`**.

**Revocation:** ghi REVOKED có thẩm quyền, phát invalidation/version, buộc PEP/worker/cache hết chấp nhận trong SLA; đánh giá cách dừng signed URL và kết nối đang mở. Nếu URL không thể thu hồi tức thời, ghi nhận giới hạn và chọn đường tải có PEP online cho dữ liệu nhạy cảm.

**Positive tests:** T review đúng lớp trong hạn; quản trị viên được cấp quyền `grants.create` hợp lệ với TTL cho phép. **Negative/fault tests:** trước nbf; đúng exp; sau exp; T thử course School-B; T yêu cầu `grades.export`; T tự tăng `expiresAt`; JWT chưa exp nhưng grant hết hạn; child TTL vượt parent; revoke rồi cache stale; PDP timeout; worker đến sau hạn; report download ngoài scope; signed URL sống quá bound. Mỗi ca bị từ chối cần xác nhận không phát sinh ghi nhận xét/điểm/job/report/file trái quyền.

**DB khác:** yêu cầu “quyền phải còn hiệu lực ở commit” cần mô hình consistency có thể thực thi; gọi PDP trước rồi ghi ở DB khác không tự loại race. Có thể cân nhắc transaction chung nếu kiến trúc hỗ trợ, bounded lease/version check với giới hạn được duyệt, hoặc thiết kế workflow tránh thao tác không thể đảo ngược sau expiry.

## 37. Những ngộ nhận thường gặp

**“Grant có `expiresAt` là tự hết hạn.”** Không nếu các PEP không kiểm tra hoặc chỉ dựa vào cron thay status.

**“JWT chưa hết hạn nên user vẫn có quyền.”** Token lifetime và quyền tài nguyên là những điều kiện khác nhau.

**“Refresh token giúp người dùng tự gia hạn mọi delegated grant.”** Refresh credential không phải hành động `grants.renew` được ủy quyền.

**“TTL năm phút đủ bù cho scope admin toàn tenant.”** Rủi ro vẫn lớn trong năm phút; cần giới hạn action/resource/audience.

**“Hết hạn là phải xóa bản ghi grant.”** Expiry có thể được thực thi khi đánh giá; lưu metadata/audit theo chính sách có ích cho truy vết, cleanup là một trách nhiệm khác.

**“Ngày hết hạn hiển thị đúng trên UI chứng minh backend đã chặn.”** User có thể gọi API/worker trực tiếp hoặc giữ signed URL.

**“Người có quyền sử dụng đương nhiên có quyền cấp lại cho người khác.”** Delegation/issuance thường là action riêng, cần policy.

**“Child grant có TTL riêng nên parent hết hạn không liên quan.”** Điều này phụ thuộc mô hình: khi child phải phụ thuộc parent, không được sống lâu hơn hoặc vượt thẩm quyền cha.

**“Thu hồi grant trong DB làm mọi token/URL lập tức vô hiệu.”** Self-contained token, cache và capability đã cấp có thể còn được chấp nhận theo cơ chế hiện hành.

**“Worker tạo job trước expiry thì luôn được chạy sau expiry.”** Cần chọn revalidate, bounded delegation hoặc approved snapshot và kiểm tra đúng mô hình.

**“Chỉ kiểm tra quyền ở đầu request là đủ.”** Nếu quyền/resource đổi trước commit hoặc stream kéo dài, cần phân tích TOCTOU và authorization-time semantics.

**“`CURRENT_TIMESTAMP` trong SQL là đồng hồ tại từng statement/commit ở mọi DB.”** Ngữ nghĩa phụ thuộc hệ quản trị và loại timestamp; cần xác minh transaction semantics.

**“Clock skew tolerance càng lớn càng tốt cho ổn định.”** Leeway có thể kéo dài cửa sổ chấp nhận của credential; phải đánh giá theo mức nhạy cảm.

**“Pre-signed URL bí mật là không cần quyền khi cấp.”** Cần kiểm tra resource/action trước khi cấp URL và giới hạn capability được phát.

**“Đã có mTLS thì delegated job được đọc mọi course.”** mTLS xác thực workload; không thay policy user/job/resource.

**“Test trả `403` là đủ.”** Có thể side effect đã xảy ra; cần xác minh DB, job, queue, stream và storage.

## 38. Checklist review ủy quyền có thời hạn

- [ ] Đã phân biệt grant, credential, session, capability và job authorization?
- [ ] Mọi loại quyền tạm thời có purpose, owner, action, resource và tenant cụ thể?
- [ ] `subjectId`, `issuerId`, `notBefore`, `expiresAt`, status/version có nguồn thẩm quyền?
- [ ] Có yêu cầu `notBefore < expiresAt` và max TTL theo policy?
- [ ] Missing/invalid expiry không tự thành quyền vô hạn?
- [ ] Thời gian được lưu với timezone rõ; có nguồn server clock tin cậy?
- [ ] Quyền tại `now = expiresAt` đã được định nghĩa và kiểm thử?
- [ ] Có đánh giá clock skew/leeway và SLA chấm dứt quyền?
- [ ] Caller không tự thay actor, issuer, action, tenant, `now` hoặc expiry?
- [ ] `grants.create` và `grants.renew` là action nhạy cảm được PEP kiểm tra?
- [ ] Người cấp có quyền delegate đúng action/resource/tenant không?
- [ ] Child grant không vượt scope/TTL của parent khi policy yêu cầu?
- [ ] Đã kiểm soát độ sâu delegation, vòng lặp và parent revocation?
- [ ] Approval/JIT/break-glass có lý do, owner, separation of duties và audit?
- [ ] Mỗi API/PEP kiểm tra subject–action–resource–context và grant time/state?
- [ ] Token được xác minh issuer/audience/scope/expiry và không thay object authorization?
- [ ] Refresh token/session không tự làm grant sống thêm?
- [ ] Có định nghĩa hiệu lực tại request, worker execution, commit, stream và download?
- [ ] Job store giữ scope/authorization mode; queue không tự là authority?
- [ ] Worker không tin `approved=true` hoặc tenant từ message không có nguồn?
- [ ] URL ký/capability có action/object/audience/TTL phù hợp với grant gốc theo policy?
- [ ] Cách thu hồi URL đã phát được xác định hoặc giới hạn còn lại được công nhận?
- [ ] WebSocket/stream dài có chính sách refresh/hủy khi quyền hết hiệu lực?
- [ ] Caching ALLOW không vượt grant expiry, có scope key và revocation/freshness policy?
- [ ] Thu hồi sớm có propagation/SLA thực tế và có test?
- [ ] TOCTOU giữa policy check và DB/storage side effect được phân tích?
- [ ] DB conditional update, transaction và clock semantics được kiểm chứng?
- [ ] DB/IAM/queue/storage role của workload chỉ có quyền tối thiểu?
- [ ] PDP/grant store/time source lỗi không làm `ALLOW` hoặc admin fallback?
- [ ] Negative tests phủ nbf/exp boundary, wrong subject/action/resource/tenant, revoke, parent, worker và cache?
- [ ] Positive baseline thật được chạy với grant đúng và tài nguyên có thật?
- [ ] Các ca denied có kiểm tra DB/job/queue/report/stream/storage trước–sau?
- [ ] Có audit grant creation/renew/revoke và decision outcome theo chính sách dữ liệu?
- [ ] Có ADR ghi ngữ nghĩa thời gian, SLA thu hồi, trade-off và rủi ro còn lại?
- [ ] Khi đổi TTL, token issuer, job mode, signed URL hoặc PEP mới có trigger review?

## 39. Điểm cần ghi nhớ

**Ủy quyền có thời hạn** chỉ hiệu quả khi thời hạn là **một điều kiện được thực thi**, không phải một trường hiển thị. Mỗi grant cần danh tính bên cấp/bên nhận, action, resource, tenant, `notBefore`, `expiresAt`, trạng thái thu hồi và quan hệ ủy quyền được quản lý rõ ràng. PEP/PDP phải đánh giá **đúng actor–action–resource–context tại thời điểm sử dụng theo hợp đồng**, không tin thời gian từ client hoặc đánh đồng JWT chưa hết hạn với quyền nghiệp vụ còn hiệu lực. Quyền dẫn xuất, job, WebSocket và pre-signed URL phải được ràng buộc về scope, audience, TTL và cách thu hồi; database/IAM/storage tiếp tục tạo phòng vệ chiều sâu. Bài toán khó nằm ở **expiry boundary, clock skew, revocation latency và TOCTOU**. Thiết kế tốt chọn rõ ngữ nghĩa thời gian, thất bại theo hướng bảo vệ hệ thống và có **kiểm thử runtime chứng minh grant hết hạn hoặc bị thu hồi không còn mở đường đọc, ghi hay xuất dữ liệu trái quyền**.

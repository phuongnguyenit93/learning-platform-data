# Least privilege cho dữ liệu cá nhân

> **Chương:** Truy cập và ủy quyền  
> **Phạm vi:** Thiết kế, triển khai và kiểm chứng **quyền truy cập tối thiểu** đối với dữ liệu cá nhân trong ứng dụng, API, database, hệ thống nội bộ, nền tảng phân tích và quan hệ nhà cung cấp. Kết nối quản lý truy cập với Privacy by Design, Privacy by Default, tối thiểu hóa dữ liệu, giới hạn mục đích, minh bạch, chia sẻ, lưu giữ, xóa, quyền của chủ thể và đánh giá rủi ro privacy.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Định nghĩa **least privilege**, phân biệt **authentication**, **authorization**, **consent**, **business approval** và **lawful basis**.
2. Giải thích vì sao chỉ cấp một vai trò `ADMIN` hoặc `SUPPORT` không đủ để bảo vệ dữ liệu cá nhân; cần giới hạn **đối tượng, bản ghi, trường, hành động, mục đích, bối cảnh và thời gian**.
3. So sánh **RBAC, ABAC, ReBAC**, quyền theo tenant, object-level authorization, field-level restriction và quyền tạm thời.
4. Lập ma trận **actor → task/purpose → resource → fields → operation → conditions → expiry** cho một ứng dụng có nhiều bộ phận và nhà cung cấp.
5. Nhận diện các lỗi IDOR/BOLA, BFLA, overfetching, mass assignment, role escalation, quyền của service account, bulk export và truy cập chéo tenant.
6. Thiết kế kiểm soát trên nhiều lớp: API gateway, Spring Security, service, repository/query, PostgreSQL Row-Level Security, DTO, data contract và audit.
7. Xử lý quyền tạm thời, hỗ trợ khẩn cấp (**break-glass**), phân quyền cho nhà cung cấp, tài khoản máy, offboarding và rà soát quyền định kỳ.
8. Kết hợp least privilege với **privacy notice, xử lý yêu cầu quyền của chủ thể, retention, PIA/DPIA** và giảm sử dụng dữ liệu ngoài mục đích.
9. Viết test tích cực/tiêu cực để chứng minh người dùng chỉ xem đúng thông tin cần cho nhiệm vụ của mình, kể cả khi cố sửa ID, tenant hoặc JSON.

## 1. Least privilege là gì?

**Least privilege (nguyên tắc đặc quyền tối thiểu)** yêu cầu mỗi người, dịch vụ, ứng dụng và quy trình chỉ có **những quyền cần thiết để thực hiện nhiệm vụ được phép**, với phạm vi và thời gian không rộng hơn nhu cầu thực tế.

Với **dữ liệu cá nhân**, cần xem hai lớp đồng thời:

- **Giới hạn truy cập:** ai có thể xem/sửa/xuất dữ liệu, vào bản ghi nào, các trường nào, khi nào và từ đâu.
- **Giới hạn xử lý:** vì sao họ cần dữ liệu, dữ liệu được phép dùng cho mục đích nào, điều kiện xử lý nào áp dụng và hành động có tương xứng với nhiệm vụ không.

Ví dụ, nhân viên hỗ trợ cần xem **trạng thái giao dịch** và **một kênh liên hệ phù hợp** để xử lý ticket. Họ không vì vậy cần xem mọi bản ghi giao dịch, dữ liệu sức khỏe, số định danh hoặc toàn bộ lịch sử quảng cáo của khách hàng.

### 1.1. Câu hỏi thực hành

> “Nếu bỏ quyền này hoặc bớt một trường dữ liệu, người hoặc service có còn hoàn thành được nhiệm vụ đã được phê duyệt không? Nếu có, tại sao chúng ta vẫn cấp quyền đó?”

Đây là cách kết nối least privilege với **data minimization**: không chỉ giảm dữ liệu thu thập mà còn giảm dữ liệu **được nhìn thấy, sao chép, xuất, phân tích và chia sẻ**.

### 1.2. Không đồng nghĩa “chặn mọi thứ”

Ít quyền hơn không phải luôn tốt hơn nếu khiến người dùng không thể nhận dịch vụ thiết yếu hoặc làm quy trình xử lý yêu cầu quyền bị đình trệ. Mục tiêu là **quyền vừa đủ cho mục đích hợp lệ**, không phải số lượng quyền bằng không.

Ví dụ, dịch vụ giao vé cần gửi vé tới người đã đăng ký; nó có thể được phép dùng email đúng phạm vi. Nhưng một service quảng cáo không tự thừa hưởng quyền gửi vé.

## 2. Vì sao least privilege quan trọng với privacy?

Nguyên tắc này giảm cả **khả năng xảy ra sự cố** lẫn **phạm vi hậu quả**:

| Trường hợp | Khi quyền quá rộng | Khi áp dụng least privilege |
| --- | --- | --- |
| Nhân viên tò mò | Có thể xem hồ sơ người quen, khách nổi tiếng | Chỉ xem hồ sơ được giao, đúng trường |
| Tài khoản bị chiếm | Kẻ tấn công tải cả database | Phạm vi truy cập bị giới hạn theo nhiệm vụ/tenant |
| Lỗi ở endpoint | IDOR cho phép lấy dữ liệu người khác | Kiểm tra object/tenant tại server và lớp dữ liệu |
| Dùng dữ liệu ngoài mục đích | Nhân viên phân tích xuất cả email, điểm cá nhân | Data mart chỉ có số liệu cần, quyền export riêng |
| Lộ khóa service | Token có thể đọc/ghi mọi hệ thống | Scope hẹp, TTL ngắn và key rotation |
| Đối tác gửi thư | Nhận toàn bộ hồ sơ khách hàng | Chỉ nhận email và nội dung thư cần |
| Restore/backup | Nhân viên vận hành có thể xem dữ liệu thô | Quyền khôi phục tách khỏi quyền xem nội dung |
| Nhà cung cấp hết hợp đồng | Vẫn đăng nhập được và export | Quyền bị thu hồi đúng thời điểm và có đối soát |

Một quyền quá rộng không nhất thiết dẫn tới vi phạm ngay. Tuy nhiên nó tạo **bề mặt rủi ro**: dữ liệu có thể được sử dụng hoặc tiết lộ ngoài kỳ vọng, kể cả khi không có hacker.

### 2.1. Rủi ro riêng tư có thể tồn tại dù hệ thống “an toàn”

Giả sử nhân viên Support được cấp quyền truy cập hợp lệ đến mọi hồ sơ học viên. Họ dùng quyền đó để xếp hạng người học theo thông tin cá nhân, dù tổ chức chưa có mục đích hoặc điều kiện xử lý tương ứng.

Không có lỗi xác thực hoặc cuộc tấn công, nhưng có thể có **privacy risk từ xử lý đúng theo quyền kỹ thuật nhưng sai mục đích**. Vì thế least privilege cần đi cùng **purpose limitation và governance**, không thay thế chúng.

## 3. Phân biệt authentication, authorization và lawful processing

Những khái niệm này thường bị trộn trong thiết kế API.

| Thành phần | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Authentication (AuthN)** | Người/service gọi là ai? | JWT/session/mTLS xác minh principal |
| **Authorization (AuthZ)** | Principal được làm gì với tài nguyên nào? | Học viên chỉ xem tiến độ của chính mình |
| **Least privilege** | Tập quyền đã cấp có nhỏ nhất hợp lý cho nhiệm vụ không? | Support chỉ đọc field cần cho ticket |
| **Purpose limitation** | Dữ liệu đang được dùng cho mục đích nào đã được xác định? | Không dùng log an ninh để tiếp thị |
| **Lawful basis/processing conditions** | Điều kiện pháp luật áp dụng cho xử lý đã được đáp ứng chưa? | Review bởi Privacy/Legal theo hoạt động |
| **Consent/preference** | Khi hoạt động cần sự đồng ý/lựa chọn, trạng thái có hiệu lực và đúng phạm vi không? | Bản tin tùy chọn không gửi sau khi rút |
| **Privacy notice** | Chủ thể được thông tin về hoạt động và quyền như thế nào? | Mô tả mục đích, nhóm dữ liệu, bên nhận |
| **Audit/accountability** | Có chứng cứ hành động được phép và đã xảy ra đúng phạm vi không? | Actor, purpose, action, scope, decision |

**AuthN thành công không có nghĩa AuthZ thành công. AuthZ thành công không chứng minh hoạt động phù hợp pháp luật. Consent hợp lệ ở một mục đích không tự cấp quyền trên mọi hồ sơ.**

### 3.1. Ba lỗi suy luận điển hình

- “User đã đăng nhập, nên được gọi `GET /users/{id}`.” **Sai** nếu ID thuộc người khác.
- “Service account có quyền `SELECT`, nên có thể export sang đối tác mới.” **Sai** nếu mục đích hoặc bên nhận không được đánh giá.
- “Đã có checkbox đồng ý, nên kỹ sư được xem mọi dữ liệu.” **Sai** vì lựa chọn của chủ thể không thay kiểm soát theo nhiệm vụ, quyền hạn và mục đích.

## 4. Mô hình một quyết định truy cập có đủ ngữ cảnh

Một quyết định quyền tối thiểu có thể được mô tả:

```text
Principal + Action + Resource + Relationship
+ Purpose/Task + Fields + Context + Time
+ Applicable Conditions  ->  Permit / Deny / Review
```

| Chiều | Câu hỏi | Ví dụ |
| --- | --- | --- |
| Principal | Ai hoặc service nào thực hiện? | Học viên, giảng viên được giao, Support, worker |
| Action | Đọc, cập nhật, xuất, xóa, chia sẻ hay cấp quyền? | `READ_SUMMARY`, `UPDATE_PHONE`, `EXPORT` |
| Resource | Hồ sơ/ticket/đơn hàng/bản ghi nào? | `progressId` của học viên A |
| Relationship | Principal liên hệ với resource ra sao? | Chính chủ, giáo viên đúng lớp, agent đúng ticket |
| Purpose/task | Nhiệm vụ cụ thể là gì? | Giải quyết ticket #123, giao vé, báo cáo thống kê |
| Fields | Những thuộc tính nào cần? | Trạng thái, mã đơn, không kèm ghi chú y tế |
| Context | Tenant, bộ phận, trạng thái, kênh, vùng truy cập? | Tenant X, ticket đang mở |
| Time | Quyền có hiệu lực đến khi nào? | Khi ticket đóng hoặc hết 30 phút |
| Condition | Điều kiện xử lý và biện pháp bổ sung? | Review, lựa chọn khi cần, kiểm soát chia sẻ |

Nếu một API chỉ kiểm tra `ROLE_SUPPORT` nhưng bỏ qua `Resource`, `Relationship` và `Fields`, đây thường là quyền quá rộng.

### 4.1. Ví dụ minh họa

**Yêu cầu:** Support Agent C muốn xem tình trạng đơn hàng #987.

- C đã xác thực bằng tài khoản công việc.
- Ticket #456 được phân công cho C, liên quan đến đơn #987.
- Mục đích: hỗ trợ tình trạng giao hàng.
- Chỉ cần `orderStatus`, `deliveryWindow`, `lastCarrierUpdate`.
- Không cần `paymentToken`, `healthNote`, `otherOrders`.
- Quyền có hiệu lực trong khi ticket được giao và còn mở.

Một quyết định `PERMIT` phải giới hạn **đúng những trường và bản ghi trên**. Không đủ nếu backend đọc full entity rồi trả một JSON rất lớn với mọi thuộc tính.

## 5. Các mô hình kiểm soát truy cập

### 5.1. Role-Based Access Control (RBAC)

**RBAC** gán quyền theo vai trò như `LEARNER`, `TEACHER`, `SUPPORT`, `ANALYST`, `ADMIN`.

Ưu điểm:

- Dễ quản lý những nhóm quyền ổn định.
- Hữu ích cho chức năng cấp hệ thống: ai có thể dùng dashboard hoặc quản lý metadata.
- Dễ gắn với IAM/SSO và quy trình cấp, thu hồi vai trò.

Hạn chế:

- Role không nói học viên nào thuộc giáo viên nào.
- `SUPPORT` không cho biết nhân viên được phân công ticket nào.
- `ANALYST` không xác định field hoặc purpose được phép.
- Role explosion khi tạo thêm hàng trăm tên vai trò để mô phỏng mọi hoàn cảnh.

**Kết luận:** RBAC là lớp nền, **không phải toàn bộ chính sách truy cập dữ liệu cá nhân**.

### 5.2. Attribute-Based Access Control (ABAC)

**ABAC** dùng thuộc tính principal, resource, hành động và bối cảnh.

Ví dụ:

```text
permit khi:
  actor.department == "Support"
  AND ticket.assignedAgentId == actor.id
  AND ticket.status == "OPEN"
  AND requestedFields subsetOf supportApprovedFields
```

ABAC giúp giới hạn theo thuộc tính nhưng cần chú ý:

- Thuộc tính phải đến từ nguồn **tin cậy**.
- Không để client tự khai `department=Support` hoặc `assigned=true`.
- Thuộc tính cần cập nhật khi chuyển nhóm, đóng ticket hoặc đổi vai trò.
- Quy tắc phức tạp phải được test, kiểm tra conflict và hiệu lực.

### 5.3. Relationship-Based Access Control (ReBAC)

**ReBAC** dựa trên quan hệ, ví dụ:

- Học viên là chủ sở hữu hồ sơ tiến độ.
- Giảng viên đang phụ trách lớp có học viên đó.
- Nhân viên hỗ trợ được gán một ticket.
- Người giám hộ có quan hệ được xác minh theo quy định liên quan.

Quan hệ có thể thay đổi: giáo viên đổi lớp, nhân viên rời nhóm, phụ huynh/người đại diện thay đổi tình trạng. Không nên giữ quyền cũ sau khi quan hệ đã kết thúc.

### 5.4. Kết hợp nhiều mô hình

Trong hệ thống thực:

```text
RBAC: "TEACHER" được phép dùng tính năng lớp học
ABAC: tenant khớp, lớp còn hoạt động, resource đúng trạng thái
ReBAC: giáo viên thực sự được phân công lớp của học viên
Field control: chỉ tiến độ cần cho việc giảng dạy
Purpose control: hỗ trợ học tập, không xuất cho quảng cáo
```

Một policy engine có thể kết hợp các điều kiện hoặc dùng service-level checks. Điểm then chốt là **chính sách phản ánh nhiệm vụ thực**, không phải tên công nghệ.

## 6. Object-level authorization: hàng rào chống IDOR/BOLA

IDOR (Insecure Direct Object Reference) và BOLA (Broken Object Level Authorization) thường xảy ra khi endpoint nhận một ID nhưng không xác minh người gọi có quyền với **bản ghi cụ thể đó**.

Ví dụ:

```http
GET /api/progress/1001
Authorization: Bearer <token-of-learner-A>
```

Người gọi đổi ID:

```http
GET /api/progress/1002
Authorization: Bearer <token-of-learner-A>
```

Nếu ID 1002 thuộc học viên B và server chỉ kiểm tra “đã đăng nhập”, dữ liệu B có thể bị tiết lộ.

### 6.1. Không giải quyết bằng ID khó đoán

UUID v4 có thể làm đoán ID khó hơn, nhưng **không thay kiểm soát quyền trên đối tượng**. Link từ log, email hoặc browser history có thể bị lộ; nếu biết ID mà xem được dữ liệu là vẫn có lỗi authorization.

### 6.2. Bám phạm vi từ truy vấn

Thay vì:

```java
// Sai nếu chỉ kiểm tra authentication.
return progressRepository.findById(progressId)
    .orElseThrow(NotFoundException::new);
```

Hãy dùng truy vấn theo principal được xác thực và tenant:

```java
return progressRepository
    .findByIdAndLearnerIdAndTenantId(
        progressId, authenticatedLearnerId, trustedTenantId)
    .orElseThrow(NotFoundException::new);
```

Trong Spring Data JPA, tên phương thức phía trên là ví dụ **repository method được ứng dụng định nghĩa theo entity thực tế**. Cần bảo đảm `authenticatedLearnerId` và `trustedTenantId` không lấy tùy ý từ query/header do client kiểm soát.

### 6.3. Không tiết lộ tồn tại của resource

Với request không có quyền, nhiều ứng dụng chọn trả `404` thay vì `403` để tránh tiết lộ bản ghi có tồn tại, tùy hợp đồng API và bối cảnh. Nhưng status code **không phải biện pháp quyền chính**; database query và service phải chặn việc trả dữ liệu.

Cần kiểm tra cả response time, error body, count và export để hạn chế rò rỉ qua kênh phụ nếu rủi ro có ý nghĩa.

## 7. Field-level least privilege và data minimization

Quyền đọc một hồ sơ không có nghĩa được đọc **mọi trường của hồ sơ**.

Ví dụ `StudentEntity` chứa:

```text
studentId
displayName
email
courseId
completionStatus
assessmentScore
specialSupportNote
deviceFingerprint
internalFraudFlag
```

Các consumer khác nhau có nhu cầu khác nhau:

| Consumer | Trường được xem xét cho mục đích | Trường không tự cần |
| --- | --- | --- |
| Chính học viên | Bài học, trạng thái, điểm thuộc quyền phù hợp | Fingerprint và ghi chú nội bộ không thuộc phạm vi trả |
| Giáo viên được phân công | Thông tin tiến độ cần để hỗ trợ đúng lớp | Log bảo mật, thông tin của lớp khác |
| Support theo ticket | ID, trạng thái lỗi, kênh liên hệ phù hợp | Toàn bộ điểm, ghi chú đặc biệt không liên quan |
| Báo cáo tổng hợp | `courseId`, tuần, số hoàn thành | Email, tên, điểm cá nhân |
| Security | Metadata sự kiện cần để điều tra | Nội dung bài làm khi không có nhu cầu |
| Nhà cung cấp gửi email | Email và nội dung thông báo cần | Ghi chú hỗ trợ, hồ sơ học tập đầy đủ |
| Nhà cung cấp AI mới | Chỉ dữ liệu thuộc use case được đánh giá và duyệt | Không tự nhận full entity |

### 7.1. Tránh overfetching và mass assignment

**Overfetching:** API trả nhiều trường hơn người nhận cần. **Mass assignment:** endpoint nhận JSON và tự áp dụng trường nhạy cảm mà người gọi không được phép sửa.

Ví dụ, controller không nên nhận một `StudentEntity` chứa `role`, `tenantId`, `privacyFlags`, `internalRiskScore` rồi lưu trực tiếp:

```java
// Phản ví dụ: client có thể cố gán cả trường không được phép.
@PostMapping("/profiles")
public StudentEntity update(@RequestBody StudentEntity entity) {
    return repository.save(entity);
}
```

Thay bằng **request DTO allowlist**, phân quyền từng operation và ghi rõ trường được phép cập nhật. Với dữ liệu được suy luận hoặc lưu riêng, cần đường truy cập có owner và mục đích tương ứng.

### 7.2. Masking không thay authorization

Hiển thị `***1234` của số liên hệ có thể giảm mức tiết lộ trong UI nhưng không đủ nếu backend vẫn gửi số đầy đủ trong JSON. Cần **không đưa field vào response** hoặc kiểm soát chính xác khi field được cấp theo nhiệm vụ.

## 8. Scope theo tenant, tổ chức và quan hệ

Trong nền tảng đa tenant, một `ROLE_ADMIN` có thể chỉ là quản trị **tenant A**, không phải mọi tenant.

**Bảo đảm tối thiểu:**

- Tenant của resource được lấy từ data store hoặc nguồn tin cậy.
- Tenant của actor được xác định qua identity và membership đang có hiệu lực.
- Mọi truy vấn danh sách, detail, export, count và update đều bị giới hạn đúng tenant.
- API không tin `X-Tenant-Id` do client gửi nếu chưa kiểm tra membership.
- Worker chạy nhiều tenant không dùng một context cũ cho tenant tiếp theo.
- Phân tách cache, index, object storage key và export theo scope phù hợp.
- Cấp quyền tạm thời khi quản trị viên cần hỗ trợ tenant khác, có nhiệm vụ và audit.

### 8.1. Ví dụ nguy hiểm

```sql
-- Sai nếu gọi trong endpoint của quản trị viên một tenant:
SELECT * FROM learner_profile;
```

```sql
-- Cách nghĩ phù hợp hơn:
SELECT learner_id, display_name
FROM learner_profile
WHERE tenant_id = :trusted_tenant_id
  AND learner_id IN (:authorized_learner_ids);
```

Đây là minh họa query; trong production cần nguồn ID được ủy quyền và chiến lược query phù hợp, không tự xây một danh sách từ tham số client.

## 9. Least privilege cho nhân viên, nhà thầu và người hỗ trợ

Quyền con người thường thay đổi theo công việc. Một nhân viên chuyển từ Support sang Marketing không nên giữ nguyên quyền xem ticket cũ. Một nhà thầu hoàn tất nhiệm vụ không nên giữ tài khoản còn hoạt động.

### 9.1. Joiner–Mover–Leaver (JML)

- **Joiner:** cấp quyền dựa trên vai trò và nhiệm vụ đã xác minh, không sao chép quyền từ người có đặc quyền cao.
- **Mover:** kiểm tra lại mọi quyền khi chuyển vị trí, nhóm, lớp hoặc dự án; thu hồi quyền cũ không còn cần.
- **Leaver:** vô hiệu hóa danh tính, phiên, token, key, tài khoản vendor và quyền truy cập từ xa theo quy trình.
- **Periodic access review:** owner xác minh các quyền còn đúng người, đúng tác vụ và đúng phạm vi; theo dõi thu hồi đã hoàn thành.

### 9.2. Hạn chế quyền export và bulk access

Một nhân viên được phép **xem một hồ sơ** không tự được phép **xuất một triệu hồ sơ**.

Những operation nên xem xét quyền riêng:

- View single record.
- View masked field.
- View unmasked sensitive field.
- Bulk search.
- Export CSV/Excel.
- Print/download attachments.
- Change privacy preferences.
- Grant permissions.
- Access raw production database.
- Decrypt/manage encryption keys.
- Impersonate/support another account.

Chỉ đặt `ROLE_SUPPORT` rồi cho tất cả operation trên thường là **quyền quá rộng**, nhất là với dữ liệu cá nhân nhạy cảm.

### 9.3. Hỗ trợ theo ticket, không theo sự tò mò

Với support use case, có thể quy định:

> “Nhân viên C chỉ được đọc trường A/B/C của khách có ticket đang mở được giao cho C; quyền hết hiệu lực khi ticket đóng hoặc được chuyển; export hàng loạt và truy cập thông tin nhạy cảm cần quy trình riêng.”

Hãy xác nhận quan hệ giữa ticket và khách **tại server**, không chỉ dựa vào chuỗi do client khai `ticketId=...`.

## 10. Service account và machine-to-machine permissions

Không chỉ con người cần least privilege. **Service account** và token máy thường có phạm vi rộng, chạy liên tục và ít được chú ý.

Ví dụ:

- `ticket-email-sender` chỉ cần đọc email, mã vé và gửi qua provider được duyệt.
- `learning-report-worker` chỉ cần số liệu tổng hợp, không cần bảng định danh thô.
- `retention-disposer` cần quyền xóa/hạn chế theo policy và audit, không cần quyền export.
- `backup-operator` cần sao lưu/khôi phục có kiểm soát, không tự cần xem nội dung plaintext.
- `analytics-sdk` phải chịu giới hạn riêng về purpose/recipient và điều kiện lựa chọn.

### 10.1. Các nguyên tắc

1. Mỗi service có **identity riêng**, không dùng chung account `root` hoặc `admin`.
2. Quyền chỉ cho **operation, table/topic, tenant, scope** mà service cần.
3. Secret/token có **vòng đời và rotation**, không hardcode vào repository.
4. Có thể giới hạn token theo **audience, issuer, expiry, mTLS và resource scope**.
5. Không cho service tự cấp quyền rộng hơn hoặc impersonate mọi user nếu không có yêu cầu được kiểm soát.
6. Tách quyền đọc, ghi, export, xóa, quản trị schema, cấp quyền.
7. Worker phải kiểm tra **trạng thái chính sách và quyền ở thời điểm thực hiện** khi cần; job đã được queue không tạo quyền vĩnh viễn.
8. Audit hành động máy theo service identity, policy version và correlation reference, tránh full payload.

Một tài khoản máy bị lộ có thể gây tác động lớn hơn một tài khoản người dùng nếu nó được cấp quyền toàn bộ database và tất cả nhà cung cấp.

## 11. Least privilege trong chia sẻ với vendor và SDK

Nhà cung cấp được tham gia hệ thống **không tự động trở thành người nhận mọi dữ liệu**.

| Tình huống | Quyền có thể cần | Không tự cho phép |
| --- | --- | --- |
| Provider gửi vé | Email đích, nội dung/mã vé thuộc đăng ký | Trọn hồ sơ khách, điểm học và lịch sử giao dịch |
| Carrier giao hàng | Thông tin giao nhận của đơn được phân công | Danh sách toàn bộ khách hoặc đơn khác |
| Provider analytics | Các event/thuộc tính được đánh giá cho purpose | Tự động thu mọi thuộc tính của user object |
| Vendor hỗ trợ kỹ thuật | Quyền theo ticket/sự cố và thời hạn | Tài khoản admin toàn hệ thống tồn tại vĩnh viễn |
| Nhà cung cấp AI | Dữ liệu đúng use case và hợp đồng được duyệt | Sử dụng tiếp để huấn luyện riêng khi chưa được đánh giá |

### 11.1. Data contract theo recipient

Một data contract tốt nêu:

- Recipient/service ID và vai trò thực tế.
- Mục đích và operation được phép.
- Data categories, **field allowlist**, row/tenant scope và thời điểm gửi.
- Điều kiện xử lý, hợp đồng, subprocessor và vùng xử lý khi liên quan.
- Yêu cầu bảo mật và hạn lưu ở bên nhận.
- Cách ngừng chia sẻ, xử lý quyền, xóa/trả dữ liệu và xác nhận.
- Owner, review trigger và cách phát hiện payload thay đổi.

**HTTPS** bảo vệ dữ liệu khi truyền; nó **không chứng minh field được gửi là cần thiết**. Một API gọi thành công không chứng minh hoạt động chia sẻ đã đáp ứng nghĩa vụ privacy.

### 11.2. SDK chạy ở client cũng là luồng dữ liệu

Một SDK có thể gửi `device_id`, URL, hashed email, GPS hoặc event trực tiếp đến bên thứ ba. Backend RBAC **không ngăn được** nếu SDK được kích hoạt trước khi có điều kiện xử lý.

Phải kiểm tra network, event configuration, privacy gate cho mục đích cần điều kiện, và phiên bản SDK. Không chỉ nhìn vào quyền DB.

## 12. Quyền tạm thời, JIT và break-glass

**Just-in-Time (JIT) access** cấp quyền trong thời gian ngắn cho một nhiệm vụ đã được phê duyệt. **Break-glass** là đường truy cập khẩn cấp có kiểm soát khi cơ chế thông thường không đáp ứng tình huống thật.

### 12.1. Mẫu quyền tạm thời

```yaml
request_id: access-example-024
principal: support-agent-ref
resource_scope:
  tenant: tenant-a
  ticket: ticket-456
  customer_reference: customer-987
operations:
  - READ_SUPPORT_SUMMARY
allowed_fields:
  - order_status
  - delivery_window
purpose: resolve_assigned_ticket
justification: ticket_is_open_and_assigned
requested_until: "2026-12-01T06:00:00Z"
approval_state: PENDING
approved_by: null
evidence_reference: null
```

Đây là **biểu mẫu minh họa chưa phê duyệt**, không phải quyền đã có hiệu lực. Trong môi trường thật:

- Thời hạn phải **được kiểm tra tại runtime**, không chỉ ghi trong YAML.
- Scope không được tự mở rộng khi ticket chuyển người.
- Có xác thực mạnh và approval đúng thẩm quyền nếu cần.
- Quyền phải bị thu hồi khi nhiệm vụ kết thúc, kể cả trước `requested_until`.
- Nêu cách xử lý sau thời hạn và những hệ thống phụ (cache, session, token) còn giữ quyền.

### 12.2. Break-glass không phải “siêu quyền vĩnh viễn”

Một quy trình khẩn cấp thường cần:

1. Tiêu chí sử dụng hẹp, ví dụ khắc phục sự cố ảnh hưởng an toàn/dịch vụ thiết yếu.
2. Danh tính mạnh, lý do và incident reference.
3. Cơ chế approval hoặc hậu kiểm tương xứng với tình huống khẩn cấp.
4. Quyền theo hệ thống, loại dữ liệu, task và thời gian tối thiểu.
5. Bảo vệ/audit hoạt động, cảnh báo người có trách nhiệm.
6. Hết hạn và thu hồi tự động.
7. Review độc lập sau sử dụng, phát hiện lạm dụng.
8. Kiểm tra nghĩa vụ pháp lý liên quan; **break-glass nội bộ không tạo ngoại lệ pháp lý chung**.

Người quản lý có thể phê duyệt quyền tạm thời theo governance, nhưng không thể tự loại bỏ các điều kiện xử lý dữ liệu bắt buộc chỉ bằng một nút `override=true`.

## 13. Separation of duties: tránh một người vừa cấp vừa dùng quyền

**Separation of Duties (SoD)** tách các thao tác có xung đột để ngăn lạm dụng hoặc che giấu.

Ví dụ:

- Người đề xuất export không tự phê duyệt export nhạy cảm ngoài phạm vi đã ủy quyền.
- Người tạo IAM policy không tự xác nhận mọi quyền của mình là cần thiết.
- Người cấp quyền backup không tự giải mã dữ liệu và đọc nội dung tùy ý.
- Người xử lý DSAR không tự đổi trạng thái `COMPLETED` khi chưa có bằng chứng từ hệ thống/bên nhận.
- DPO hoặc vai trò giám sát theo luật cần được bố trí phù hợp với yêu cầu độc lập và xung đột lợi ích nếu áp dụng.

**SoD không có nghĩa mọi request cần nhiều chữ ký.** Áp dụng theo rủi ro, phạm vi tác động, thẩm quyền và nghĩa vụ thực tế; các quy trình quá phức tạp dễ tạo đường vòng thiếu kiểm soát.

## 14. Kiến trúc defense-in-depth: nhiều điểm chặn quyền

```mermaid
flowchart TD
    CLIENT[Browser / Mobile / Service] --> AUTHN[Identity Authentication]
    AUTHN --> EDGE[API Gateway: coarse scope/rate limit]
    EDGE --> PEP[Service: policy enforcement]
    PEP --> PDP[Policy Decision: actor + purpose + resource + fields]
    PDP -->|Permit scoped| DATA[Query/Repository với tenant và owner filter]
    PDP -->|Deny hoặc review| BLOCK[Không trả dữ liệu, không chạy operation]
    DATA --> RLS[(PostgreSQL RLS theo tenant khi thích hợp)]
    RLS --> DTO[DTO/Projection: field allowlist]
    DTO --> RESPONSE[User / Approved Recipient]
    PEP --> AUDIT[Minimal Access Decision Audit]
    CATALOG[Purpose Registry + Data Catalog] -.-> PDP
    IAM[Role/Group/Assignment Registry] -.-> PDP
    CHOICE[Choice/Consent khi cần] -.-> PDP
    RIGHTS[Retention/DSAR/Policy Changes] -.-> PEP
    AUDIT --> REVIEW[Owner Review + Security + Privacy]
```

Các lớp giúp hạn chế lỗi ở một nơi, nhưng **chỉ hiệu quả nếu chính sách nhất quán**. Nếu service check tenant nhưng job analytics kết nối trực tiếp bằng tài khoản có `BYPASSRLS`, dữ liệu vẫn có thể lọt ra ngoài.

### 14.1. Policy Enforcement Point và Decision Point

- **PDP (Policy Decision Point):** kết luận `PERMIT`, `DENY` hoặc `REVIEW_REQUIRED` cùng constraints theo ngữ cảnh.
- **PEP (Policy Enforcement Point):** thực thi quyết định và lọc dữ liệu ở đúng nơi.
- **Policy registry:** lưu quy tắc có owner, version, trạng thái và hiệu lực.

Kết quả `PERMIT` có ý nghĩa **trong scope đã xét**, không phải token cấp quyền đọc mọi trường của tài nguyên khác. Một policy `DRAFT`, hết hạn hoặc chưa review không được cho phép một luồng mới.

## 15. Java 17 / Spring Security: chống quyền đọc chéo học viên

Các đoạn code dưới đây là **mẫu kiến trúc minh họa**, không phải dự án hoàn chỉnh. Interface, entity, authentication và exception phải được định nghĩa trong ứng dụng thực tế.

### 15.1. DTO không mang toàn bộ entity

```java
import java.util.UUID;

public record MyLearningProgressResponse(
    UUID lessonId,
    String lessonTitle,
    String completionStatus
) {}
```

DTO không trả email, vị trí, ghi chú riêng tư hoặc internal risk flag nếu mục đích chỉ là xem trạng thái học. **Object authorization vẫn cần**: một DTO ba field của người khác vẫn là rò rỉ thông tin cá nhân.

### 15.2. Cấp quyền theo principal thực

```java
import java.util.UUID;

public record AuthenticatedLearner(
    UUID learnerId,
    UUID tenantId
) {}
```

`AuthenticatedLearner` là kiểu nhận từ **lớp xác thực tin cậy**, không phải object tạo trực tiếp từ `learnerId` hoặc `tenantId` do client gửi.

### 15.3. Repository lọc ngay tại nơi truy vấn

```java
import java.util.Optional;
import java.util.UUID;

public interface LearningProgressRepository {
    Optional<LearningProgressProjection>
        findForLearnerAndTenantAndLesson(
            UUID learnerId,
            UUID tenantId,
            UUID lessonId
        );
}

public interface LearningProgressProjection {
    UUID lessonId();
    String lessonTitle();
    String completionStatus();
}
```

Ví dụ này dùng **giao diện repository tùy biến**, không mặc định Spring Data sẽ tự triển khai method với tên và kiểu trả về như trên. Khi xây thật phải viết query/query adapter có điều kiện `learner_id`, `tenant_id`, `lesson_id` và đảm bảo projection đúng.

### 15.4. Service thực thi đúng scope

```java
import java.util.UUID;
import org.springframework.stereotype.Service;

@Service
public class LearningProgressService {
    private final LearningProgressRepository repository;

    public LearningProgressService(
            LearningProgressRepository repository) {
        this.repository = repository;
    }

    public MyLearningProgressResponse readOwn(
            AuthenticatedLearner learner,
            UUID lessonId) {

        var row = repository
            .findForLearnerAndTenantAndLesson(
                learner.learnerId(),
                learner.tenantId(),
                lessonId)
            .orElseThrow(ResourceNotFoundException::new);

        return new MyLearningProgressResponse(
            row.lessonId(),
            row.lessonTitle(),
            row.completionStatus());
    }
}
```

Service không nhận `learnerId` từ URL mà dùng learner ID trong identity đã xác thực. Điều này phù hợp endpoint **“xem tiến độ của tôi”**; không dùng cùng service cho giáo viên nếu giáo viên cần quan hệ được phân công và trường riêng.

### 15.5. Controller có AuthN nhưng không bỏ AuthZ

```java
import java.util.UUID;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/api/me/learning-progress")
public class MyLearningProgressController {
    private final LearningProgressService service;

    public MyLearningProgressController(
            LearningProgressService service) {
        this.service = service;
    }

    @GetMapping("/{lessonId}")
    public MyLearningProgressResponse get(
            @PathVariable UUID lessonId,
            @CurrentLearner AuthenticatedLearner learner) {
        return service.readOwn(learner, lessonId);
    }
}
```

`@CurrentLearner` và `ResourceNotFoundException` là thành phần minh họa do ứng dụng định nghĩa. Spring Security cần được cấu hình **bảo vệ endpoint**, phương thức lấy identity và xử lý 401/403/404 phù hợp. Controller không được tự tạo `AuthenticatedLearner` từ query parameters.

### 15.6. Phân biệt role của giáo viên với quan hệ lớp

Giả sử giáo viên muốn xem tiến độ học viên thuộc lớp mình. Kiểm tra như sau là **chưa đủ**:

```java
// Không đủ: TEACHER có thể xem mọi học viên của hệ thống.
@PreAuthorize("hasRole('TEACHER')")
public ProgressDto getStudentProgress(UUID studentId) {
    return service.findStudentProgress(studentId);
}
```

Cần check quan hệ hiện hành giữa principal, lớp và người học:

```java
@PreAuthorize(
  "hasRole('TEACHER') and " +
  "@classAccess.canViewLearner(authentication, #studentId)"
)
public TeacherProgressResponse getStudentProgress(UUID studentId) {
    return service.readProgressForAuthorizedTeacher(studentId);
}
```

`classAccess` là bean do ứng dụng định nghĩa; phải kiểm tra **tenant, assigned class, resource, thời điểm và scope** từ nguồn tin cậy. Dù expression trả true, truy vấn dữ liệu cũng cần giới hạn bản ghi/trường để tránh những đường code khác gọi repository rộng.

## 16. Spring Security: các lớp bảo vệ không nên trộn

Một kiến trúc Spring thường cần:

- **Authentication filter/Resource Server:** xác minh token, issuer, audience, thời hạn và principal.
- **Endpoint security:** ngăn người chưa đăng nhập và các thao tác không thuộc role.
- **Method security:** kiểm tra quyền theo nghiệp vụ/tài nguyên; cần bật cấu hình tương ứng.
- **Service authorization:** kiểm tra điều kiện không thể mô tả chỉ bằng tên vai trò.
- **Repository scoping:** bảo đảm query theo tenant và resource owner.
- **Output shaping:** DTO/projection theo purpose, field và consumer.
- **Audit:** ghi nhận sự kiện truy cập có ích mà không sao chép full PII.

### 16.1. Vì sao chỉ có `@PreAuthorize` chưa đủ?

- Người khác có thể gọi service từ batch/worker không đi qua cùng controller.
- Method security có thể bị bypass khi self-invocation trong cùng object hoặc cấu hình proxy không đúng.
- Repository có thể được dùng ở nơi khác với query không scope.
- JSON serializer có thể trả field ngoài dự định dù được phép đọc bản ghi.
- Một service account có thể được cấp quá nhiều quyền tới database.
- Quyền có thể thay đổi giữa lúc check và lúc dùng (**TOCTOU**) trong các luồng nhạy cảm.

Giải pháp không phải một annotation thần kỳ mà là **defense-in-depth**, query scoped, transaction, cache invalidation và kiểm thử các đường gọi.

## 17. PostgreSQL Row-Level Security (RLS) cho dữ liệu đa tenant

**RLS** cho phép database áp chính sách tới những hàng được truy cập. Đây là lớp giảm rủi ro bổ sung khi ứng dụng có nhiều tenant, nhưng **không thay** object-level authorization và field-level control ở service.

### 17.1. Schema ví dụ

```sql
CREATE TABLE learner_progress (
    id UUID PRIMARY KEY,
    tenant_id UUID NOT NULL,
    learner_id UUID NOT NULL,
    lesson_id UUID NOT NULL,
    completion_status TEXT NOT NULL
);
```

### 17.2. Bật và ép áp dụng RLS cho table owner khi thích hợp

```sql
ALTER TABLE learner_progress ENABLE ROW LEVEL SECURITY;
ALTER TABLE learner_progress FORCE ROW LEVEL SECURITY;
```

`FORCE ROW LEVEL SECURITY` yêu cầu owner table cũng chịu chính sách, trong điều kiện áp dụng. Nhưng **superuser và role có thuộc tính `BYPASSRLS`** vẫn có thể bỏ qua RLS; phải giới hạn đặc quyền database và tách vai trò runtime/migration/DBA.

### 17.3. Policy theo tenant từ context do backend thiết lập

```sql
CREATE POLICY tenant_read_scope
ON learner_progress
FOR SELECT
USING (
    tenant_id = NULLIF(
      current_setting('app.tenant_id', true), ''
    )::uuid
);
```

Nếu `app.tenant_id` chưa được thiết lập thì điều kiện so sánh với `NULL` không true và không có hàng nào được trả, miễn là không có policy permissive khác hoặc role bypass.

**Cảnh báo quan trọng:** `app.tenant_id` là **session/transaction setting**, không phải cơ chế xác thực danh tính của PostgreSQL. Một kết nối có thể đặt biến tùy ý; nếu kẻ tấn công chạy được SQL hoặc có quyền thiết lập context không kiểm soát, có thể giả tenant. **Không dùng RLS ví dụ này làm lớp tin cậy duy nhất.** Bảo đảm app nhận tenant từ danh tính đã xác thực, chống SQL injection, kiểm soát role DB và tách trust boundary.

### 17.4. Transaction-local context với connection pool

```sql
BEGIN;
SELECT set_config(
  'app.tenant_id',
  '11111111-1111-4111-8111-111111111111',
  true
);
SELECT id, lesson_id, completion_status
FROM learner_progress;
COMMIT;
```

Tham số thứ ba `true` của `set_config` giới hạn giá trị trong transaction. Trong production, tenant ID phải lấy từ **server-side authenticated context**, không sao chép ID client gửi. Phải bảo đảm mọi query diễn ra trong transaction đã thiết lập context, không bị lẫn khi dùng connection pool hoặc chạy async.

### 17.5. RLS không kiểm soát trường và mục đích

Một người có thể vượt qua tenant RLS nhưng vẫn **không được đọc mọi hàng trong tenant** hoặc các trường nhạy cảm. Cần thêm:

- Resource ownership/assignment check.
- Quyền theo role và purpose.
- View/projection theo field.
- Giới hạn operation/bulk export.
- Kiểm tra policy `INSERT/UPDATE/DELETE` phù hợp.
- Kiểm tra các role bypass và backup/export connections.

Một truy vấn `SELECT *` trên tenant A vẫn có thể vi phạm least privilege nếu caller chỉ cần một record và ba trường.

## 18. SQL privileges, views và hạn quyền export

Database role không nên có quyền giống nhau cho mọi service.

Ví dụ một view cho báo cáo:

```sql
CREATE VIEW course_completion_summary AS
SELECT tenant_id,
       course_id,
       DATE_TRUNC('week', completed_at) AS completion_week,
       COUNT(*) AS completion_count
FROM lesson_completion
WHERE completed_at IS NOT NULL
GROUP BY tenant_id, course_id,
         DATE_TRUNC('week', completed_at);
```

**Cần chú ý PostgreSQL views/RLS:** một view thông thường có thể chạy với quyền của owner và có tương tác đặc thù với RLS; không mặc định nó giữ nguyên quyền của caller. Ở các phiên bản PostgreSQL hỗ trợ `security_invoker`, có thể dùng view phù hợp hoặc thiết kế kiểm soát riêng; phải kiểm tra phiên bản và quyền của owner, không chỉ thêm `WHERE tenant_id` rồi tin là đủ.

Báo cáo nên tránh trả `learner_id` và email nếu chỉ cần đếm số hoàn thành. Tuy nhiên nhóm rất nhỏ vẫn có rủi ro tái nhận diện khi chia sẻ; cần đánh giá thống kê và người nhận.

### 18.1. Quyền schema khác quyền dữ liệu

- `CREATE/ALTER/DROP` không phải quyền app runtime mặc định.
- Runtime đọc thông tin tổng hợp không cần `SELECT` mọi bảng PII.
- Worker xóa theo retention không cần `CREATE ROLE`.
- Admin thực hiện migration không tự được chạy các báo cáo kinh doanh chứa dữ liệu cá nhân.
- Backup job không tự có quyền xuất plaintext phục vụ analyst.

Tách database roles và credentials theo service giúp giới hạn hậu quả nếu một thành phần bị chiếm.

## 19. Khi người dùng thực hiện quyền: least privilege có tác dụng gì?

Yêu cầu của chủ thể dữ liệu (DSAR/DSR) có thể yêu cầu **tìm và xử lý dữ liệu trên nhiều hệ thống**, nhưng điều này không biến người xử lý yêu cầu thành “admin toàn bộ dữ liệu”.

### 19.1. Quy trình có scope

```mermaid
sequenceDiagram
    participant Subject as Chủ thể
    participant Intake as Privacy/DSAR Intake
    participant Owner as Data Owner
    participant Gate as Authorization Service
    participant Store as Data Custodian
    participant Vendor as Bên nhận
    Subject->>Intake: Yêu cầu truy cập/sửa/xóa theo quyền áp dụng
    Intake->>Intake: Xác minh danh tính tương xứng, phân loại quyền
    Intake->>Owner: Xác định tập dữ liệu, mục đích, ngoại lệ
    Owner-->>Intake: Danh mục và phạm vi được duyệt
    Intake->>Gate: Cấp task scope cho hồ sơ đã xác minh
    Gate-->>Store: Action được giới hạn theo subject và data set
    Store-->>Intake: Kết quả và bằng chứng xử lý nội bộ
    Store->>Vendor: Yêu cầu đúng phạm vi theo nghĩa vụ liên quan
    Vendor-->>Intake: Xác nhận hoặc phần chưa hoàn thành
    Intake-->>Subject: Phản hồi đúng trạng thái và phạm vi
```

**Điểm cần tránh:**

- Cấp `ROLE_SUPERADMIN` vĩnh viễn cho toàn bộ nhóm DSAR.
- Để người dùng nhập email khác rồi tải dữ liệu mà không xác minh quyền phù hợp.
- Trả về dữ liệu cá nhân của người thứ ba trong một file export.
- Đánh dấu `COMPLETED` ngay khi mới tạo job cho vendor.
- Không xử lý bản sao trong archive, search, queue và backup theo kế hoạch.
- Giữ dữ liệu đã thu để xác minh DSAR lâu hơn cần thiết mà không có mục đích và retention riêng.

### 19.2. Quyền không loại trừ nghĩa vụ lưu

Một dữ liệu có thể phải lưu trong phạm vi nghĩa vụ đã xác minh, nhưng **quyền truy cập để dùng cho marketing hoặc analytics có thể phải dừng**. Least privilege cho phép giới hạn **sử dụng và truy cập** ngay cả khi việc xóa một tập chứng từ chưa được phép.

## 20. Quyền truy cập gắn với mục đích, không chỉ hợp lệ về mặt kỹ thuật

Least privilege xử lý **phạm vi quyền**, còn mục đích xử lý đánh giá **lý do dùng dữ liệu**. Một policy đủ mạnh nên kết hợp:

```text
Permit(action, data) chỉ khi:
  principal được xác thực
  AND nhiệm vụ/purpose được duyệt và đang hiệu lực
  AND principal có quyền với resource cụ thể
  AND fields nằm trong phạm vi tối thiểu đã duyệt
  AND tenant/relationship phù hợp
  AND điều kiện tại thời điểm xử lý đáp ứng
  AND recipient/operation/expiry phù hợp
```

Đây là **mô hình logic**, không phải công thức pháp lý áp dụng cho mọi hoạt động. Một số điều kiện nằm trong quy trình governance thay vì được đánh giá cho mỗi request; khi điều kiện thay đổi, runtime phải được cập nhật.

### 20.1. Không dùng consent thay toàn bộ authorization

Nếu một học viên đồng ý nhận bản tin, điều đó không cấp quyền cho Marketing xem hồ sơ y tế của họ. Consent có thể là **một điều kiện** cho một purpose, không thay nhu cầu, role, resource và field restrictions.

Ngược lại, một hoạt động có căn cứ độc lập không nên bị ngừng chỉ vì người dùng không đồng ý mục đích marketing. Kiểm soát quyền cần được **tách theo mục đích**.

## 21. Kiểm toán truy cập: chứng minh mà không tạo kho dữ liệu mới

Audit có thể ghi:

| Trường | Ví dụ | Lưu ý |
| --- | --- | --- |
| `actor_ref` | Mã service/người được quản trị | Bản thân có thể là dữ liệu cá nhân |
| `purpose_id` | `resolve_assigned_ticket` | Không để client tự chọn purpose ưu tiên |
| `operation` | `READ_SUMMARY`, `EXPORT` | Phân biệt một record với bulk |
| `resource_scope_ref` | Mã nhóm tài nguyên hoặc ticket | Không sao chép toàn bộ nội dung ticket |
| `policy_version` | Version của policy đang hiệu lực | Phải khớp runtime |
| `decision` | `PERMIT`, `DENY`, `REVIEW_REQUIRED` | Không biến deny thành lỗi thiếu login đơn thuần |
| `reason_code` | `OUT_OF_SCOPE` | Tránh tiết lộ bí mật vào log công khai |
| `timestamp` | Thời điểm kiểm tra | Cần đồng bộ và retention |
| `correlation_ref` | Mã truy vết được kiểm soát | Không dùng token/session secret |

**Không log full request, response, mật khẩu, token hoặc dữ liệu nhạy cảm** chỉ để có “bằng chứng kiểm toán”.

### 21.1. SQL schema minh họa

```sql
CREATE TABLE privacy_access_decision (
    event_id UUID PRIMARY KEY,
    actor_reference TEXT NOT NULL,
    purpose_id TEXT,
    operation_name TEXT NOT NULL,
    resource_scope_reference TEXT,
    policy_version TEXT,
    decision TEXT NOT NULL CHECK (
        decision IN ('PERMIT', 'DENY', 'REVIEW_REQUIRED')
    ),
    reason_code TEXT NOT NULL,
    decided_at TIMESTAMPTZ NOT NULL
);
```

Schema chỉ là điểm bắt đầu. Production cần phân quyền audit, chống sửa trái phép, bảo vệ tính toàn vẹn, retention, tách tenant/namespace, cảnh báo, truy vấn kiểm soát và chính sách người được phép đọc log.

### 21.2. Audit không phải monitoring cá nhân vô hạn

Log hoạt động truy cập nhân viên có thể cần để phát hiện lạm dụng và sự cố, nhưng bản thân nó có thể phản ánh hành vi cá nhân. Phải xác định mục đích, điều kiện xử lý, phạm vi người xem, retention và kiểm soát dùng tiếp. Không tự dùng audit an ninh để chấm năng suất hoặc lập hồ sơ đời sống nhân viên.

## 22. Rà soát quyền và thu hồi quyền (access recertification)

Một bảng cấp quyền có thể đúng ngày đầu nhưng sai sau vài tháng vì nhân viên đổi nhóm, project dừng hoặc người dùng rút chia sẻ.

### 22.1. Các trigger cần xem

- Nhân viên nhận việc, chuyển nhóm hoặc nghỉ.
- Ticket/đơn hàng/lớp học đổi owner.
- Thay vai trò hoặc quan hệ giám hộ khi có.
- Nhà cung cấp kết thúc hợp đồng, đổi subprocessor hoặc địa bàn.
- Service bị thay nhiệm vụ, tách microservice hoặc mất owner.
- Mục đích, privacy notice, điều kiện pháp lý hoặc retention thay đổi.
- Thêm trường nhạy cảm, bulk export, public profile, AI integration.
- Phát hiện IDOR/BOLA, lộ secret, credential misuse hoặc vi phạm policy.
- Dữ liệu được xóa/hạn chế hoặc lựa chọn của chủ thể thay đổi.

### 22.2. Review phải dựa trên nhu cầu, không chỉ danh sách tài khoản

Một owner nên hỏi:

1. Principal còn tồn tại và đang làm nhiệm vụ này không?
2. Scope hiện tại có vượt số bản ghi/tenant cần không?
3. Có operation nhạy cảm như `EXPORT` hoặc `IMPERSONATE` mà không cần?
4. Có field/loại dữ liệu mới khiến quyền cũ trở nên quá rộng?
5. Quyền được cấp từ đâu: trực tiếp, nhóm, kế thừa, token, secret hay vendor?
6. Có thay đổi thời hạn hoặc mục đích?
7. Quyền đã thu hồi **ở runtime và token/session** chưa, không chỉ trên file?
8. Bằng chứng review, owner và mốc khắc phục ở đâu?

Không áp dụng một chu kỳ cố định cho mọi quyền mà bỏ qua trigger theo sự kiện. Quyền đặc biệt hoặc dữ liệu nhạy cảm thường cần review kỹ hơn theo rủi ro và yêu cầu áp dụng.

## 23. Tích hợp least privilege với Privacy by Default

Privacy by Default nghĩa là ở trạng thái ban đầu, hệ thống nên **giới hạn dữ liệu được xử lý và tiếp cận theo phạm vi cần thiết**.

Một số defaults có thể kiểm chứng:

- Tài khoản mới không được tự công khai hồ sơ học tập.
- Nhân viên mới không có quyền tải danh sách khách hàng.
- Service mới không được cấp `SELECT *` trên mọi bảng production.
- Vendor mới chưa được nhận dữ liệu khi chưa có review tương ứng.
- Một dashboard mới mặc định có **aggregates**, không hiện dữ liệu định danh.
- Giảng viên chỉ thấy lớp được phân công, không phải toàn bộ trường.
- Người dùng không bật tính năng tùy chọn thì hoạt động cần lựa chọn không tự chạy.
- Quyền tạm thời tự hết hạn, không cần chờ người nhớ thu hồi.

**Mặc định không đồng nghĩa không có đường cấp quyền.** Khi có mục đích và điều kiện phù hợp, người cần có thể xin quyền theo quy trình nhanh, rõ và có thời hạn.

## 24. Privacy risk và PIA/DPIA cho phân quyền rộng

Một thay đổi “chỉ cấp thêm quyền” có thể gây rủi ro privacy lớn hơn thay schema. Ví dụ:

- Cho Support xem mọi hồ sơ có thông tin nhạy cảm.
- Bật endpoint export cho hàng trăm nhân viên.
- Thêm vendor AI vào dữ liệu học viên nhỏ tuổi.
- Cho phép truy cập chéo tenant để phục vụ “hỗ trợ chung”.
- Thêm tính năng giả mạo phiên người dùng (impersonation).
- Mở truy cập bảng phân tích có thể tái nhận diện.
- Dùng log bảo mật để phân tích hành vi hoặc đánh giá nhân viên.

### 24.1. Câu hỏi đánh giá

- **Ai** bị ảnh hưởng nếu quyền bị lạm dụng hoặc cấu hình sai?
- **Những loại dữ liệu** nào có thể lộ, gồm dữ liệu suy luận và liên kết?
- Quyền áp dụng tới **bao nhiêu bản ghi, tenant, người và khoảng thời gian**?
- Có người thuộc nhóm dễ bị tổn thương, trẻ em hoặc dữ liệu nhạy cảm không?
- Tác động có thể là theo dõi, kỳ thị, mất an toàn, thiệt hại kinh tế hay mất quyền tự quyết?
- Có phương án **ít quyền hơn**, dùng DTO/tổng hợp hoặc duyệt theo nhiệm vụ không?
- Kiểm soát nào đã được triển khai và **có bằng chứng test**?
- Có nhiệm vụ luật/PIA/DPIA hoặc review chuyên sâu nào áp dụng không?
- Nếu quyền bị cấp sai, làm sao phát hiện, thu hồi và giảm thiểu tác động?
- Sau khi purpose kết thúc, những quyền và bản sao nào phải được ngừng?

**PIA/DPIA** có điều kiện pháp lý theo khung áp dụng, không tự xuất hiện vì một điểm số rủi ro nội bộ vượt ngưỡng tùy ý. Việc được phê duyệt một quyền trong IAM cũng không hợp pháp hóa một mục đích xử lý chưa đáp ứng điều kiện.

## 25. Bài tập Spring Security/JUnit: xác minh phạm vi bằng thử nghiệm

Unit test sau minh họa cách bảo vệ **sự ràng buộc principal và repository scope**, không phải toàn bộ kiểm thử hệ thống.

### 25.1. Unit test service đọc đúng học viên

```java
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

import java.util.Optional;
import java.util.UUID;
import org.junit.jupiter.api.Test;

class LearningProgressServiceTest {
    @Test
    void readsOnlyWithinAuthenticatedLearnerAndTenant() {
        var repository = mock(LearningProgressRepository.class);
        var service = new LearningProgressService(repository);

        UUID learnerId = UUID.randomUUID();
        UUID tenantId = UUID.randomUUID();
        UUID lessonId = UUID.randomUUID();

        LearningProgressProjection row =
            mock(LearningProgressProjection.class);
        when(row.lessonId()).thenReturn(lessonId);
        when(row.lessonTitle()).thenReturn("Security Basics");
        when(row.completionStatus()).thenReturn("DONE");

        when(repository.findForLearnerAndTenantAndLesson(
                learnerId, tenantId, lessonId))
            .thenReturn(Optional.of(row));

        var result = service.readOwn(
            new AuthenticatedLearner(learnerId, tenantId),
            lessonId);

        assertEquals(lessonId, result.lessonId());
        verify(repository).findForLearnerAndTenantAndLesson(
            learnerId, tenantId, lessonId);
        verifyNoMoreInteractions(repository);
    }

    @Test
    void missingAuthorizedRowDoesNotReturnAnotherLearner() {
        var repository = mock(LearningProgressRepository.class);
        var service = new LearningProgressService(repository);

        UUID learnerId = UUID.randomUUID();
        UUID tenantId = UUID.randomUUID();
        UUID lessonId = UUID.randomUUID();

        when(repository.findForLearnerAndTenantAndLesson(
                learnerId, tenantId, lessonId))
            .thenReturn(Optional.empty());

        assertThrows(ResourceNotFoundException.class,
            () -> service.readOwn(
                new AuthenticatedLearner(learnerId, tenantId),
                lessonId));
    }
}
```

**Giới hạn của unit test:** mock repository không chứng minh query SQL thật có `WHERE tenant_id` và `WHERE learner_id`. Cần integration test với database, người dùng/tenant thật theo dữ liệu giả lập và các đường API/worker.

### 25.2. Bảng kiểm thử tiêu cực không thể thiếu

| Test | Kỳ vọng |
| --- | --- |
| Không login gọi API riêng tư | Không trả thông tin; xử lý 401 theo hợp đồng |
| User A sửa ID tiến độ sang của B | Không trả nội dung của B |
| Admin tenant A gọi resource tenant B | Bị từ chối dù role là Admin |
| Teacher không được giao lớp | Không thấy dữ liệu lớp đó |
| Support không có ticket đang mở | Không xem profile vì tò mò |
| Support có ticket nhưng yêu cầu `healthNote` | Field ngoài scope không được tiết lộ |
| Analyst gọi `/export-all` | Phải có quyền operation riêng; nếu thiếu thì chặn |
| Thử sửa `role`, `tenantId`, `privacyFlag` trong JSON | Không có mass assignment |
| Service account dùng token hết hạn | Không chấp nhận |
| Worker dùng task của tenant A cho tenant B | Không rò dữ liệu qua context/cache |
| RLS connection không đặt tenant context | Không thấy hàng theo policy phù hợp |
| Role DB `BYPASSRLS` bị gán cho app | Bị phát hiện bởi review cấu hình |
| Quyền JIT hết hạn | Không thể truy cập bằng token/phiên cũ |
| Nhân viên bị gỡ khỏi ticket | Không thể tiếp tục xem dữ liệu nhờ cache |
| SDK gửi data chưa được duyệt | Luồng bị chặn theo điều kiện và được phát hiện qua network test |
| Vendor hết hợp đồng | Quyền/token/đường API bị thu hồi |
| DSAR export | Chỉ dữ liệu đúng chủ thể và phạm vi quyền |
| Backup restore | Không cấp lại quyền cũ đã thu hồi |

### 25.3. Kiểm thử exact-field response

Nếu API công bố DTO chỉ có `lessonId`, `lessonTitle`, `completionStatus`, phải kiểm tra JSON **không có** `email`, `deviceId`, `internalNote`, `riskScore`.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.util.HashSet;
import java.util.Set;
import java.util.UUID;
import org.junit.jupiter.api.Test;

class MyLearningProgressResponseTest {
    @Test
    void responseHasOnlyApprovedFields() throws Exception {
        var response = new MyLearningProgressResponse(
            UUID.randomUUID(), "Bài học A", "DONE");

        var mapper = new ObjectMapper();
        var root = mapper.readTree(
            mapper.writeValueAsString(response));

        Set<String> fields = new HashSet<>();
        root.fieldNames().forEachRemaining(fields::add);

        assertEquals(Set.of(
            "lessonId", "lessonTitle", "completionStatus"), fields);
    }
}
```

Test DTO **không chứng minh có quyền xem một bản ghi**. Kết hợp với test IDOR/BOLA, role/resource check, row filter và quyền purpose khi cần.

## 26. Các lỗi thường gặp và cách khắc phục

| Sai lầm | Vì sao rủi ro | Khắc phục |
| --- | --- | --- |
| “Đã login là được xem mọi ID” | IDOR/BOLA | Object authorization trong service/query |
| “Có ROLE_ADMIN nghĩa là admin mọi tenant” | Rò dữ liệu chéo tổ chức | Tenant binding + scoped query + DB controls |
| Quyền `SELECT *` cho mọi service | Phạm vi rò rỉ lớn | Database role, view, projection và purpose |
| Gửi nguyên entity ra response | Overfetching và field mới tự lộ | DTO allowlist + exact-field test |
| Nhận entity trực tiếp khi cập nhật | Mass assignment, sửa role/flag | Input DTO, check operation và field |
| Chỉ ẩn nút giao diện | Backend vẫn có thể gọi | Enforcement server-side |
| Dùng UUID khó đoán thay AuthZ | Biết ID là có thể truy cập | Kiểm tra chủ thể/tài nguyên |
| Role `SUPPORT` xem mọi profile | Truy cập vì tò mò | Ticket assignment, scope, expiry |
| Token service có wildcard scope | Lộ token dẫn tới lộ hàng loạt | Service identity riêng, token ngắn hạn |
| Tin `X-Tenant-Id` do client gửi | Caller tự chọn tenant khác | Tenant từ verified identity/membership |
| RLS dùng session variable không kiểm soát | Có thể giả tenant hoặc lẫn pool | Trusted context, SET LOCAL/transaction, DB role |
| App kết nối bằng superuser/BYPASSRLS | RLS mất hiệu lực | Dedicated runtime role ít quyền |
| Cấp quyền export theo quyền read | Rủi ro bulk disclosure | Quyền export riêng, scope/approval |
| Quyền JIT không tự hết hạn | Quyền tạm thành vĩnh viễn | Runtime TTL, revoke và review |
| Break-glass không có review | Lạm dụng quyền khẩn cấp | Audit, cảnh báo, hậu kiểm |
| Chỉ ghi “revoked” ở registry | Token và cache có thể còn hợp lệ | Kiểm tra runtime và phiên |
| Consent tiếp thị được coi là AuthZ | Cấp quyền truy cập nội bộ không cần | Tách purpose, role, resource và choice |
| Backup admin được đọc mọi plaintext | Tăng bề mặt tiếp cận dữ liệu | Phân tách quyền và encryption controls |
| Audit lưu nguyên nội dung dữ liệu | Tạo bản sao PII mới | Metadata tối thiểu và retention |
| DPO/Privacy Owner bị giao tự làm mọi thao tác | Không có execution owner | RACI Data/Engineering/Security/Privacy |
| RLS được coi là đầy đủ | Không giới hạn field, purpose, vendor | Defense-in-depth |
| Một control `APPROVED` tồn tại mãi | Scope/luật/người nhận thay đổi | Version, trigger review, recertification |
| Cấp quyền vì “cần cho AI” | Mục đích chưa xác định, PII có thể dư | Review AI/data use, tổng hợp, giảm dữ liệu |

## 27. Quy trình quản trị một yêu cầu cấp quyền

```mermaid
flowchart TD
    REQUEST[Actor yêu cầu quyền] --> WHY[Định nghĩa nhiệm vụ và purpose cụ thể]
    WHY --> SCOPE[Xác định resource, tenant, fields, operations, thời gian]
    SCOPE --> OWNER[Data Owner kiểm tra nhu cầu và mức tối thiểu]
    OWNER --> PRIV[Privacy/Legal/Security review theo rủi ro và điều kiện]
    PRIV --> OK{Đủ điều kiện và đúng thẩm quyền?}
    OK -->|Không| DENY[Từ chối hoặc yêu cầu thiết kế lại]
    OK -->|Có| GRANT[Cấp đúng scope, expiry và evidence]
    GRANT --> TEST[Kiểm tra quyền ở runtime và object-level]
    TEST --> MONITOR[Audit và phát hiện bất thường]
    MONITOR --> CHANGE{Nhiệm vụ/purpose/quan hệ còn hiệu lực?}
    CHANGE -->|Không| REVOKE[Thu hồi, vô hiệu hóa token/cache khi cần]
    CHANGE -->|Có| REVIEW[Rà soát định kỳ và theo sự kiện]
    REVIEW --> CHANGE
```

### 27.1. RACI cho vòng đời quyền

| Công việc | Data/Business Owner | Privacy Owner | IAM/Security | Engineering/Custodian | Legal/DPO theo vai trò |
| --- | --- | --- | --- | --- | --- |
| Xác định nhiệm vụ và trường cần | **A/R** | C | C | C | C nếu cần |
| Xem xét mục đích/căn cứ privacy | R mô tả thực tế | **A/R** review workflow | C | C | C chuyên môn |
| Thiết kế role/resource/field policy | C | C | **A** security baseline | **R** implementation | I |
| Cấp quyền người dùng | C phê duyệt nhu cầu | I/C | **A/R** IAM workflow | R khi cần | I |
| Kiểm tra quyền tenant/object/DTO | C | C | R | **A/R** | I |
| Quyền tạm và break-glass | R nhiệm vụ | C tác động privacy | **A/R** policy/monitoring | R implementation | C nếu điều kiện đặc thù |
| Review quyền định kỳ | **A/R** nhu cầu còn lại | C | R inventory | R evidence | I |
| Thu hồi khi rời vai trò/vendor | R xác nhận scope | C | **A/R** IAM | R tokens/DB/endpoint | I |
| Incident truy cập sai | R xác định dữ liệu | R impact privacy | **A/R** kỹ thuật | R khắc phục | C nghĩa vụ |
| DSAR giới hạn thông tin người khác | R nguồn và tập dữ liệu | **A/R** điều phối quyền | C | R scoped export | C khi có ngoại lệ |

Đây là **RACI minh họa**, cần điều chỉnh theo thực tế, cấp phê duyệt và luật áp dụng. **Không suy Data Owner là “chủ sở hữu pháp lý” của dữ liệu cá nhân**, hoặc Privacy Owner/DPO phải tự gánh mọi nghĩa vụ của tổ chức.

## 28. Bài tập tình huống

### Bài tập 1 — Đổi ID để đọc hồ sơ người khác

**Bối cảnh:** `GET /api/learners/{id}/progress` chỉ kiểm tra `authenticated()`. Học viên A thay ID sang học viên B và nhận được JSON.

**Yêu cầu:** Xác định lỗi, viết nguyên tắc kiểm tra quyền object/tenant, đề xuất DTO và ít nhất bốn test.

*Gợi ý:* Không tin URL, không dựa vào UUID, dùng principal tin cậy và scoped query.

### Bài tập 2 — Support muốn export toàn bộ hồ sơ

**Bối cảnh:** Nhân viên Support được giao ticket của 10 khách nhưng muốn xuất dữ liệu của 100.000 khách để “xem có lỗi hệ thống không”.

**Yêu cầu:** Phân biệt quyền đọc một ticket với bulk export, tìm phương án ít dữ liệu hơn, xác định cấp duyệt và audit.

*Gợi ý:* Thống kê tổng hợp hoặc truy vấn theo nhóm sự cố, tách operation export và giới hạn thời gian.

### Bài tập 3 — Admin tenant A truy cập tenant B

**Bối cảnh:** Admin tenant A biết ID tài khoản của tenant B. Endpoint `/admin/users/{id}` chỉ kiểm tra `ROLE_ADMIN`.

**Yêu cầu:** Đề xuất RBAC + ABAC/tenant binding, query và test chéo tenant.

*Gợi ý:* Admin role phải gắn với tenant scope; header tenant do client gửi không đủ.

### Bài tập 4 — Vendor gửi vé nhận dữ liệu quá rộng

**Bối cảnh:** `TicketEmailVendor` nhận nguyên `CustomerEntity` gồm email, số điện thoại, lịch sử thanh toán và ghi chú hỗ trợ.

**Yêu cầu:** Viết data contract, DTO allowlist, mapping trách nhiệm và test exact-field.

*Gợi ý:* Vendor chỉ nhận email và dữ liệu vé thực sự cần; không tự thêm field khi entity thay đổi.

### Bài tập 5 — Quyền JIT thành vĩnh viễn

**Bối cảnh:** Kỹ sư được cấp quyền xem log nhạy cảm hai giờ để điều tra lỗi. Sau sáu tháng, quyền vẫn hoạt động.

**Yêu cầu:** Thiết kế TTL, approval, revocation, audit và kiểm tra token/cache.

*Gợi ý:* Một trường `expiresAt` trong bảng không đủ nếu runtime không kiểm tra.

### Bài tập 6 — RLS chưa đủ bảo vệ

**Bối cảnh:** Ứng dụng bật RLS cho từng tenant bằng `app.tenant_id`, nhưng service kết nối bằng role có `BYPASSRLS` và cho client truyền tenant ID trong header.

**Yêu cầu:** Tìm mọi điểm sai và xây trust boundary mới.

*Gợi ý:* Dedicated DB runtime role, identity tin cậy, transaction-local context, test lẫn connection pool, object/field checks.

### Bài tập 7 — Giảng viên chuyển lớp

**Bối cảnh:** Giáo viên chuyển sang lớp khác nhưng vẫn xem được kết quả lớp cũ qua cache và đường API cũ.

**Yêu cầu:** Xác định ReBAC, trigger thu hồi, cách đồng bộ quan hệ và kiểm thử.

*Gợi ý:* Quan hệ lớp phải có hiệu lực hiện tại và được kiểm tra khi truy cập, không chỉ lúc cấp role.

### Bài tập 8 — Analyst nhận quyền quá lớn

**Bối cảnh:** Analyst chỉ cần số lượng hoàn thành bài theo tuần nhưng được `SELECT` tất cả dữ liệu cá nhân trong warehouse.

**Yêu cầu:** Đề xuất view/projection aggregate, DB role, giới hạn export và đánh giá khả năng suy ra danh tính ở nhóm nhỏ.

*Gợi ý:* `SELECT *` rồi lọc ở frontend không phải data minimization.

### Bài tập 9 — Privacy request cần tìm dữ liệu trên nhiều hệ thống

**Bối cảnh:** Một chủ thể yêu cầu bản sao dữ liệu, có hồ sơ ở DB, Support, analytics, log và vendor. Nhân viên DSAR chỉ có một account chung.

**Yêu cầu:** Thiết kế task-scoped access, xác minh chủ thể, phối hợp owner, bảo vệ dữ liệu người khác, audit và thu hồi sau xử lý.

*Gợi ý:* Không dùng `SUPERADMIN` lâu dài; phải theo dõi tình trạng từng hệ thống và bên nhận.

### Bài tập 10 — Quyền cho mô hình AI

**Bối cảnh:** Nhóm AI muốn tài khoản service được quyền `SELECT` mọi bảng production và gửi dữ liệu tới mô hình bên ngoài “để phân tích hành vi”.

**Yêu cầu:** Phân tích mục đích, điều kiện xử lý, phân quyền, field minimization, vendor, retention và screening PIA/DPIA.

*Gợi ý:* Tách purpose training/inference, dùng dữ liệu giả lập/tổng hợp khi đủ, service account riêng, không cấp wildcard.

## 29. Checklist thiết kế least privilege cho dữ liệu cá nhân

- [ ] Đã xác định **mục đích và nhiệm vụ cụ thể** cho mỗi loại truy cập.
- [ ] Actor có identity tin cậy; không dựa vào role/tenant/subject do client tự khai.
- [ ] Quyền dựa trên cả **role, resource, relationship, tenant, operation, field và context**.
- [ ] Quyền đọc một bản ghi được tách khỏi quyền bulk search và export.
- [ ] Mọi endpoint có object-level authorization; không dựa vào UUID khó đoán.
- [ ] Các API danh sách, detail, count, update, export và background job đều có scope.
- [ ] Service query theo principal/tenant/tài nguyên thực, không dùng `findAll()` vô điều kiện.
- [ ] Response/DTO chỉ chứa field cần theo purpose, không serialize JPA entity tự do.
- [ ] Request DTO không cho mass assignment của role, tenant, flags hoặc nội bộ.
- [ ] Giáo viên, Support và admin chỉ xem dữ liệu của lớp/ticket/tenant được giao.
- [ ] Những trường nhạy cảm có policy riêng khi phù hợp.
- [ ] Service account riêng, operation và table/topic scope hẹp, không dùng shared root.
- [ ] Secret/token có audience, expiry/rotation phù hợp và được bảo vệ.
- [ ] Quyền database runtime không có `SUPERUSER`, `BYPASSRLS` hay schema admin nếu không cần.
- [ ] Nếu dùng RLS, đã kiểm tra **trust boundary, role bypass, transaction pool và policy toàn bộ operation**.
- [ ] Quyền tạm/JIT có thời hạn, auto-revoke và audit; break-glass có hậu kiểm.
- [ ] Vendor/SDK chỉ nhận field, bản ghi, mục đích và thời hạn đã được review.
- [ ] Có giới hạn truy cập tới log/APM, cache, queue, analytics, archive và backup.
- [ ] Consent/choice khi cần không bị thay thế bởi role hoặc AuthN; mục đích độc lập được tách.
- [ ] Khi quyền/quan hệ thay đổi, token/session/cache/worker được rà soát và thu hồi tương ứng.
- [ ] DSAR có quyền theo nhiệm vụ, xác minh chủ thể và không tiết lộ người thứ ba.
- [ ] Retention và legal hold không trở thành quyền sử dụng dữ liệu vô hạn.
- [ ] Có evidence cho test IDOR/BOLA, tenant isolation, field allowlist, mass assignment và export.
- [ ] Có kiểm thử quyền của service account, job nền, SDK và tích hợp vendor.
- [ ] Audit ghi metadata tối thiểu, có quyền truy cập/retention phù hợp, không lưu full payload.
- [ ] Quyền được rà soát khi nhân viên vào/chuyển/rời tổ chức, vendor đổi hoặc purpose kết thúc.
- [ ] Có owner cho cấp, duyệt, thi hành, kiểm thử, giám sát và thu hồi quyền.
- [ ] Có quy trình phát hiện/ứng phó truy cập sai và đánh giá tác động privacy đối với cá nhân.
- [ ] PIA/DPIA hoặc review chuyên sâu được thực hiện khi luật/rủi ro yêu cầu.
- [ ] Không dùng một nhãn `APPROVED` hoặc chữ ký nội bộ để bỏ qua điều kiện pháp lý bắt buộc.

## 30. Tổng kết

1. **Least privilege giới hạn ai được truy cập, thực hiện hành động gì, trên dữ liệu nào, trong nhiệm vụ và thời gian nào**. Với dữ liệu cá nhân, phải xét cả mục đích xử lý và tác động đến chủ thể.
2. **Authentication khác authorization; authorization khác căn cứ xử lý và consent.** Không được dùng một lớp thay cho lớp khác.
3. **Role chỉ là điểm khởi đầu**. RBAC cần phối hợp ABAC/ReBAC, tenant, object, field, operation, purpose và time scope khi phù hợp.
4. **Query phải giới hạn bản ghi, DTO phải giới hạn trường**. API có quyền đọc không được tự trả toàn bộ entity.
5. **JIT, service accounts và vendor cũng cần least privilege**: identity riêng, hạn truy cập, field allowlist, revocation và bằng chứng.
6. **PostgreSQL RLS là lớp bổ sung**, không thay trust boundary, object-level checks hoặc các quy tắc pháp lý và privacy.
7. **Quyền có vòng đời**: cấp khi cần, rà soát theo sự kiện, thu hồi khi nhiệm vụ kết thúc, và kiểm tra cả token/cache/job.
8. **Bằng chứng thực thi quan trọng hơn nhãn “đã phân quyền”**: kiểm thử truy cập chéo, DTO, export, SDK, backup và vendor mới cho thấy quyền có thật sự tối thiểu không.

> **Câu hỏi cuối bài:** “Nếu tài khoản này bị lạm dụng hoặc một nhân viên dùng đúng quyền kỹ thuật nhưng sai nhiệm vụ, họ có thể xem, xuất, thay đổi hoặc chia sẻ **dữ liệu cá nhân nào, của bao nhiêu người, trong bao lâu và cho mục đích gì** — và những lớp kiểm soát nào đã được kiểm thử để hạn chế phạm vi đó?”

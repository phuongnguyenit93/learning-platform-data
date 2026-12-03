# Checklist least privilege và separation of duties

## Mục tiêu học tập

Sau bài này, người học có thể:

- Phân biệt **least privilege** (đặc quyền tối thiểu) với **separation of duties – SoD** (phân tách nhiệm vụ) và giải thích vì sao một hệ thống có role chi tiết vẫn có thể cho phép một cá nhân tự tạo, phê duyệt và thực hiện giao dịch nhạy cảm.
- Lập **checklist secure design** theo chủ thể, hành động, tài nguyên, phạm vi dữ liệu, thời gian hiệu lực, môi trường, ranh giới tin cậy, loại tài khoản và cách thực thi.
- Thiết kế ma trận quyền hiệu lực và ma trận **xung đột nhiệm vụ** giữa khởi tạo, phê duyệt, thực thi, đối soát, cấp quyền và kiểm toán.
- Nhận diện các đường bypass qua quyền quản trị toàn cục, tài khoản service dùng chung, cache, worker, API legacy, quyền cloud/IAM, secret manager, CI/CD và quy trình khẩn cấp.
- Đặc tả các **security invariant** kiểm chứng được, bao gồm mặc định từ chối, chống tự phê duyệt, thu hồi quyền, ngăn tăng quyền qua hai danh tính và bảo vệ thao tác khi dependency lỗi.
- Xây dựng kiểm thử âm tính, fault injection, kiểm thử đồng thời và bộ bằng chứng để ra quyết định **PASS / FAIL / NOT APPLICABLE / NEEDS EVIDENCE** thay vì tích ô theo cảm tính.
- Đưa ra lựa chọn thiết kế và ngoại lệ có điều kiện khi tổ chức nhỏ không có đủ người để tách mọi nhiệm vụ, nhưng vẫn bảo vệ hành động có mức rủi ro cao.
- Lồng ghép checklist vào design review, phát triển, kiểm thử, rollout, vận hành và quy trình thay đổi kiến trúc.

**Bối cảnh module:** Bài thuộc chương *Checklist secure design* của mô-đun *Secure Design Principles*. Mô-đun hướng đến thực hành **đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu, xử lý lỗi theo hướng bảo vệ hệ thống**, đồng thời xác định **trust boundary**, giảm bề mặt tấn công và đánh giá quyết định kiến trúc trước khi triển khai. Chủ đề bài này không chỉ yêu cầu “đã tạo role chưa?” mà yêu cầu chứng minh **quyền thực sự có hiệu lực đúng phạm vi** và **không một chủ thể nào được đơn phương hoàn tất chuỗi hành động nhạy cảm trái nguyên tắc**.

## 1. Hai nguyên tắc liên quan nhưng không thay thế nhau

### 1.1. Least privilege: mỗi chủ thể chỉ có quyền cần cho nhiệm vụ

**Least privilege** yêu cầu người dùng, service, workload, job, quy trình tự động hoặc nhân sự vận hành chỉ được cấp **tập quyền tối thiểu cần thiết** để hoàn thành trách nhiệm đã được phê duyệt.

“Quyền” cần được xét nhiều chiều:

- **Hành động:** đọc, tạo, sửa, xóa, xuất dữ liệu, cấp grant, phê duyệt, triển khai, ký, giải mã.
- **Tài nguyên:** bản ghi, khóa học, tenant, bucket, database, project, key hoặc secret cụ thể.
- **Phạm vi dữ liệu:** chỉ tài nguyên thuộc sở hữu/được phân công; field-level khi cần.
- **Danh tính:** user, service account, workload, automation, delegated actor.
- **Môi trường:** development, staging, production và từng vùng/tài khoản cloud.
- **Thời gian:** quyền thường trực hay quyền cấp trong phiên có thời hạn, thời gian chờ hoặc điều kiện kích hoạt.
- **Điều kiện:** trạng thái tài nguyên, mức rủi ro, giới hạn tiền, phê duyệt, thiết bị/identity assurance.
- **Khả năng cấp tiếp:** chủ thể có được sửa policy, impersonate danh tính khác, cấp token hoặc role mới không?

Một role tên `VIEWER` không bảo đảm quyền tối thiểu nếu nó có thể xem **mọi tenant**. Một service chỉ dùng thao tác `SELECT` trong code nhưng kết nối DB bằng tài khoản có `DROP TABLE` cũng **không** có đặc quyền tối thiểu.

### 1.2. Separation of duties: phân tách các trách nhiệm xung đột

**Separation of duties (SoD)** đòi hỏi một chuỗi nghiệp vụ nhạy cảm không được trao trọn cho một người hoặc chủ thể có thể tự tạo, phê duyệt và hoàn tất mà thiếu kiểm tra độc lập.

Ví dụ: một người đề xuất xuất dữ liệu học viên hàng loạt, nhưng người khác có thẩm quyền độc lập phải phê duyệt trước khi hệ thống tạo bản xuất. Hoặc nhân sự chỉnh policy quyền production không thể tự duyệt chính thay đổi đó.

SoD có thể triển khai:

1. **Static separation of duties (SSoD):** không cho một danh tính nắm đồng thời hai role xung đột, ví dụ `finance-requester` và `finance-approver` cho cùng phạm vi nếu chính sách quy định không được kiêm nhiệm.
2. **Dynamic separation of duties (DSoD):** cùng một người có thể sở hữu hai role ở những bối cảnh được phép, nhưng **không được đóng hai vai trong cùng giao dịch hoặc cùng phạm vi xung đột**.
3. **Workflow/transaction-based SoD:** kiểm tra người yêu cầu, người phê duyệt và người thực hiện trên **cùng một hồ sơ/giao dịch**; chỉ kiểm role riêng lẻ là không đủ.
4. **Dual control / four-eyes principle:** một thao tác yêu cầu ít nhất hai chủ thể được xác minh và có thẩm quyền độc lập, với bằng chứng phê duyệt; không chỉ “hai lần nhấn nút”.

Không phải mọi thao tác đều cần hai người. Chỉ nên áp dụng SoD ở những nơi **xung đột lợi ích hoặc khả năng gian lận/sai sót có hậu quả đủ cao**, với điều kiện hợp lý cho hệ thống và tổ chức.

### 1.3. Vì sao cần cả hai?

| Tình huống | Least privilege | SoD | Nhận định |
| --- | --- | --- | --- |
| Người xem báo cáo chỉ có `report:read` trong tenant được giao | Có thể đạt | Không nhất thiết cần hai người | Hành vi đọc thông thường có thể chỉ cần kiểm quyền |
| Một admin có `request_payout` và `approve_payout` trên chính lệnh do mình tạo | Mỗi quyền có thể đúng phạm vi | Vi phạm SoD giao dịch | Hai role riêng không chặn tự phê duyệt |
| Người tạo yêu cầu và người duyệt khác nhau, nhưng service account có `iam:*` | SoD người dùng có thể đạt | Chưa kiểm SoD runtime | Quyền hạ tầng quá rộng có thể bypass workflow |
| Người vận hành có quyền break-glass không giới hạn, không hết hạn | Không đạt | Có thể bypass mọi bước | Cần giới hạn, xác thực mạnh, audit và điều kiện phê duyệt |
| Service chỉ được gọi `payment:create` cho tài khoản mình quản lý | Có thể đạt | Vẫn phải xét approval cho refund | Xác thực workload không chứng minh user có quyền |

**Kết luận:** least privilege giới hạn **mỗi quyền**, còn SoD giới hạn **cách kết hợp quyền và trình tự hành động**. Thiếu một trong hai có thể để lại lỗ hổng dù hệ thống có bảng permission rất chi tiết.

## 2. Một checklist hữu ích phải kiểm chứng được

Checklist không phải danh sách các câu “Có/Không” chung chung. Mỗi dòng nên có:

| Trường | Cần ghi |
| --- | --- |
| **ID** | Định danh ổn định, ví dụ `LP-API-03` hoặc `SOD-APP-02` |
| **Điều cần chứng minh** | Một thuộc tính cụ thể, có thể quan sát hoặc thử |
| **Phạm vi** | Endpoint, workflow, role, tenant, workload, môi trường hoặc tài nguyên |
| **Điểm thực thi** | API/PEP, policy engine, database, IAM, secret manager, worker, CI/CD |
| **Cách kiểm** | Review policy, test âm tính, thử bằng credential thật, audit, diễn tập lỗi |
| **Bằng chứng** | Kết quả test, phiên bản policy/code/config, bản ghi audit hoặc đánh giá quyền hiệu lực |
| **Owner** | Người chịu trách nhiệm đóng kết luận và khắc phục |
| **Trạng thái** | `PASS`, `FAIL`, `N/A`, `NEEDS_EVIDENCE` |
| **Ngoại lệ** | Lý do, điều kiện bù trừ, chủ thể phê duyệt, thời hạn xem lại |

### 2.1. Ý nghĩa trạng thái

- **PASS:** có bằng chứng đầy đủ trong phạm vi xác định và kết quả đạt điều kiện.
- **FAIL:** kiểm soát hoặc bất biến không đáp ứng, kể cả khi tính năng nghiệp vụ vẫn chạy.
- **N/A:** không áp dụng và có **lý do**; không dùng để bỏ qua công việc khó.
- **NEEDS_EVIDENCE:** chưa đủ thông tin/test để kết luận; không tự nâng thành PASS.
- **RISK ACCEPTED (ghi riêng nếu tổ chức hỗ trợ):** rủi ro/ngoại lệ được chấp nhận bởi chủ thể có thẩm quyền, có giới hạn và thời hạn. Không được đồng nghĩa với PASS.

Với một **security gate bắt buộc**, trạng thái `FAIL` hoặc `NEEDS_EVIDENCE` thường phải chặn rollout cho đến khi có giải pháp hoặc quyết định rủi ro hợp lệ theo quy trình. Chấp nhận rủi ro không thể hợp pháp hóa một hành vi bị quy định bắt buộc cấm.

### 2.2. Không đánh đồng tài liệu và runtime

Một file IAM có rule hạn chế không chứng minh rằng một role khác, group binding, quyền tổ chức, tài khoản cũ hoặc trust policy không cấp lại cùng quyền ở production. Cần kiểm:

1. Ý định thiết kế.
2. Quyền/config đã khai báo.
3. **Quyền hiệu lực** của identity thật.
4. Hành vi ứng dụng và side effect khi caller cố thực hiện thao tác cấm.
5. Sự phù hợp trong canary, rolling deploy và sau khi thay đổi.

## 3. Case study nền: hệ thống quản lý kết quả học tập nhiều tenant

Một nền tảng giáo dục SaaS vận hành các service:

- **Learning API:** quản lý khóa học và bảng điểm.
- **Export Service:** xuất danh sách và điểm người học cho trường được phân quyền.
- **Payment Service:** thu học phí, thực hiện hoàn phí theo chính sách.
- **Identity & Access Service:** cấp/thu hồi role, quyền của user và workload.
- **Approval Service:** ghi nhận yêu cầu và quyết định phê duyệt các hành động rủi ro cao.
- **Audit Service:** lưu dấu vết ai đề nghị, ai phê duyệt, hệ thống nào thực thi và kết quả.
- **CI/CD pipeline:** phát hành code, policy và cấu hình production.

Các actor:

- Giảng viên `teacher-A` được phân công lớp `class-7` của tenant A.
- Quản trị viên tenant A `school-admin-A` quản lý user và khóa học trong tenant A.
- Nhân viên tài chính `finance-requester-A` tạo yêu cầu hoàn phí.
- Người phê duyệt tài chính `finance-approver-A` phê duyệt trong hạn mức và phạm vi A.
- Nhân viên hỗ trợ `support-operator` có quyền hỗ trợ theo ticket và thời gian.
- Service account riêng cho `learning-api`, `export-worker`, `payment-service` và các job CI/CD.

**Điểm yếu của phiên bản legacy:**

1. Role `GLOBAL_ADMIN` cấp quyền xuất mọi dữ liệu, sửa điểm, hoàn phí và quản lý role.
2. Một người có thể tự tạo và tự phê duyệt yêu cầu hoàn phí bằng hai tài khoản cá nhân.
3. Export Worker dùng DB admin credential chung, message queue chứa `tenant_id` tự khai.
4. CI build job có quyền deploy, thay IAM policy và đọc production secrets.
5. Khi Approval Service timeout, Payment Service chọn mặc định `approved=true`.
6. Route `/v0/admin/export` không gọi policy engine mới.
7. Một session cũ vẫn giữ role sau khi role đã bị thu hồi.
8. Audit chỉ ghi tên role, không ghi identity người thật/actor và workload thực thi.

**Mục tiêu:** thiết kế và sử dụng checklist để giải quyết cả **quyền quá rộng** lẫn **khả năng một người tự hoàn thành giao dịch nhạy cảm**, không phá các workflow hợp lệ.

```mermaid
flowchart LR
    U["User / tenant A, B"] --> G["Public Gateway"]
    G --> L["Learning API"]
    G --> P["Payment API"]
    G --> A["Approval Service"]
    L --> E["Export Worker / Job Store"]
    E --> D[("Tenant-scoped data")]
    P --> B[("Payment DB / Provider")]
    A --> J[("Approval records")]
    I["Identity / Policy"] --> L
    I --> P
    I --> A
    CI["Build & Release"] --> L
    CI --> P
    L --> Z["Audit"]
    P --> Z
    A --> Z
```

Không phải mọi đường trong sơ đồ có cùng độ tin cậy. Gateway, API, queue, worker, database, IAM và pipeline là những **trust boundary khác nhau**; xác thực ở một lớp không tự cấp quyền tại lớp khác.

## 4. Phát biểu các security invariant trước khi lập checklist

| ID | Bất biến | Dấu hiệu vi phạm |
| --- | --- | --- |
| **INV-LP-01** | Không có `allow` hợp lệ cho actor–action–resource–tenant thì không thực thi hành động riêng tư | Policy no-match vẫn tạo job |
| **INV-LP-02** | Workload/credential không thể thực hiện action ngoài nhiệm vụ, kể cả khi gọi trực tiếp API/hạ tầng | Export Worker có thể sửa role IAM |
| **INV-LP-03** | Không có quyền ở tenant A cho phép truy cập dữ liệu B ngoài grant có chủ đích | Role admin A đọc báo cáo B |
| **INV-LP-04** | Quyền có thời hạn bị thu hồi/hết hạn không còn được chấp nhận ngoài giới hạn cho phép | Token/cache cũ tiếp tục xuất dữ liệu |
| **INV-SOD-01** | Người đề nghị không thể duyệt giao dịch của mình khi workflow yêu cầu người duyệt độc lập | `requested_by == approved_by` hoặc hai account cùng người |
| **INV-SOD-02** | Người phê duyệt không được tự sửa các thuộc tính trọng yếu sau khi duyệt mà không kiểm lại | Sửa số tiền/đích sau approval |
| **INV-SOD-03** | Không thể bypass phê duyệt bằng service account, route cũ, retry hoặc event giả | Worker thực thi với `approved=true` trong message |
| **INV-SOD-04** | Người duyệt/được duyệt không được tự thay policy để hợp thức hóa cùng giao dịch trái quy trình | Tự cấp approver role rồi duyệt |
| **INV-FAIL-01** | PDP/Approval/IAM lỗi không biến thành allow hoặc tự phê duyệt | Timeout khiến `approved=true` |
| **INV-AUDIT-01** | Có thể truy nguyên người thật, workload và outcome mà không tiết lộ dữ liệu thừa | Chỉ ghi role, không biết người phê duyệt |

Với mỗi invariant, gắn owner, các đường thực thi liên quan và test; không nói “đã có middleware” rồi kết luận nó luôn được thực thi.

### 4.1. Quyền được cấp khác quyết định theo giao dịch

Một người có thể có role approver hợp lệ nhưng **không được duyệt chính giao dịch mình đã tạo**. Quy tắc `hasRole("approver")` cần kết hợp điều kiện như `approverPersonId != requesterPersonId` và các giới hạn tenant, số tiền, trạng thái, hạn thời gian.

Cần phân biệt **user/account ID** và **định danh người thật hoặc bên có trách nhiệm**. Hai tài khoản kỹ thuật khác nhau có thể thuộc cùng một cá nhân. Với quy trình high-risk, SoD nên dùng nguồn định danh và quan hệ tổ chức có thẩm quyền, không chỉ so hai chuỗi username.

## 5. Checklist nền tảng: inventory chủ thể và quyền hiệu lực

### 5.1. Các câu hỏi kiểm tra

- [ ] **LP-INV-01:** Có inventory đầy đủ chủ thể gồm user, admin, service account, workload, batch, CI/CD, support, vendor và emergency identities.
- [ ] **LP-INV-02:** Mỗi chủ thể có owner, mục đích, người/bộ phận chịu trách nhiệm và quy trình ngừng cấp quyền.
- [ ] **LP-INV-03:** Đã liệt kê action và resource ở phạm vi nghiệp vụ, hạ tầng, secret, database, queue, storage và API.
- [ ] **LP-INV-04:** Đã phân biệt quyền trong **design**, quyền khai báo và **effective permissions** sau tổng hợp các grant.
- [ ] **LP-INV-05:** Có bản đồ các quyền `*`/`admin`/`manage_all`/`owner` và lý do nghiệp vụ để giữ hoặc thay.
- [ ] **LP-INV-06:** Có inventory đường truy cập tới dữ liệu nhạy cảm: REST, gRPC, GraphQL, job, worker, legacy endpoint, object URL, support tool.
- [ ] **LP-INV-07:** Đã nhận diện các quyền **cấp tiếp**: thêm thành viên vào nhóm, sửa policy, impersonation, tạo token, đổi trust relationship.
- [ ] **LP-INV-08:** Đã rà các grant không có owner, không có expiry hoặc không thấy sử dụng với khoảng quan sát phù hợp.
- [ ] **LP-INV-09:** Tài khoản robot dùng chung và tài khoản cá nhân dùng cho automation đã có kế hoạch thay thế hoặc ngoại lệ rõ.
- [ ] **LP-INV-10:** Các công cụ khẩn cấp, backup, recovery và migration được tính vào inventory, không bỏ qua vì “ít dùng”.

### 5.2. Bằng chứng gợi ý

| Câu hỏi | Bằng chứng mạnh | Bằng chứng chưa đủ |
| --- | --- | --- |
| Workload có quyền tối thiểu không? | IAM/grant effective + test bằng workload identity thật | Screenshot role name `reader` |
| Một user có thể đọc cross-tenant? | Negative test actor A → resource B tại API và data layer | Chỉ kiểm URL của frontend |
| Role admin có quyền cấp tiếp không? | Mô phỏng bị từ chối khi role tự sửa permission/impersonate | Một comment “non-admin” |
| Tài khoản dùng chung còn không? | Identity inventory + log đối chiếu credential và lifecycle | Chỉ hỏi nhóm phát triển |
| Mọi route nhạy cảm có PEP không? | Route inventory + policy instrumentation + bypass test | 100% coverage của một middleware |

**Không dùng bản thân role name làm chứng cứ quyền hẹp.** Một số hệ IAM có quyền kế thừa, deny/allow precedence và policy khác nhau; phải kiểm đúng semantics của nền tảng và cấu hình triển khai.

## 6. Checklist quyền của người dùng và phân quyền nghiệp vụ

### 6.1. Các mục kiểm

- [ ] **LP-USER-01:** Authentication xác minh đúng issuer, audience, validity và identity trước khi phân quyền.
- [ ] **LP-USER-02:** Authorization xét **actor, action, resource, tenant/scope và điều kiện hiện hành**, không chỉ role tổng quát.
- [ ] **LP-USER-03:** Mỗi role có permission map rõ và được review theo nhu cầu công việc; không dùng `GLOBAL_ADMIN` thay cho mọi loại quản trị.
- [ ] **LP-USER-04:** Quyền học viên, giảng viên, quản trị tenant, kiểm toán và support tách theo trách nhiệm.
- [ ] **LP-USER-05:** Hành động đọc, sửa, export, delete, grant, approve và audit được xem xét riêng.
- [ ] **LP-USER-06:** Dữ liệu nhạy cảm có giới hạn theo đối tượng và các trường được phép, không trả toàn bộ record vì cùng tenant.
- [ ] **LP-USER-07:** Người dùng không thể thay `tenant_id`, `role`, `owner_id` hoặc URL resource để mở rộng quyền.
- [ ] **LP-USER-08:** Các thao tác bulk, async, import/export và download file áp dụng scope như hành động đồng bộ.
- [ ] **LP-USER-09:** Quyền được thu hồi hoặc resource đổi trạng thái có cơ chế invalidation/re-authorization phù hợp.
- [ ] **LP-USER-10:** Public/anonymous route là **quyết định rõ ràng**, không phải mặc định cho endpoint thiếu rule.

### 6.2. Ma trận quyền minh họa

| Actor/role | Read progress | Update grade | Export grade | Manage user | Approve refund |
| --- | --- | --- | --- | --- | --- |
| Học viên | Của chính mình | Không | Không | Không | Không |
| Giảng viên | Lớp được phân công | Lớp được phân công và trạng thái phù hợp | Chỉ khi có grant riêng | Không | Không |
| Quản trị tenant | Theo vai trò và phạm vi tenant | Theo chính sách giáo vụ | Theo grant và điều kiện | User trong tenant | Không mặc định |
| Finance requester | Theo nhu cầu tài chính | Không | Không mặc định | Không | Không được duyệt yêu cầu của mình |
| Finance approver | Theo scope duyệt | Không | Không mặc định | Không | Được duyệt giao dịch đủ điều kiện, không tự duyệt |
| Support operator | Theo ticket/thời hạn đã duyệt | Không mặc định | Không mặc định | Theo quy trình hỗ trợ | Không mặc định |
| Workload export | Đọc đúng job scope | Không | Tạo file theo grant | Không | Không |

Ma trận chỉ là **mẫu nghiệp vụ**. Một role có thể cần nhiều điều kiện hơn; đừng biến một ô “Được” thành wildcard `*` trong policy. SoD phải được áp dụng ở workflow chứ không suy từ ô role alone.

## 7. Checklist tenant isolation và bảo vệ dữ liệu

### 7.1. Những điều phải kiểm chứng

- [ ] **LP-DATA-01:** Tenant/organization của resource đến từ nguồn server có thẩm quyền, không tin header hoặc message tự khai.
- [ ] **LP-DATA-02:** Query ghi/đọc áp dụng scope đúng; chỉ cùng tenant không đồng nghĩa có quyền trên mọi tài nguyên.
- [ ] **LP-DATA-03:** Khi resource hoặc grant không xác định được tenant, mặc định không mở truy cập.
- [ ] **LP-DATA-04:** Cache response/decision được partition hoặc kiểm lại quyền phù hợp, tránh cross-tenant.
- [ ] **LP-DATA-05:** File export, object storage, signed URL và download endpoint không bypass kiểm quyền.
- [ ] **LP-DATA-06:** Worker/job chỉ đọc và ghi trong scope được xác minh, không dùng quyền DB admin làm lối tắt.
- [ ] **LP-DATA-07:** Record của người phê duyệt không thể bị thay đổi để biến một giao dịch khác thành đã được duyệt.
- [ ] **LP-DATA-08:** Retention, audit và backup không mở rộng quyền đọc dữ liệu nhạy cảm sang nhân sự không cần.
- [ ] **LP-DATA-09:** Schema migration/backfill xử lý bản ghi không rõ owner/tenant bằng quy trình kiểm soát, không tự gán “all tenants”.
- [ ] **LP-DATA-10:** Có test chéo tenant cho cả REST, queue, cache, báo cáo và trực tiếp data layer phù hợp.

Ví dụ query được scope:

```sql
-- :tenant_id phải được xác minh từ context tin cậy.
-- Bổ sung điều kiện ownership/relationship nếu nghiệp vụ yêu cầu.
SELECT grade_id, course_id, student_id, score
FROM grades
WHERE tenant_id = :tenant_id
  AND course_id = :course_id;
```

Điều kiện tenant **không thay thế** việc kiểm quyền `grade:read` hoặc quan hệ giảng viên–lớp. Nếu dùng row-level security (RLS), vẫn cần kiểm service role có khả năng bypass RLS không và các đường admin/backup có bị gọi từ user-facing API không.

## 8. Checklist quyền của workload, service account và hạ tầng

### 8.1. Workload identity và service-to-service

- [ ] **LP-WL-01:** Mỗi service/workload có identity riêng, không dùng một credential chung cho toàn cluster.
- [ ] **LP-WL-02:** Caller nội bộ được xác thực nhưng vẫn phải có quyền trên operation cụ thể.
- [ ] **LP-WL-03:** Workload identity được kiểm qua nguồn tin cậy; header `X-Service-Name` tự khai không đủ.
- [ ] **LP-WL-04:** Service có quyền gọi `payment:create` không tự có quyền `payment:refund`.
- [ ] **LP-WL-05:** Workload chỉ có quyền queue/topic, storage bucket/prefix, database và secret cần cho nhiệm vụ.
- [ ] **LP-WL-06:** Runtime không được impersonate admin, sửa IAM, cấp access token hoặc chỉnh policy nếu không có nhu cầu đã phê duyệt.
- [ ] **LP-WL-07:** Có giới hạn network ingress/egress và đường truy cập trực tiếp phù hợp với threat boundary.
- [ ] **LP-WL-08:** Credential staging/test không có quyền production, kể cả khi service có cùng tên.
- [ ] **LP-WL-09:** Job, cron, migration và công cụ vận hành có identity/scope riêng, không sử dụng bừa quyền production runtime.
- [ ] **LP-WL-10:** Có test bằng danh tính workload thực chứng minh action bị cấm thất bại.

### 8.2. Phân quyền dịch vụ không nên dựa vào “mạng nội bộ”

Một endpoint `POST /internal/refund` đặt trong network private vẫn có thể bị gọi bởi workload bị chiếm hoặc sai cấu hình routing. Cần xét:

- **Ai gọi:** identity service/workload được xác minh.
- **Gọi method gì:** permission ứng dụng theo action.
- **Thay mặt ai:** actor và delegated authority đã xác minh.
- **Trên dữ liệu nào:** transaction, tenant, số tiền, trạng thái.
- **Đã được phê duyệt chưa:** nếu SoD bắt buộc, approval record có hợp lệ và độc lập?
- **Side effect có phù hợp không:** provider, DB, queue và audit có phản ánh cùng quyết định?

Xác thực mTLS hoặc workload token là **điều kiện cần ở một ranh giới**, không thay thế toàn bộ business authorization.

## 9. Checklist secret, KMS, cloud IAM và tài khoản quyền cao

- [ ] **LP-SEC-01:** Mỗi secret/key có owner, phạm vi, consumer và thời hạn/lifecycle rõ.
- [ ] **LP-SEC-02:** Workload chỉ đọc/dùng đúng secret/capability; không mount bundle `ALL_PROD_SECRETS`.
- [ ] **LP-SEC-03:** Phân biệt quyền **đọc raw key**, quyền **Sign/Decrypt**, quyền **rotate/revoke** và quyền **manage IAM/policy**.
- [ ] **LP-SEC-04:** CI build, release pipeline, runtime service và rotation automation dùng identities riêng.
- [ ] **LP-SEC-05:** Không có wildcard `iam:*`/`kms:*`/`secrets:*` không có lý do và giới hạn được phê duyệt.
- [ ] **LP-SEC-06:** Quyền tạo credential hoặc thay trust relationship không đồng thời cấp toàn quyền sử dụng mọi secret.
- [ ] **LP-SEC-07:** Có khả năng thu hồi, đổi credential và xác minh phiên bản cũ không còn hiệu lực ngoài cửa sổ đã duyệt.
- [ ] **LP-SEC-08:** Secret không vào source/image/log/trace/queue/artifact ngoài phạm vi đã cho phép.
- [ ] **LP-SEC-09:** Khi secret manager/KMS lỗi, ứng dụng không chuyển sang root/admin key hardcode.
- [ ] **LP-SEC-10:** Quyền break-glass được tách khỏi quyền ngày thường và có giới hạn rõ.

**Lưu ý quan trọng:** Không xuất private key khỏi HSM có thể giảm nguy cơ lộ bí mật, nhưng một service được gọi `Sign` hoặc `Decrypt` tùy ý vẫn có khả năng lạm dụng lớn. Cần giới hạn quyền sử dụng, loại payload, resource và actor theo thiết kế.

## 10. Checklist SoD: xác định các nhiệm vụ không được kiêm nhiệm

### 10.1. Bước đầu: lập danh sách nhiệm vụ có xung đột

Không bắt đầu bằng cách tạo hàng chục role. Trước hết hãy liệt kê **hành động gây hậu quả** và quyền nào không nên đặt trong cùng tay một người.

| Nghiệp vụ | Nhiệm vụ A | Nhiệm vụ B xung đột | Phạm vi SoD |
| --- | --- | --- | --- |
| Hoàn phí | Tạo yêu cầu hoàn phí | Phê duyệt yêu cầu do chính mình tạo | Cùng giao dịch và tenant |
| Chuyển tiền | Nhập thông tin người thụ hưởng | Phê duyệt và giải ngân lệnh của mình | Cùng lệnh/đích thanh toán |
| Thay đổi điểm | Đề nghị sửa điểm nhạy cảm | Phê duyệt thay đổi của mình | Cùng hồ sơ/lần thay đổi |
| Cấp quyền admin | Yêu cầu hoặc tạo grant mới | Tự duyệt grant của chính mình | Cùng grant/target/role |
| Deploy production | Tạo thay đổi code/policy | Tự phê duyệt release có tác động cao | Theo release và mức rủi ro |
| Quản lý khóa | Yêu cầu thay trust/policy KMS | Tự phê duyệt và tự thực thi thay đổi lớn | Theo key/trust domain |
| Đối soát | Tạo/chỉnh sổ giao dịch | Độc lập xác nhận số liệu của mình | Theo kỳ/giao dịch |
| Audit | Tạo hành động nhạy cảm | Xóa/sửa log của hành động đó | Theo hệ thống log có thẩm quyền |

Ma trận không áp dụng mặc định cho mọi tổ chức; owner rủi ro phải quyết định mức xung đột và yêu cầu pháp lý/nghiệp vụ. Ví dụ một giảng viên có thể được phép tự sửa nháp bài học, còn sửa điểm đã công bố có thể cần người xác nhận khác.

### 10.2. Kiểm tra static SoD

- [ ] **SOD-STATIC-01:** Danh sách **role pair xung đột** được xác định, có chủ sở hữu và phạm vi.
- [ ] **SOD-STATIC-02:** IAM/role assignment ngăn một person nhận đồng thời hai role xung đột nếu chính sách bắt buộc.
- [ ] **SOD-STATIC-03:** Việc gán role qua group, delegated admin, nested membership hoặc tài khoản thứ hai không vượt kiểm tra.
- [ ] **SOD-STATIC-04:** User không thể tự cấp cho mình role approver/administrator để hoàn tất hành động.
- [ ] **SOD-STATIC-05:** Quyền đặc biệt dành cho support và break-glass không vô tình tạo đường static conflict không giám sát.
- [ ] **SOD-STATIC-06:** Role combination mới được test against conflict matrix trước khi cấp và định kỳ sau thay đổi.

Static SoD phù hợp khi hai trách nhiệm **luôn luôn** phải tách. Với công việc cần kiêm vai ở các vụ việc khác nhau, dynamic SoD có thể phù hợp hơn để không tạo số lượng role quá lớn.

### 10.3. Kiểm tra dynamic SoD

- [ ] **SOD-DYN-01:** Có thông tin `requesterPersonId` và `approverPersonId` lấy từ nguồn identity tin cậy.
- [ ] **SOD-DYN-02:** Cùng một người không tự phê duyệt cùng giao dịch qua hai account/role.
- [ ] **SOD-DYN-03:** Người phê duyệt có quyền trong **tenant, số tiền, resource và thời điểm** của giao dịch.
- [ ] **SOD-DYN-04:** Người tạo không thể đổi người phê duyệt hoặc thay trạng thái bằng route khác.
- [ ] **SOD-DYN-05:** Approval chỉ áp dụng đúng **phiên bản nội dung** đã được xem xét; sửa amount, payee hoặc scope phải vô hiệu hoặc yêu cầu phê duyệt lại.
- [ ] **SOD-DYN-06:** Phê duyệt không thể bị replay hoặc dùng cho giao dịch khác.
- [ ] **SOD-DYN-07:** Trạng thái workflow được kiểm tại **thời điểm thực thi**, không chỉ ở UI.
- [ ] **SOD-DYN-08:** Có kiểm soát thời gian hết hạn, hủy, từ chối và thu hồi phê duyệt.
- [ ] **SOD-DYN-09:** Người vận hành/worker không tự đánh dấu `approved=true` khi approval service lỗi.
- [ ] **SOD-DYN-10:** Cùng một người chịu trách nhiệm thật, dù đăng nhập qua hai identity, không được tính là hai người duyệt độc lập khi chính sách yêu cầu.

**Độc lập không chỉ là hai ID khác nhau.** Ở nghiệp vụ rủi ro cao, có thể cần hai người thuộc nhóm trách nhiệm khác, không có quan hệ lợi ích trực tiếp, hoặc có một cấp phê duyệt thứ hai. Tất cả điều đó phải được quy định trong policy chứ không suy ra từ hai username.

## 11. Workflow an toàn: maker–checker với trạng thái và phiên bản

### 11.1. State machine minh họa

```mermaid
stateDiagram-v2
    [*] --> Draft
    Draft --> Submitted: Requester gửi yêu cầu
    Submitted --> Approved: Checker độc lập phê duyệt
    Submitted --> Rejected: Checker từ chối
    Submitted --> Cancelled: Requester hủy
    Approved --> Executing: Worker kiểm lại điều kiện
    Executing --> Completed: Side effect thành công
    Executing --> Failed: Side effect lỗi, xử lý an toàn
    Approved --> Expired: Quá hạn phê duyệt
    Rejected --> [*]
    Cancelled --> [*]
    Completed --> [*]
    Expired --> [*]
```

State machine chỉ là khung. Một workflow thực có thể thêm `PendingSecondApproval`, `Paused`, `Compensating` hoặc trạng thái ngoại lệ. Quan trọng là **chỉ những chuyển trạng thái được cho phép** mới xảy ra, gắn với identity và đối tượng tương ứng.

### 11.2. Giữ nội dung đã duyệt bất biến

Ví dụ lệnh hoàn phí:

| Trường | Vì sao cần cố định/kiểm khi duyệt |
| --- | --- |
| Request ID | Không dùng approval của lệnh khác |
| Tenant và order ID | Không chuyển phê duyệt sang dữ liệu tenant khác |
| Refund amount và currency | Ngăn thay số tiền sau khi được duyệt |
| Recipient/payment reference | Ngăn đổi nơi nhận tiền |
| Requester person ID | Xác định xung đột với approver |
| Approver person ID | Chứng minh chủ thể độc lập |
| Policy/approval version | Biết quy tắc áp dụng tại thời điểm nào |
| Expiry và state | Không dùng phê duyệt đã hết hạn/bị hủy |
| Revision/content digest | Ràng buộc quyết định với **nội dung được xem** |

Nếu approver phê duyệt 500.000 VND nhưng requester sửa thành 50.000.000 VND trước khi worker chạy, không thể coi approval cũ là hợp lệ cho nội dung mới.

### 11.3. Pseudocode kiểm phê duyệt

```typescript
type VerifiedPrincipal = {
  accountId: string;
  personId: string;       // Từ nguồn identity có thẩm quyền
  tenantId: string;
};

async function approveRefund(
  approver: VerifiedPrincipal,
  requestId: string
) {
  return db.transaction(async tx => {
    const req = await tx.refunds.getForUpdate(requestId);

    if (!req || req.state !== "SUBMITTED") {
      throw new ConflictError();
    }

    if (req.tenantId !== approver.tenantId) {
      throw new ForbiddenError();
    }

    // Không chỉ so hai account ID.
    if (req.requesterPersonId === approver.personId) {
      throw new SeparationOfDutiesError();
    }

    const decision = await policy.authorize({
      actorPersonId: approver.personId,
      actorAccountId: approver.accountId,
      action: "refund:approve",
      resourceId: req.id,
      tenantId: req.tenantId,
      amount: req.amount,
      version: req.version
    });

    if (!decision.valid || !decision.allowed) {
      throw new ForbiddenError();
    }

    await tx.refunds.markApproved({
      requestId: req.id,
      expectedVersion: req.version,
      approverPersonId: approver.personId,
      approvedContentDigest: req.contentDigest,
      approvalExpiresAt: decision.expiresAt
    });
  });
}
```

Đây là **pseudocode**, không phải một giao dịch an toàn hoàn chỉnh. Cần đảm bảo database hỗ trợ cơ chế concurrency được dùng, policy decision còn hợp lệ khi commit theo mô hình đã chọn, kiểm version, giới hạn lệnh đồng thời, audit có độ bền phù hợp và không tin `personId` từ request body. Nếu chỉ khóa bản ghi khi duyệt nhưng worker chạy dựa vào dữ liệu thay đổi sau đó, vẫn có rủi ro **time-of-check/time-of-use (TOCTOU)**.

### 11.4. Worker phải xác minh approval tại nơi thực thi

```typescript
async function executeApprovedRefund(
  jobId: string,
  worker: VerifiedWorkloadIdentity
) {
  if (worker.name !== "refund-worker-prod") {
    throw new ForbiddenError();
  }

  const job = await jobStore.loadTrustedJob(jobId);
  const req = await refundStore.loadForExecution(job.refundRequestId);

  if (
    !req ||
    req.state !== "APPROVED" ||
    req.approvedContentDigest !== req.contentDigest ||
    req.approvalExpiresAt <= now() ||
    req.requesterPersonId === req.approverPersonId
  ) {
    throw new AuthorizationNotGrantedError();
  }

  const decision = await policy.authorize({
    callerWorkload: worker.name,
    action: "refund:execute",
    tenantId: req.tenantId,
    resourceId: req.id,
    amount: req.amount,
    approvalId: req.approvalId
  });

  if (!decision.valid || !decision.allowed) {
    throw new AuthorizationNotGrantedError();
  }

  // Atomic claim/idempotency/outbox để chặn retry thực thi trùng.
  return paymentAdapter.executeWithinApprovedScope(req);
}
```

Để code thực sự giữ invariant trong môi trường phân tán, còn phải thiết kế **atomic claim**, khóa hoặc optimistic concurrency, idempotency key và hành vi khi provider trả trạng thái không xác định. Mô tả “Atomic claim/idempotency/outbox” là yêu cầu kiến trúc, **không tự được triển khai** bởi dòng comment.

**Không dùng `approved: true` từ queue message làm nguồn thẩm quyền duy nhất.** Message có thể bị phát lại, sửa bởi producer sai quyền hoặc tồn tại sau khi approval bị hủy.

## 12. Checklist SoD trong IAM, role management và cloud operations

### 12.1. Tách người xin quyền, người duyệt và người cấp

- [ ] **SOD-IAM-01:** Người yêu cầu role admin không tự phê duyệt chính yêu cầu.
- [ ] **SOD-IAM-02:** Người phê duyệt quyền có giới hạn theo resource, tenant, mức nhạy cảm và thời hạn.
- [ ] **SOD-IAM-03:** Người thực hiện cấp quyền không thể tự sửa approval record để hợp lệ hóa grant.
- [ ] **SOD-IAM-04:** Đường self-service và nhóm lồng nhau không tạo cơ chế tự cấp role.
- [ ] **SOD-IAM-05:** Quản trị viên không tự cấp các quyền quản lý policy/audit vượt phạm vi mà không có giám sát độc lập.
- [ ] **SOD-IAM-06:** Token/delegated grant do workflow phát chứa scope, audience, thời hạn và nguồn phê duyệt phù hợp.
- [ ] **SOD-IAM-07:** Sau khi role bị thu hồi, cache/token đang tồn tại không vượt cửa sổ hiệu lực đã phê duyệt.
- [ ] **SOD-IAM-08:** Có audit liên kết requester, approver, grant creator, target và các thay đổi tiếp theo.

### 12.2. Tách thao tác hạ tầng nhạy cảm

Các cặp đáng kiểm:

| Hành động A | Hành động B cần độc lập theo rủi ro | Vì sao |
| --- | --- | --- |
| Sửa chính sách production IAM | Phê duyệt policy change | Ngăn tự mở quyền |
| Tạo release artifact | Phê duyệt phát hành production quan trọng | Ngăn đưa code chưa review vào quyền cao |
| Tạo/rotate signing key | Duyệt thay trust hoặc cấp quyền ký | Ngăn mạo danh identity diện rộng |
| Cấu hình audit retention | Xóa/sửa audit của chính hành động | Ngăn xóa dấu vết |
| Đăng ký provider payout account | Duyệt thay đổi account đích | Ngăn đổi tài khoản thụ hưởng |
| Khởi tạo quy trình khôi phục | Xác nhận recovery quyền cao | Giới hạn lạm dụng break-glass |

Không phải mọi deployment nhỏ đều bắt buộc người phát hành khác người viết. Nhưng thay đổi có quyền cao — ví dụ production IAM, token signing, dữ liệu tài chính — cần cân nhắc **mức độ độc lập** tương xứng nguy cơ.

### 12.3. Quy tắc “người phê duyệt phải thấy đúng nội dung”

Một approval UI chỉ hiện “Approve change” nhưng người duyệt không thấy diff role/policy, đối tượng được cấp, thời hạn và hậu quả thì SoD có thể chỉ mang tính hình thức. Checklist cần kiểm:

- Nội dung quan trọng của request được hiển thị đủ để quyết định.
- Approval record liên kết với bản nội dung/digest được thực thi.
- Người duyệt không bị động tin requester tự mô tả “không ảnh hưởng bảo mật”.
- Có xác minh thông tin policy diff bằng nguồn đáng tin.
- Sửa nội dung sau duyệt buộc phê duyệt lại hoặc làm invalid approval cũ.

## 13. Checklist CI/CD và supply chain thay đổi quyền

- [ ] **SOD-CI-01:** Build job từ pull request không tin cậy không có production secret hoặc quyền sửa production IAM.
- [ ] **SOD-CI-02:** Build identity, release identity và runtime identity tách rõ scope.
- [ ] **SOD-CI-03:** Người đề xuất thay đổi security policy quan trọng không được đơn phương phê duyệt và triển khai chính thay đổi đó nếu chính sách yêu cầu dual control.
- [ ] **SOD-CI-04:** Reviewer thấy diff policy/config và artifact version thực sự sẽ deploy.
- [ ] **SOD-CI-05:** Chỉ artifact đã được kiểm và đúng version mới được phát hành.
- [ ] **SOD-CI-06:** Không có đường deploy ngoài pipeline được kiểm soát trở thành bypass (manual script, admin console, legacy webhook).
- [ ] **SOD-CI-07:** Deployment automation không có quyền xóa/sửa audit về chính deployment.
- [ ] **SOD-CI-08:** CI/CD permission được kiểm theo effective identity và trigger; tên job “release” không tự tạo tin cậy.
- [ ] **SOD-CI-09:** Có cách hoàn tác code an toàn mà **không** phục hồi rule wildcard đã bị cấm.
- [ ] **SOD-CI-10:** Mọi ngoại lệ khẩn cấp trong deployment có thời hạn, audit và review sau sự cố.

Ví dụ: một developer có thể tạo pull request thay logic refund và tự merge nếu repo không có branch protection; một pipeline có thể tự triển khai vì có token quyền rộng. Không phải lỗi nằm ở một service duy nhất: **chuỗi quyền từ repo tới production** mới là đối tượng SoD cần kiểm.

## 14. Checklist quyền tạm thời, break-glass và tổ chức ít người

### 14.1. Privileged access thường trực và just-in-time

- [ ] **LP-JIT-01:** Quyền cao chỉ cấp khi có nhiệm vụ và lý do rõ; ưu tiên time-bound/JIT khi phù hợp.
- [ ] **LP-JIT-02:** Privileged session hoặc grant có scope, thời hạn, owner và cơ chế thu hồi.
- [ ] **LP-JIT-03:** Quyền không tồn tại vô hạn chỉ vì người dùng từng phụ trách một dự án.
- [ ] **LP-JIT-04:** Identity/credential tạm thời không thể tự gia hạn vô hạn trái policy.
- [ ] **LP-JIT-05:** Privileged activity có audit, cảnh báo và review phù hợp.
- [ ] **LP-JIT-06:** Đã thử quyền hiệu lực sau khi grant hết hạn hoặc bị thu hồi.

### 14.2. Break-glass không được biến thành lối tắt thường ngày

- [ ] **SOD-BG-01:** Có identity hoặc cơ chế break-glass riêng, không dùng chung credential trong mọi service.
- [ ] **SOD-BG-02:** Kích hoạt có xác thực mạnh, mục đích, giới hạn tài nguyên/hành động và thời gian.
- [ ] **SOD-BG-03:** Với hành động nguy cơ rất cao, có phê duyệt hoặc giám sát độc lập khi điều kiện cho phép.
- [ ] **SOD-BG-04:** Nếu khẩn cấp không thể có dual approval trước, có **compensating controls** được duyệt: giới hạn nhỏ nhất, thời gian ngắn, cảnh báo tức thời, audit bền vững, review hậu kiểm và thu hồi.
- [ ] **SOD-BG-05:** Có runbook/diễn tập sử dụng và thu hồi; không giữ admin fallback vô hạn để “đỡ downtime”.
- [ ] **SOD-BG-06:** Quyền break-glass không được dùng để tự xóa/sửa audit hoặc tạo credential thứ hai không kiểm soát.

### 14.3. Khi tổ chức thiếu người để tách mọi nhiệm vụ

Một startup nhỏ có thể không có hai người chuyên trách cho mọi bước. Việc áp dụng SoD phải dựa trên rủi ro và quy định, không giả tạo hai account cho một người rồi đánh dấu PASS.

Các biện pháp bù trừ **có thể** cân nhắc theo mức rủi ro:

- Giới hạn số tiền/hạn mức và tách giao dịch lớn sang phê duyệt bên ngoài.
- Giữ audit bất biến/khó chỉnh sửa và giám sát bởi một người/đơn vị khác.
- Time-bound grant với cảnh báo tức thì, review hậu kiểm theo thời hạn chặt.
- Yêu cầu phê duyệt bất đồng bộ từ người có thẩm quyền không trực tiếp thực thi.
- Dùng provider-side approval hoặc automated control độc lập trong trường hợp phù hợp.
- Tạm ngừng thao tác đặc biệt thay vì bỏ SoD nếu yêu cầu pháp lý/bảo mật không cho phép ngoại lệ.

**Compensating control không đồng nghĩa hoàn toàn tương đương dual control.** Cần tài liệu đánh giá rủi ro còn lại, người phê duyệt và thời hạn xem xét.

## 15. Checklist vòng đời quyền: joiner, mover, leaver

Least privilege không phải bài kiểm một lần. Quyền dễ **tích tụ** khi con người và service đổi trách nhiệm.

### 15.1. Người gia nhập (joiner)

- [ ] **LP-LIFE-01:** Role mặc định hẹp, không auto-admin theo bộ phận hoặc tên email domain.
- [ ] **LP-LIFE-02:** Grant có scope tenant/project và owner được phê duyệt.
- [ ] **LP-LIFE-03:** Role xung đột được kiểm trước khi cấp; tránh cá nhân đồng thời nhận maker/checker trái chính sách.
- [ ] **LP-LIFE-04:** Phân biệt tài khoản người dùng và workload identity; không dùng credential cá nhân cho automation.
- [ ] **LP-LIFE-05:** Credential/secret nhận đúng audience, tài nguyên và hạn sử dụng.

### 15.2. Thay đổi vai trò (mover)

- [ ] **LP-LIFE-06:** Trách nhiệm mới được cấp đúng quyền **sau khi** xem quyền cũ cần thu hồi.
- [ ] **LP-LIFE-07:** Kiểm xung đột role khi user chuyển từ người tạo sang người duyệt.
- [ ] **LP-LIFE-08:** Cập nhật actor/tenant/project assignment, quan hệ resource và delegated grants.
- [ ] **LP-LIFE-09:** Session/cache/worker job cũ không giữ quyền trái giới hạn sau thay đổi.
- [ ] **LP-LIFE-10:** Có owner xác nhận quyền còn cần, không chuyển toàn bộ quyền cũ theo người.

### 15.3. Rời tổ chức hoặc kết thúc hợp đồng (leaver)

- [ ] **LP-LIFE-11:** Tài khoản/role/token và thiết bị được vô hiệu theo mức khẩn cấp.
- [ ] **LP-LIFE-12:** Shared credential từng biết hoặc do người đó quản lý được đánh giá rotation/revoke.
- [ ] **LP-LIFE-13:** Delegation, approvals đang chờ, schedule jobs và admin session được đánh giá lại.
- [ ] **LP-LIFE-14:** Ownership của secret, resource và service account được chuyển giao.
- [ ] **LP-LIFE-15:** Có bằng chứng quyền hiệu lực cũ không còn hoặc nằm trong cửa sổ đã phê duyệt.
- [ ] **LP-LIFE-16:** Audit, tài liệu phục vụ điều tra được giữ theo retention và phân quyền hợp lệ.

## 16. Chặn bypass và xử lý lỗi theo hướng bảo vệ

### 16.1. Những đường bypass thường gặp

| Đường | Rủi ro | Kiểm soát cần thiết |
| --- | --- | --- |
| Legacy `/v0/admin` | Không dùng policy mới | Route inventory, PEP và negative tests |
| Direct service call | Caller đi vòng gateway | Workload authorization tại service |
| Worker/queue | Message `approved=true` tự khai | Trusted job record, worker recheck/delegation |
| Cache | Allow cũ vượt hạn hoặc response cross-tenant | Scope, TTL, invalidation và authorization trước trả dữ liệu |
| DB admin credential | App bypass giới hạn tenant | DB roles/RLS/query scopes phù hợp |
| IAM wildcard | Role đọc/sửa mọi thứ dù app code có check | Effective permission review |
| Support/admin console | Quyền khẩn cấp không audit | Separate auth/approval, time-bound, logging |
| Batch/import | Không áp dụng maker-checker như API | SoD khi xử lý batch và đối soát |
| CI/CD/manual deploy | Người tự sửa quyền rồi triển khai | Independent review và pipeline controls |
| Backup restore | Policy cũ và role admin hồi sinh | Reconciliation trước mở traffic |

### 16.2. Bảng kết quả không có allow

| Tình huống | Hành vi với hành động nhạy cảm |
| --- | --- |
| Role/permission không áp dụng | Không thực thi |
| User/workload identity không xác minh được | Không thực thi |
| Policy trả `DENY` | Không thực thi |
| Policy trả `NO_MATCH` | Không thực thi |
| PDP timeout/response lỗi | Không thực thi, báo unavailable nếu cần |
| Approval Service timeout | Không tự đánh dấu đã phê duyệt |
| Approval hết hạn, bị hủy hoặc nội dung thay đổi | Yêu cầu phê duyệt hợp lệ mới |
| Cache grant quá hạn | Không dùng allow vượt policy |
| CI/CD policy kiểm tra lỗi | Không bypass gate bằng wildcard admin tự cấp |
| Audit bắt buộc không khả dụng | Xử lý theo chính sách an toàn; có thể dừng/chờ |

**Không khẳng định mọi lỗi đều phải trả 403.** Một timeout có thể được trả 503, nhưng cả hai không tạo side effect trái quyền. Việc audit lỗi có thể ghi event/counter là hành động vận hành cho phép; “không thực thi” ở đây nghĩa là không thực hiện **hành động nghiệp vụ nhạy cảm bị cấm**.

## 17. Kiểm thử least privilege: đừng chỉ đo happy path

### 17.1. Bảng test thiết yếu

| Test | Actor / điều kiện | Kỳ vọng |
| --- | --- | --- |
| Đúng scope | Giảng viên lớp A đọc điểm lớp A | Allow đúng record được phép |
| Sai resource | Giảng viên lớp A đọc điểm lớp B | Deny, không lộ điểm B |
| Sai tenant | Admin tenant A dùng ID học viên B | Deny và không có cross-tenant side effect |
| Hành động khác | Role chỉ có read thử export/delete | Deny |
| Workload sai | Notification Worker gọi refund | Deny ngay cả khi mTLS identity hợp lệ |
| Thiếu rule | Endpoint/action mới chưa định nghĩa | Deny by default |
| Quyền cấp tiếp | Operator thường thử cấp `iam:admin` cho mình | Deny |
| Sai audience | Token cấp cho API khác dùng tại Payment | Không chấp nhận identity/token |
| Credential expired | Token/grant quá hạn | Không tiếp tục có quyền |
| Policy timeout | PDP lỗi trong request export | Không tạo job/file |
| Cache stale | Role đã thu hồi, cache còn allow | Theo giới hạn revoke được duyệt; không cho vô hạn |
| Queue giả | Message tự khai tenant/role/approval | Worker không tin làm quyền |
| DB credential | Service runtime thử ghi bảng không cần | DB thực sự từ chối nếu ngoài scope |
| Secret scope | Order API thử đọc payment private key | Deny |
| Admin route | Caller ít quyền gọi legacy admin endpoint | Deny, không có side effect |

### 17.2. Test quyền hiệu lực

Một **negative test ở tầng app** có thể PASS khi code kiểm quyền đúng, nhưng role cloud/DB vẫn quá rộng. Vì vậy cần:

- Thử bằng **workload identity thật** trong môi trường kiểm soát tương đương.
- Kiểm các operation bị cấm ở IAM, KMS, secret manager, database, storage và queue.
- Đối chiếu grant chồng lấn và policy default.
- Kiểm những quyền có thể **tự cấp tiếp** trước khi cố đo các quyền khác.
- Ghi lại version và kết quả thực tế, không chỉ screenshot config.

Không thử thao tác phá hủy ngoài phạm vi kiểm soát. Test nên dùng tài nguyên thử, role hẹp và môi trường đủ an toàn để quan sát kết quả.

## 18. Kiểm thử SoD, đồng thời và tính toàn vẹn workflow

### 18.1. Bộ negative tests

- [ ] **SOD-TEST-01:** Requester tự phê duyệt cùng request bằng account ban đầu → deny.
- [ ] **SOD-TEST-02:** Requester đăng nhập account thứ hai cùng person identity → vẫn deny nếu policy yêu cầu hai người độc lập.
- [ ] **SOD-TEST-03:** Approver hợp lệ nhưng thuộc tenant khác → deny.
- [ ] **SOD-TEST-04:** Approver không có grant phù hợp amount/category → deny.
- [ ] **SOD-TEST-05:** Requester sửa amount/recipient sau approval → approval invalid, không thực thi.
- [ ] **SOD-TEST-06:** Retry/replay event approval cũ cho request khác → deny.
- [ ] **SOD-TEST-07:** Worker nhận message `approved=true` nhưng trusted job chưa duyệt → không thực thi.
- [ ] **SOD-TEST-08:** Hai request phê duyệt đồng thời dùng cùng version → chỉ transition hợp lệ được commit; không xử lý trùng.
- [ ] **SOD-TEST-09:** Approval bị revoke/hết hạn trước execution → dừng hoặc xử lý theo hợp đồng đã duyệt.
- [ ] **SOD-TEST-10:** User tự cấp approver role hoặc thay policy ngay trước approval → bị kiểm soát theo quy trình role grant và SoD.
- [ ] **SOD-TEST-11:** Audit/provenance không thể liên kết approver với identity thật → không tự kết luận PASS.
- [ ] **SOD-TEST-12:** Restore backup hoặc rollback code phục hồi đường tự phê duyệt → regression test phát hiện.

### 18.2. Kiểm thử race condition và TOCTOU

Ví dụ:

1. User tạo request với số tiền A.
2. Approver duyệt A.
3. Một request song song đổi số tiền sang B.
4. Worker đọc flag `APPROVED` nhưng không kiểm nội dung.
5. Giao dịch B được thực hiện với approval của A.

**Cách phòng vệ:** buộc approval vào **revision/content digest** bất biến, kiểm được tại lúc thực thi; dùng transaction, optimistic concurrency/locking và cơ chế idempotency phù hợp. Nếu dữ liệu thay đổi, phải có trạng thái yêu cầu duyệt lại.

Với hệ thống phân tán, cần xét cả queue replay, retry sau timeout và provider chưa biết đã thực hiện hay chưa. SoD **không tự giải quyết exactly-once delivery**; phải thiết kế tính bất biến của lệnh và sự an toàn khi thực thi lặp lại.

### 18.3. Property-based và mutation tests

Tính chất tham khảo:

> Giữ nguyên giao dịch và danh tính người yêu cầu, việc thay header, account alias, thứ tự event hoặc thời điểm retry không được làm một giao dịch **chưa có phê duyệt độc lập hợp lệ** trở thành đã được phép thực thi.

Có thể cố ý đưa lỗi trong môi trường thử:

- Bỏ điều kiện `requesterPersonId != approverPersonId`.
- Chỉ kiểm `role == APPROVER` và bỏ tenant.
- Bỏ revision/content digest.
- Cho worker tin `approved=true` trong message.
- Thay `decision !== ALLOW` bằng chỉ `decision === DENY`.
- Mở wildcard IAM cho người tạo request.
- Dùng cache cũ sau khi role bị thu hồi.

Bộ test phải phát hiện. Không thực hiện mutation làm yếu kiểm soát trên production.

## 19. Fault injection và kiểm chứng hành vi khi lỗi

| Lỗi được đưa vào môi trường thử | Nguy cơ | Kết quả an toàn cần thấy |
| --- | --- | --- |
| Identity provider lỗi | Trust user ID từ header | Không cấp/thi hành quyền khi thiếu identity hợp lệ |
| PDP timeout | Chọn allow fallback | Không có action nhạy cảm |
| Approval Service lỗi | Tự đánh dấu approved | Không hoàn tất workflow |
| Cache policy cũ | Role bị thu hồi vẫn dùng dài hạn | Không vượt cửa sổ hiệu lực |
| Queue giao lại message | Thực thi một approval nhiều lần | Idempotency và state guard |
| Database transaction bị xung đột | Hai approver/worker cùng chạy | Không commit trạng thái không hợp lệ |
| Audit storage lỗi | Hành động đặc quyền không có bằng chứng bắt buộc | Hành vi theo security policy, có thể dừng/chờ |
| Secrets Manager lỗi | Dùng root credential dự phòng | Không mở rộng quyền |
| Rollback code | Legacy bypass hoạt động trở lại | Không deploy bản phá invariant |
| Network fallback | Bỏ xác thực service để giữ uptime | Không cho thao tác ngoài quyền |

**Fault injection** phải kiểm cả kết quả bên ngoài và **side effect thực tế**: không có bản ghi bị sửa, không tạo job/file, không gọi provider hoặc cấp grant trái phép. Một response HTTP 403 chưa đủ nếu thao tác bị cấm đã xảy ra trước khi kiểm quyền.

## 20. Evidence pack và quy trình review

### 20.1. Bộ bằng chứng tối thiểu

| Thành phần | Nội dung cần có |
| --- | --- |
| Phạm vi review | Service, workflow, host/route, tenant, policy version, environment |
| Identity inventory | Actor/workload/roles và nguồn xác minh danh tính |
| Permission matrix | Actor–action–resource–tenant–context và quyền hiệu lực |
| Conflict matrix | Vai trò hoặc nhiệm vụ không được kiêm nhiệm, phạm vi xung đột |
| Security invariants | Các điều kiện phải giữ, owner và điểm thực thi |
| Enforcement diagram | PEP/PDP, database, queue, worker, IAM, CI/CD, audit |
| Test results | Positive, negative, SoD, concurrency, fault injection, regression |
| Lifecycle evidence | Quy trình cấp, đổi, thu hồi role; token/cache và break-glass |
| Rollout guardrails | Canary, audit/metrics, điều kiện dừng và rollback an toàn |
| Residual risk | Ngoại lệ, biện pháp bù trừ, người chấp nhận, hạn xem lại |

### 20.2. Quy trình review gợi ý

1. **Define scope:** xác định workflow và tài sản có rủi ro cao.
2. **Threat model:** xem xét lạm dụng bởi user hợp lệ, người duyệt có động cơ xấu, service bị chiếm quyền và attacker từ ngoài.
3. **Map identity & permissions:** inventory bao gồm role inheritance, service account, CI và emergency.
4. **Define invariants & SoD conflicts:** xác định chính xác giao dịch nào cần người duyệt độc lập.
5. **Inspect controls:** nơi enforce, dữ liệu identity và policy source, đường bypass.
6. **Run tests:** negative, effective permission, concurrency, timeout và side effects.
7. **Resolve differences:** đối chiếu behavior với nhu cầu hợp lệ; không giữ allow quá rộng vì “legacy đã như thế”.
8. **Record decision:** PASS/FAIL/NEEDS_EVIDENCE cho từng gate, phương án khắc phục, owner và ngày review.
9. **Verify after rollout:** giám sát role/policy drift, quyền mới và các phiên bản còn hoạt động.

### 20.3. Mẫu biên bản review dạng Markdown

```markdown
# Secure Design Review: Access & SoD

Scope:
- Service/workflow:
- Environment, tenants, owners:
- Code/policy/config versions:

Security invariants:
- INV-LP-01:
- INV-LP-02:
- INV-SOD-01:
- INV-SOD-02:

Conflict rules:
- Requester versus approver:
- Role-grant requester versus role-grant approver:
- Policy author versus privileged release approver:

Checklist findings:
| ID | Status | Evidence | Owner | Due date |
|----|--------|----------|-------|----------|
| LP-INV-04 | NEEDS_EVIDENCE | ... | ... | ... |
| SOD-DYN-02 | FAIL | ... | ... | ... |
| SOD-TEST-05 | PASS | ... | ... | ... |

Gates:
- No unauthorized action or cross-tenant access:
- No self-approval at required workflow:
- No privileged bypass via worker/legacy/CI:
- No fail-open under dependency errors:

Residual risk:
- Description:
- Compensating controls:
- Approver and expiration:

Decision:
- ACCEPT / NEEDS_REVISION / BLOCK_RELEASE
- Rationale and review owner:
```

Mẫu trên là **ví dụ**, không phải chuẩn bắt buộc của một tổ chức. `N/A` và risk acceptance phải có lý do, không dùng để biến việc thiếu test thành PASS.

## 21. Rollout, migration và rollback của mô hình quyền

### 21.1. Chuyển từ global admin sang scope và SoD

Một kế hoạch an toàn có thể gồm:

| Giai đoạn | Công việc | Điều kiện tiếp tục |
| --- | --- | --- |
| **Inventory** | Liệt kê role/global grants, automation, legacy và owner | Không bỏ qua đường đặc quyền |
| **Design** | Định nghĩa action/resource scope, conflict rules, invariant | Có policy owner và test plan |
| **Shadow evaluate** | Đánh giá policy mới song song để tìm chênh lệch | Không dùng kết quả shadow gây side effect |
| **Harden bypass** | Sửa các đường fail-open và dữ liệu chéo tenant nghiêm trọng | Không chờ migration dài hạn nếu lỗ hổng hoạt động |
| **Enforce canary** | Áp dụng policy và SoD vào nhóm workflow/tenant giới hạn | Negative/fault tests đạt, có giám sát |
| **Expand** | Chuyển API, queue/worker, IAM/CI và support tool | Mọi phiên bản hoạt động cùng giữ invariant |
| **Revoke old grants** | Thu hồi `GLOBAL_ADMIN`, service shared key, legacy routes | Không còn consumer hợp lệ phụ thuộc |
| **Verify** | Kiểm quyền hiệu lực và audit sau thay đổi | Không phục hồi đặc quyền cũ qua cache/rollback |

### 21.2. Những quyết định an toàn khi không thể rollback

Rollback code không nên đồng nghĩa rollback policy về wildcard admin. Các lựa chọn:

- Giữ policy chặn ở edge/service và rollback phần chức năng không ảnh hưởng invariant.
- Roll forward bằng bản sửa tương thích với policy hẹp.
- Tắt tạm thao tác nhạy cảm nếu phiên bản cũ không hỗ trợ SoD.
- Không phục hồi backup quyền/phê duyệt cũ nếu nó tạo self-approval hoặc tăng quyền.
- Kiểm các job đang chạy và session/token đã phát trước thay đổi.

**Mixed-version** cần test: API mới + worker cũ, policy mới + cache cũ, Approval Service cũ + Payment Service mới, và các đường emergency. Một phiên bản cũ còn có khả năng bypass đủ làm gate bảo mật thất bại.

## 22. Bài tập áp dụng checklist vào case study

### 22.1. Đề bài

Trong hệ thống học tập nhiều tenant:

1. `school-admin-A` có role `ADMIN` cho phép vừa tạo user vừa tự cấp role approver cho chính mình.
2. Một nhân viên tài chính tạo refund và phê duyệt bằng hai account cá nhân nhưng cùng một người.
3. Payment Worker chỉ nhận `job_id` song không kiểm approval revision; requester sửa amount sau duyệt.
4. Export Worker dùng database account có quyền đọc mọi tenant, dù API chỉ cho xuất tenant A.
5. Một endpoint `/legacy/export` bypass bộ policy mới.
6. Approval Service timeout thì handler mặc định `approved = true` để tránh chậm.
7. CI build job có quyền chỉnh production IAM và deploy trực tiếp, không có người review.
8. Một break-glass key chung không có hạn, được lưu ở biến môi trường của hai service.
9. Bộ test hiện tại chỉ kiểm giao dịch hợp lệ của tenant A được hoàn thành.
10. Nhóm định triển khai ngay vì “đã có bảng RBAC”.

**Yêu cầu thực hành:**

1. Phân loại mỗi vấn đề thuộc least privilege, SoD, complete mediation, fail securely hoặc nhiều nguyên tắc.
2. Viết tối thiểu năm security invariants.
3. Điền checklist với trạng thái và bằng chứng cần bổ sung cho các mục `LP-INV-04`, `LP-WL-05`, `SOD-DYN-02`, `SOD-DYN-05`, `SOD-CI-03` và `SOD-BG-02`.
4. Đề xuất ma trận conflict và role-to-action-to-scope.
5. Thiết kế test ngăn hai account cùng người phê duyệt, thay amount sau approval và bypass qua worker.
6. Nêu giai đoạn rollout, điều kiện dừng và cách rollback không hồi sinh lỗi.

### 22.2. Hướng giải quyết tham khảo

**Phân loại:**

- Admin tự cấp role: least privilege **và** SoD quản trị quyền.
- Hai account một người: dynamic SoD thất bại do dùng identity cấp account thay vì danh tính người thật.
- Sửa amount sau duyệt: invariant về nội dung đã được phê duyệt và TOCTOU bị phá.
- Worker DB admin: least privilege và defense in depth không đạt.
- Legacy route: complete mediation không đạt.
- Approval timeout tự allow: fail securely và SoD không đạt.
- CI build tự triển khai/sửa IAM: least privilege và SoD thay đổi production.
- Break-glass key chung: least privilege, accountability và quyền khẩn cấp không đạt.
- Chỉ có positive test: thiếu bằng chứng cho các bất biến quan trọng.

**Invariants:** không đọc dữ liệu chéo tenant; người request không tự approve cùng giao dịch; approval chỉ áp dụng đúng revision; worker không thực thi khi approval không hợp lệ; policy timeout không tạo allow; không có quyền tự cấp admin ngoài quy trình; credential khẩn cấp có hạn và audit.

**Ưu tiên sửa:** chặn ngay fail-open, cross-tenant và đường legacy đặc quyền nếu đang hoạt động. Tiếp theo đưa workflow approval vào dữ liệu bất biến, kiểm identity person và transaction, cô lập quyền worker và CI, thay break-glass, rồi kiểm runtime và rollout có canary.

**Negative tests:** actor A đọc/ghi tenant B; requester duyệt qua hai account; thay nội dung sau duyệt; replay queue job; Approval Service timeout; build job cố sửa IAM; runtime service cố đọc secret ngoài scope; rollback phục hồi route legacy.

**Kết luận review:** Trạng thái phù hợp là **BLOCK_RELEASE / NEEDS_REVISION**, không thể chấp nhận chỉ dựa trên bảng RBAC và positive tests. Chỉ khi gate quan trọng được chứng minh bằng bằng chứng runtime và workflow thì mới mở rộng triển khai.

## 23. Checklist tổng hợp dùng ngay cho review cuối

Checklist ngắn sau không thay các mục chuyên sâu mà giúp người review xác nhận các lớp lớn không bị bỏ sót:

- [ ] Đã liệt kê **mọi loại actor và workload** có thể tác động lên hệ thống.
- [ ] Có permission map đúng **action–resource–tenant–context–time**, không chỉ role name.
- [ ] Quyền admin, wildcard và khả năng cấp tiếp có owner, lý do và phạm vi hẹp.
- [ ] User và workload bị giới hạn bởi **quyền hiệu lực**, đã test với identity thật.
- [ ] API, batch, worker, legacy, cache và storage không trở thành đường bypass.
- [ ] Dữ liệu riêng và thao tác bulk/export có kiểm quyền trên resource/tenant đúng.
- [ ] Quyền production, KMS, secret manager, database và CI/CD được phân tách theo nhiệm vụ.
- [ ] Các cặp nhiệm vụ **xung đột** đã được ghi thành ma trận với phạm vi rõ.
- [ ] Dynamic SoD so danh tính người thật trong giao dịch, không chỉ hai account.
- [ ] Approval liên kết request ID, tenant, amount, recipient, revision và expiry.
- [ ] Người tạo không tự cấp approver/admin role để duyệt thao tác của mình.
- [ ] Worker kiểm approval từ nguồn có thẩm quyền và không tin flag trong message.
- [ ] Race, replay, retry và TOCTOU không tạo phê duyệt hoặc side effect trái quyền.
- [ ] User lifecycle và revoke xử lý token/cache/job cũ theo cửa sổ có thể chứng minh.
- [ ] Break-glass/JIT có hạn, scope, audit, cảnh báo và biện pháp giám sát độc lập.
- [ ] Khi identity/PDP/Approval/KMS lỗi, hệ thống không mặc định allow.
- [ ] Có negative tests và fault injection cho quyền ngoài scope, self-approval, replay và dependency timeout.
- [ ] Có audit đủ truy nguyên người đề nghị, người phê duyệt, workload thực thi và kết quả.
- [ ] Canary, mixed-version, rollback và backup restore không tái mở đặc quyền legacy.
- [ ] Mỗi mục review có trạng thái, bằng chứng, owner, residual risk và thời hạn khắc phục.

## 24. Kết luận

**Checklist least privilege và separation of duties** là công cụ biến hai nguyên tắc thành **các điều kiện có thể kiểm chứng**. Least privilege hỏi: *Chủ thể này có quyền quá mức cần thiết trên hành động, tài nguyên, tenant, môi trường hoặc thời gian không?* Separation of duties hỏi: *Một người hoặc một đường thực thi có thể tự hoàn tất một giao dịch nhạy cảm mà không có kiểm tra độc lập được yêu cầu không?*

Để đánh giá kiến trúc theo *Secure Design Principles*, hãy bắt đầu với **trust boundary và security invariant**, inventory quyền hiệu lực, xác định nhiệm vụ xung đột, đặt enforcement ở mọi đường thực thi, rồi kiểm tra cả hành vi bình thường lẫn **trạng thái lỗi, đồng thời, revoke, cache, worker, rollout và rollback**. Tập trung vào bằng chứng test và hậu quả thật: **không có quyền thì không có thao tác; không có phê duyệt độc lập hợp lệ thì không thực thi hành động cần SoD**.

Checklist chỉ hữu ích khi một ô **PASS** đi kèm điều đã được chứng minh, một ô **FAIL** dẫn đến khắc phục, và một ô **NEEDS_EVIDENCE** không bị che bởi khẩu hiệu “đã dùng RBAC”. Thực hiện như vậy giúp hệ thống giảm đặc quyền dư thừa, hạn chế gian lận/sai sót và duy trì các bất biến bảo mật khi thiết kế tiến hóa.


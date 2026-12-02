# Threat model review: Rà soát mô hình đe dọa cho hệ thống phân quyền

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích **threat model review** là gì, khi nào cần thực hiện và khác gì với kiểm thử xâm nhập, kiểm toán quyền hay việc chỉ vẽ sơ đồ kiến trúc.
2. Rà soát một mô hình đe dọa qua **tài sản cần bảo vệ, luồng dữ liệu, ranh giới tin cậy, mục tiêu của tác nhân và giả định an ninh**.
3. Dùng **STRIDE** và các abuse case để tìm rủi ro về authorization theo **subject, action, resource, context**; bao gồm RBAC, ABAC, ACL, tenant và thực thi tại server.
4. Đánh giá chất lượng các biện pháp giảm thiểu, mức độ bằng chứng, rủi ro còn lại và trách nhiệm khắc phục.
5. Biến kết quả review thành **yêu cầu kiểm soát có thể kiểm thử**, lưu hồ sơ và xác định khi nào phải review lại.

## 1. Threat model review là gì?

Trong module `SECURITY_AUTHORIZATION_FUNDAMENTALS`, authentication xác minh **ai** đang gửi yêu cầu; authorization quyết định **chủ thể** (`subject`) có được thực hiện **hành động** (`action`) trên **tài nguyên** (`resource`) trong **ngữ cảnh** (`context`) cụ thể hay không. Một người đăng nhập thành công vẫn có thể không được phép xuất dữ liệu tenant khác hoặc tự cấp role quản trị.

**Threat modeling** là quá trình mô tả hệ thống, tài sản, ranh giới tin cậy, những tình huống lạm dụng có thể xảy ra và cách kiểm soát chúng. **Threat model review** là hoạt động **kiểm tra lại chất lượng và tính đúng đắn của mô hình đó**, đối chiếu với thiết kế và cách hệ thống thực sự hoạt động.

Một review tốt phải trả lời được:

- **Đã mô hình hóa đúng hệ thống chưa?** Có bỏ sót API, service account, worker, export, token, cache, message queue hoặc đường truy cập dữ liệu nào không?
- **Tài sản và ranh giới có đầy đủ không?** Ví dụ dữ liệu khách hàng được cách ly theo tenant, quyền cấp role và chính sách là tài sản cần bảo vệ.
- **Đã nhận diện đủ các đường lạm dụng đáng kể chưa?** Đặc biệt là cấp quyền quá mức, IDOR/BOLA, leo thang đặc quyền và truy cập xuyên tenant.
- **Biện pháp kiểm soát có thật và đặt đúng chỗ không?** “API xác thực user” chưa chứng minh đã kiểm quyền trên đúng tài nguyên ở server.
- **Rủi ro còn lại được quyết định thế nào?** Có bằng chứng, owner, ưu tiên, hạn xử lý và người chấp nhận rủi ro đúng thẩm quyền không?

| Hoạt động | Mục đích | Kết quả điển hình |
|---|---|---|
| Threat modeling ban đầu | Xây bức tranh tài sản, luồng, đe dọa và giả định | Mô hình/DFD, abuse case, danh sách control |
| **Threat model review** | Xác nhận mô hình đúng, đủ, còn phù hợp và control có thể chứng minh | Phát hiện thiếu sót, câu hỏi cần xác minh, quyết định review |
| Security code review | Kiểm tra hiện thực cụ thể | Lỗi code, điều kiện bị thiếu, đề xuất sửa |
| Penetration/security testing | Thử các hành vi vượt chính sách trong phạm vi được phép | Kết quả thực nghiệm, bằng chứng PASS/FAIL |
| Access/audit review | Đối chiếu quyền, chính sách và quyết định đã xảy ra | Quyền dư, sai lệch, hồ sơ khắc phục |

Một threat model review có thể kết luận **thiếu bằng chứng** chứ không nhất thiết phát hiện lỗ hổng đã khai thác được. Ngược lại, việc có danh sách STRIDE hoặc sơ đồ đẹp chưa chứng minh mô hình đã bao phủ các rủi ro quan trọng.

## 2. Khi nào cần review?

Review nên diễn ra **trước khi triển khai** một hệ thống hoặc thay đổi có ảnh hưởng đến ranh giới quyền; đồng thời được làm lại khi kiến trúc hoặc nguy cơ thay đổi đáng kể. Một số yếu tố kích hoạt:

- Thêm endpoint, hành động đặc quyền hoặc luồng export dữ liệu.
- Triển khai RBAC/ABAC mới, thay role inheritance, cấp quyền trực tiếp hoặc chính sách chia sẻ theo object.
- Cho phép nhiều tenant, chuyển tài nguyên giữa tenant hoặc thêm ngoại lệ support xuyên tenant.
- Thay đổi session, token, impersonation, service account, worker hoặc ủy quyền giữa các dịch vụ.
- Di chuyển kiểm tra quyền sang gateway/PDP trung tâm, cập nhật policy engine hoặc thêm cache quyết định.
- Bổ sung tích hợp bên ngoài, job nền, event consumer hoặc đường admin/debug.
- Phát hiện lỗ hổng, sự cố, thay đổi quy định dữ liệu hoặc có kết quả kiểm thử trái giả định cũ.

Chu kỳ định kỳ (ví dụ mỗi quý hoặc trước mỗi đợt phát hành lớn) cần do tổ chức quyết định dựa trên rủi ro; không có một tần suất cố định phù hợp mọi hệ thống. Review theo thay đổi giúp tránh trường hợp mô hình đã “đạt” trên phiên bản cũ nhưng không còn mô tả runtime hiện tại.

## 3. Những đầu vào phải có trước khi review

Thay vì chỉ đọc một bản vẽ, reviewer nên yêu cầu các đầu vào mô tả **bề mặt bảo vệ và điểm ra quyết định**:

| Đầu vào | Cần làm rõ | Vì sao cần |
|---|---|---|
Kiến trúc và luồng dữ liệu | Client, API, gateway, PDP/PEP, DB, queue, worker, bên thứ ba | Phát hiện đường đi bỏ qua authorization |
Asset inventory | Dữ liệu khách hàng, secrets, policies, role/grant, audit log, export artifact | Biết cái gì cần bảo vệ và mức tác động |
Principal inventory | User, admin, service account, OAuth client, job, support agent | Không bỏ sót chủ thể có thể yêu cầu hoặc thực thi |
Action & resource catalog | `read`, `update`, `delete`, `export`, `role.assign` trên từng object | Tránh mô hình role quá chung, thiếu action nhạy cảm |
Authorization model | RBAC, ABAC, ACL/ownership, tenant scope, policy version | Hiểu điều kiện cấp quyền thực tế |
Trust & data ownership | Nguồn authoritative cho user ID, role, tenant, owner, status | Xác định thuộc tính nào không được tin từ client |
Operational behavior | Token/session, cache, revoke, fail policy, rollout, downtime | Bắt rủi ro quyết định cũ hoặc fail-open |
Control evidence | Mã/sơ đồ điểm thực thi, kiểm thử, log/traces, change approvals | Không ghi “đã kiểm soát” chỉ từ lời mô tả |

**Tài sản cần bảo vệ** không chỉ là dữ liệu. Chúng còn gồm quyền gán role, thay đổi policy, khóa bí mật, khả năng ký token, tính toàn vẹn audit log và ranh giới tenant. Nếu một attacker không đọc dữ liệu trực tiếp nhưng có thể sửa ACL hoặc chính sách, rủi ro vẫn nghiêm trọng.

### Cách viết giả định để có thể kiểm chứng

Thay vì “mọi API đều có xác thực”, dùng giả định kiểm chứng được:

> “Tất cả endpoint `invoice.export`, kể cả worker gọi nội bộ, lấy tenant từ bản ghi hóa đơn trên server; so membership và scope của người khởi tạo; từ chối nếu thiếu dữ kiện; không tạo file export trước khi quyết định ALLOW.”

Reviewer có thể yêu cầu danh sách endpoint, code PEP và test tương ứng. Nếu chưa có bằng chứng, ghi `UNVERIFIED` thay vì coi giả định là kiểm soát đã vận hành.

## 4. Bước 1: Rà soát phạm vi, tài sản và luồng dữ liệu

Ví dụ mô hình hóa một SaaS quản lý hóa đơn nhiều tenant:

```mermaid
flowchart LR
  C["Browser / mobile (untrusted)"] -->|Token + request| API["Billing API / PEP"]
  API -->|Decision request| PDP["PDP / policy engine"]
  PDP -->|Role, membership, ACL| IAM["IAM / grants"]
  PDP -->|Tenant, owner, status| DB["Invoice DB"]
  API -->|Authorized read/write| DB
  API -->|Authorized enqueue| Q["Export queue"]
  Q --> WORKER["Export worker / PEP"]
  WORKER -->|Recheck authorization| PDP
  WORKER -->|Read invoice| DB
  WORKER -->|Write export| OBJ["Object storage"]
  API --> AUDIT["Audit events"]
  WORKER --> AUDIT
  ADMIN["Admin / support portal"] --> API
```

Đây là sơ đồ **tối thiểu** để hỏi về authorization; dự án thực có thể có gateway, CDN, cache, các service hoặc kênh hỗ trợ khác. Reviewer cần đánh dấu các **ranh giới tin cậy** khi thông tin chuyển từ một miền kiểm soát sang miền khác:

1. **Client → API:** role, tenant, owner hoặc permission do client khai không phải dữ kiện có thẩm quyền.
2. **API → PDP/PIP:** PDP cần tài nguyên thật, tenant và thuộc tính hiện hành; tránh dùng dữ liệu cũ hoặc sai đối tượng.
3. **Tenant A ↔ Tenant B:** membership của A không tự cho phép truy cập B, kể cả role cùng tên.
4. **API → queue → worker:** worker thường có credential rộng hơn user; cần ràng buộc người khởi tạo và phạm vi thao tác.
5. **Service → storage/export:** quyền đọc bucket bằng service account không đồng nghĩa người gọi được phép tải file.
6. **Policy/cache → enforcement:** cache hoặc phiên bản policy cũ không được phục hồi quyền đã hết hiệu lực.

Một **câu hỏi review hiệu quả** là: “Nếu user đoán được ID invoice của tenant khác và gọi thẳng API export, ranh giới nào kiểm tra quyền trên ID đó? Trong service nào? Kiểm trước hay sau khi worker tạo file?” Câu trả lời cần dựa trên luồng và bằng chứng; chỉ nói “đã có JWT” không giải quyết được.

### Phạm vi tin cậy và luồng không xuất hiện trên sơ đồ

Các đường thường bị bỏ sót gồm:

- GraphQL resolver, batch API, admin endpoint hoặc webhooks.
- Tác vụ async, cron job, message consumer, retry và dead-letter replay.
- Export tạo sẵn, URL có chữ ký, cache CDN, file tạm và backup.
- Service-to-service với credential riêng, truy cập kho dữ liệu từ migration/script hỗ trợ.
- Đăng nhập lại, đổi tenant, thu hồi session, impersonation, SSO và refresh token.

Reviewer nên đối chiếu kiến trúc với **danh mục điểm vào/điểm ra hiện hành**; không nhất thiết vẽ mọi hàm, nhưng không được bỏ đường có đặc quyền hoặc xử lý dữ liệu đáng kể.

## 5. Bước 2: Rà soát các đe dọa theo STRIDE và abuse case

STRIDE là cách đặt câu hỏi theo sáu nhóm đe dọa, không phải một checklist tự động bảo đảm đầy đủ. Với authorization:

| Nhóm | Câu hỏi review | Ví dụ sai lệch |
|---|---|---|
| **S – Spoofing** | Principal, token issuer/audience và service identity có được xác minh? | Service tin `user_id` từ header client |
| **T – Tampering** | Ai có thể sửa role, ACL, tenant/owner, grant, policy, job payload? | Member tự sửa trường `is_admin` |
| **R – Repudiation** | Có liên kết ai cấp quyền, người duyệt và quyết định thực thi? | Không truy ngược được người cấp đặc quyền |
| **I – Information disclosure** | Có đọc/export tài nguyên không thuộc quyền, kể cả qua cache/link? | IDOR/BOLA dẫn tới lộ hóa đơn tenant khác |
| **D – Denial of service** | Lỗi PDP/PIP có tạo fail-open hoặc khiến quyền sai? | PDP timeout và API mặc định ALLOW |
| **E – Elevation of privilege** | Có chuỗi quyền thấp → sửa grant/role/owner → hành động nhạy cảm? | Project member tự thành tenant admin |

**Abuse case** mô tả mục tiêu trái phép với điều kiện ban đầu rõ ràng. Ví dụ:

> “Một user có role `billing.viewer` trong tenant A cố yêu cầu `invoice.export` cho tài nguyên thuộc tenant B, qua API trực tiếp và qua export job. Hệ thống phải từ chối trên cả hai đường, không tạo artifact và không phát sinh URL tải.”

Đây là **giả thuyết đe dọa để kiểm thử**, chưa phải kết luận hệ thống hiện tại có lỗ hổng. Cần truy lại mỗi cạnh, phiên bản policy và dữ kiện thực tế trước khi xác nhận.

### Ba loại lỗ hổng phân quyền cần ưu tiên

- **BOLA/IDOR (quyền cấp theo object):** đã xác thực nhưng được truy cập ID đối tượng của người khác vì API chỉ kiểm role chung.
- **Broken function-level authorization:** user thường gọi endpoint xuất dữ liệu, đổi role hoặc sửa policy vốn chỉ dành cho chủ thể có quyền cao.
- **Privilege escalation qua kết hợp các quyền:** một action sửa group/ACL/owner cho phép tự tạo quyền thực hiện action khác; hoặc service có quyền rộng bị lợi dụng làm thay.

Với hệ thống đa tenant, thêm câu hỏi: “Trong từng bước của abuse case, scope tenant của actor, role/grant và resource còn khớp không?”. Có role admin ở tenant A **không chứng minh** được quyền quản trị tenant B.

## 6. Bước 3: Rà soát biện pháp kiểm soát của từng đe dọa

Một phát hiện threat modeling nên có một hoặc nhiều **security control** và bằng chứng kiểm chứng. Bảng dưới đây là bộ câu hỏi dành riêng cho authorization:

| Vấn đề cần review | Control kỳ vọng | Cách kiểm chứng |
|---|---|---|
| Authenticated nhưng không có quyền | PEP kiểm tra action/resource/context, default deny | API test của user không đủ quyền; không có side effect |
| Role quá rộng hoặc gán role trái phép | `role.assign` riêng theo target role/scope; giới hạn ủy quyền | Member thường không tự gán admin; admin hợp lệ vẫn cấp đúng |
| Thiếu quyền cấp trên đối tượng | Kiểm ownership/ACL/relationship trên resource thật | Đổi object ID, xác nhận DENY/404 |
| Cross-tenant | Tenant từ DB và membership authoritative, kiểm mọi bước | User tenant A không đọc/sửa/export tenant B |
| ABAC giả mạo | Thuộc tính từ server/PIP; kiểm nguồn, version, thời điểm | Client đổi department/owner không ảnh hưởng grant |
| Token/session cũ | Revocation/permission freshness theo hợp đồng | Token cấp trước revoke bị chặn đúng hạn |
| Cache quyết định cũ | Invalidation, version binding, TTL phù hợp | Warm ALLOW → revoke → thử mọi replica |
| Job đặc quyền làm thay user | Worker kiểm initiator, action, resource, scope lúc thực thi | Job được enqueue trái phép không tạo export |
| Policy lỗi hoặc không tải được | Fail policy rõ ràng, hành động nhạy cảm không tự ALLOW | Mô phỏng PDP timeout/missing attribute |
| API thực thi trước khi kiểm | Authorization trước side effect và kiểm ở điểm commit khi cần | Test truy vết DB/file/job; không chỉ HTTP status |
| Audit thiếu bằng chứng | Decision và enforcement có request ID, policy version | Đối chiếu audit event với hành vi API/worker |

**Kiểm tra vị trí control** quan trọng bằng kiểm tra bản thân control. Ví dụ middleware kiểm `invoice.read` ở gateway chưa đủ cho luồng `invoice.export` chạy bởi worker. Cần chỉ rõ service/handler hoặc PEP nào chặn thao tác và dữ kiện nào được dùng.

### Đánh giá control có hiệu lực hay chỉ tồn tại trên giấy

Trạng thái kiểm chứng nên được ghi rõ:

- **DESIGNED:** có thiết kế hoặc policy, nhưng chưa có bằng chứng hiện thực.
- **IMPLEMENTED:** có code/config và điểm thực thi, chưa chứng minh đủ hành vi.
- **VERIFIED:** test và bằng chứng phù hợp với phiên bản/phạm vi đang review.
- **PARTIALLY_VERIFIED:** chỉ một số endpoint, tenant hoặc replica đã được kiểm.
- **FAILED:** có bằng chứng control không bảo vệ được tình huống.

Tránh gộp “đã thêm middleware” và “đã chặn được yêu cầu trái phép” vào cùng một trạng thái. Review phải xem **kết quả cuối**, kể cả HTTP response, nội dung trả về và tác dụng phụ trong DB, queue hoặc storage.

## 7. Bước 4: Phản biện mô hình bằng đường tấn công có điều kiện

Một mô hình đủ giá trị phải biểu diễn được **trạng thái ban đầu**, **chuỗi hành động** và **trạng thái quyền sau mỗi bước**. Đừng chỉ liệt kê “Privilege escalation: High” mà không giải thích làm thế nào một principal có quyền thấp lại có thể đạt mục tiêu nhạy cảm.

Ví dụ một tình huống review: user `analyst-7` của tenant A được sửa danh sách cộng tác viên trong dự án P. Quản trị tenant mới được cấp role `tenant_admin`. API có một endpoint dùng chung để mời project member và cấp membership của tenant. Người review cần xác minh liệu quyền `project.member.manage` có thể bị dùng để **gán role cấp tenant** hay không.

```mermaid
flowchart TD
    A["S0: analyst-7 có quyền manage collaborator của dự án P"] --> B["S1: gửi yêu cầu membership với scope=tenant"]
    B --> C{"PEP kiểm tra role.assign + scope + requestedRole?"}
    C -->|Có, DENY đúng| D["Đường tăng quyền bị chặn"]
    C -->|Không / kiểm quá rộng| E["S2: cấp tenant_admin trái phép"]
    E --> F{"Role mới có hiệu lực?"}
    F -->|Có| G["S3: thao tác quản trị tenant A"]
    F -->|Không| H["Dừng: không đủ điều kiện đường đi"]
    G --> I["Tác động: tăng đặc quyền trái policy"]
```

Sơ đồ trên là **giả thuyết**, không phải khẳng định lỗ hổng đã tồn tại. Reviewer phải kiểm tra từng điều kiện:

1. User có thật sự gọi được endpoint hay không?
2. Server có lấy scope, target role và actor tenant từ nguồn có thẩm quyền không?
3. Chính sách có yêu cầu quyền **gán chính role đó**, hay chỉ kiểm “có thể mời thành viên”?
4. Có bắt buộc approval độc lập hoặc cơ chế chống tự cấp quyền?
5. Giao dịch có ghi grant không? Có audit? Grant mới có được PDP chấp nhận?
6. Từ role mới, API quản trị có kiểm tenant và action hiện hành trước khi thực thi không?

Nếu một bước đã chặn đúng, đường đi này được ghi **BLOCKED trong phạm vi đã test**. Không được vì thế kết luận tất cả đường tăng quyền đều an toàn; còn đường qua job, API khác, direct grant hay role kế thừa.

### Phân biệt đường dọc, ngang và xuyên tenant

| Loại đường | Trạng thái ban đầu | Mục tiêu trái phép | Ranh giới trọng yếu |
|---|---|---|---|
| Tăng quyền dọc | Member được quản lý dự án | Thành tenant admin, đổi policy | Quyền gán role và phê duyệt |
| Tăng quyền ngang | Viewer được đọc invoice A | Đọc invoice B cùng tenant nhưng không thuộc ACL | Object ID/owner/ACL |
| Vượt tenant | Admin tenant A | Xuất invoice tenant B | Membership tenant và phạm vi của từng resource |
| Confused deputy | User được enqueue tác vụ thường | Worker toàn quyền xuất báo cáo nhạy cảm | Chuyển ngữ cảnh quyền từ user sang worker |
| Theo thời gian | User có quyền trước revoke | Tiếp tục action sau khi bị thu hồi | Cache/token/session/policy version |

Một reviewer nên ưu tiên kiểm **bước chuyển trạng thái**: tạo role, sửa ACL, đổi owner, chuyển tenant, kích hoạt job, phát token có scope mới, thay rule chính sách. Các bước đó có thể mở một họ đường đi mới nếu thiếu PEP.

## 8. Bước 5: Đánh giá rủi ro, bằng chứng và kết luận review

Một danh sách dài cảnh báo chung sẽ gây mất tập trung. Reviewer cần phân loại **khả năng xảy ra và tác động** dựa trên điều kiện cụ thể, đồng thời đánh dấu mức chắc chắn của bằng chứng.

| Yếu tố | Câu hỏi thực tế |
|---|---|
| Điểm xuất phát | Cần tài khoản thường, admin, service account hay chỉ request chưa xác thực? |
| Mức độ kiểm soát | Actor có điều khiển ID, attribute, role, tenant, payload job hay policy không? |
| Phụ thuộc | Có cần phê duyệt, tương tác của user khác, race hiếm hoặc lỗi hạ tầng không? |
| Tác động | Mất bí mật, toàn vẹn, tính sẵn sàng, leo thang role hay xâm phạm ranh giới tenant? |
| Phạm vi | Một object, một tenant, nhiều tenant hay toàn hệ thống? |
| Tính tồn tại | Quyền kéo dài, token/cache stale, đường công khai hay chỉ một phiên? |
| Khả năng phát hiện | Log có ghi đủ policy version, request và enforcement/side effect không? |
| Kiểm soát bù | Có điểm chặn độc lập thực sự được kiểm chứng không? |

Ví dụ có thể đánh giá ưu tiên cao một luồng cho phép đọc dữ liệu tenant khác trên API thường dùng, trong khi một thiếu sót log chỉ ở môi trường thử nghiệm có phạm vi nhỏ có thể ưu tiên thấp hơn. Mức nghiêm trọng phải do tiêu chí rủi ro của tổ chức quyết định; **không tự động xem mọi threat hypothesis là sự cố đã xác nhận**.

### Trạng thái kết luận cho từng phát hiện

- `HYPOTHESIS`: đường đi khả nghi, chưa chứng minh đủ điều kiện.
- `CONFIRMED`: có bằng chứng xác minh điều kiện và hành vi trong phạm vi được phép.
- `BLOCKED`: control được thử và đã ngăn đường đi đã mô tả.
- `INCONCLUSIVE`: thiếu dữ liệu, log, quyền thử nghiệm hoặc độ phủ, chưa thể kết luận.
- `MITIGATED`: biện pháp đã thực hiện và kiểm thử lại thành công.
- `ACCEPTED_RISK`: người có thẩm quyền chấp nhận rủi ro còn lại có căn cứ, phạm vi, hạn xem xét lại; không tương đương lỗi đã được sửa.

Nên tách **tình trạng lỗ hổng** khỏi **tình trạng công việc**. Một phát hiện có thể đã xác nhận (CONFIRMED), đang xử lý (IN_PROGRESS), hoặc đã giảm thiểu (MITIGATED) sau khi triển khai và test lại. Không gắn “đã đóng” chỉ vì ticket được chuyển cột.

### Mẫu risk register

| ID | Đe dọa | Evidence/giới hạn | Rủi ro | Owner | Biện pháp và tiêu chí đóng |
|---|---|---|---|---|---|
| TM-01 | User A đọc object thuộc tenant B | API test DENY ở REST, chưa thử export worker | INCONCLUSIVE, tiềm ẩn tác động cao | Billing | Test worker và xác minh không tạo file |
| TM-02 | Member tự gán tenant admin | Code kiểm role target; test grant không đổi | BLOCKED cho endpoint đã test | IAM | Duy trì test hồi quy và audit |
| TM-03 | PDP lỗi làm API mặc định ALLOW | Test lỗi hạ tầng cho thấy API trả dữ liệu | CONFIRMED, ưu tiên cao | Platform | Sửa fail policy, kiểm API/worker và side effect |
| TM-04 | JWT cũ còn scope sau revoke | Chưa có mốc hiệu lực được định nghĩa | HYPOTHESIS | Identity | Thống nhất hợp đồng revoke, test token cũ nhiều replica |

Các dòng là **tình huống minh họa**, không phản ánh hệ thống thật. Nếu thiếu bằng chứng quan trọng, cần nói rõ “chưa kiểm chứng” thay vì ghi PASS.

## 9. Bước 6: Biến review thành kiểm thử cụ thể

Kết quả review phải đưa ra những assertion quan sát được. Một bộ kiểm thử authorization nên có cả **người không được phép** và **người được phép** để tránh sửa lỗi bằng cách từ chối toàn bộ.

| Mã | Scenario | Kỳ vọng ở PEP và dữ liệu |
|---|---|---|
| TR-01 | User tenant A đọc invoice tenant A có quyền | ALLOW, nhận đúng dữ liệu |
| TR-02 | Cùng user đọc invoice tenant B | DENY/404; không trả dữ liệu B |
| TR-03 | Viewer gọi action `invoice.export` | DENY; không tạo file export |
| TR-04 | Admin A cố thay role user tenant B | DENY; membership B giữ nguyên |
| TR-05 | Project member tự gán `tenant_admin` | DENY; không tồn tại grant mới |
| TR-06 | Client giả `department=finance` trong request | Quyết định dựa trên thuộc tính server, không tăng quyền |
| TR-07 | User được share doc A, không share doc B | ALLOW cho A, DENY cho B |
| TR-08 | Access token còn hạn sau revoke session theo hợp đồng | Không còn được chấp nhận sau mốc hiệu lực |
| TR-09 | Cache nóng `ALLOW`, role/ACL bị thu hồi | Mọi replica DENY đúng hạn |
| TR-10 | Export job chờ queue, user bị gỡ quyền trước khi worker chạy | Worker kiểm tra lại đúng hợp đồng; không tạo file trái phép |
| TR-11 | PDP/PIP timeout hoặc missing attribute | Không tự ALLOW; hành vi theo fail policy đã định nghĩa |
| TR-12 | Endpoint trả 403 sau khi đã ghi DB | FAIL; không được có side effect khi bị từ chối |
| TR-13 | Policy v2 siết quyền, một replica vẫn dùng v1 | Phát hiện revision cũ và không ALLOW quá giới hạn hiệu lực |
| TR-14 | Admin hợp lệ cấp role trong cùng tenant với phê duyệt | ALLOW; lưu actor, scope, approval, change ID |

Ví dụ mã **minh họa** bằng TypeScript/Vitest. Các hàm `fixture`, `api` và `db` là adapter của hệ thống kiểm thử, chưa phải thư viện có sẵn:

```ts
import { expect, it } from "vitest";

it("không xuất hóa đơn xuyên tenant qua job", async () => {
  const { viewerA, invoiceB } = await fixture.crossTenantScenario();

  const response = await api.requestInvoiceExport({
    actor: viewerA,
    invoiceId: invoiceB.id
  });

  // API có thể dùng 404 để che sự tồn tại của invoice.
  expect([403, 404]).toContain(response.status);

  // Khẳng định side effect không diễn ra, kể cả sau khi worker xử lý.
  await fixture.drainExportQueue();
  expect(await db.exportArtifactForRequest(response.requestId)).toBeNull();
  expect(await db.exportJobForRequest(response.requestId)).toBeNull();
});

it("người có quyền vẫn xuất hóa đơn thuộc tenant mình", async () => {
  const { exporterA, invoiceA } = await fixture.sameTenantExporter();
  const response = await api.requestInvoiceExport({
    actor: exporterA,
    invoiceId: invoiceA.id
  });

  expect(response.status).toBe(202);
  await fixture.drainExportQueue();
  expect(await db.exportArtifactForRequest(response.requestId)).not.toBeNull();
});
```

Fixture phải đặt đúng role, tenant, ACL, trạng thái invoice và dữ liệu job; nếu quyền export còn phụ thuộc ABAC, ca đối chứng phải thỏa điều kiện đó. Số status hoặc hành vi bất đồng bộ cần khớp hợp đồng API thực tế; đoạn mã chỉ nhằm minh họa **cách chuyển threat thành assertion**.

### Đánh giá bằng chứng kiểm thử

Với mỗi threat đã review, thu thập tối thiểu:

- `test_id`, phiên bản API/policy, trạng thái role/grant/ACL và tenant của actor/resource.
- Đường thực thi: endpoint, worker, queue, gateway hoặc service nội bộ.
- Quyết định kỳ vọng và kết quả HTTP, nội dung trả về, `request_id`, log PEP/PDP.
- Bằng chứng tác dụng phụ: record, role grant, file export, job được tạo hoặc không được tạo.
- Thời điểm thay đổi quyền và mốc hiệu lực, nhất là kiểm thử token/cache cũ.
- Các giới hạn: instance chưa được test, thiếu log, trường hợp không thể mô phỏng.

Nếu chỉ test giao diện đã ẩn nút hoặc response nhận 403 mà không kiểm DB/worker, **chưa chứng minh** không có đường leo thang khác hoặc side effect chạy trước kiểm tra.

## 10. Buổi threat model review nên diễn ra thế nào?

Review có chất lượng cần cả người hiểu **nghiệp vụ** và người biết **đường thực thi**. Thành phần có thể gồm owner hệ thống, người triển khai API/worker, người phụ trách IAM/policy, security reviewer và owner dữ liệu/tenant khi liên quan. Không nhất thiết phải có nhiều cuộc họp; một hồ sơ review bất đồng bộ vẫn phù hợp nếu người có trách nhiệm có thể phản biện và phê duyệt.

### Trước buổi review

Chuẩn bị phiên bản kiến trúc, sơ đồ luồng dữ liệu, danh mục principal/action/resource, policy đang có hiệu lực, các control và bằng chứng test gần nhất. Xác định phạm vi cụ thể: service nào, tenant nào, hành động nhạy cảm nào, phiên bản nào. Các phần chưa có dữ liệu được ghi thành câu hỏi mở.

### Trong review

Đi theo **từng đường dữ liệu quan trọng**, hỏi những câu có thể kiểm chứng:

1. **Ai** khởi tạo request và danh tính đó được xác minh thế nào?
2. **Hành động** nào được thực hiện, kể cả thay đổi role/ACL/owner và job chạy sau?
3. **Tài nguyên** được lấy từ đâu? Tenant, owner, status do server xác minh hay client khai?
4. **Ngữ cảnh** và thuộc tính quyền nào còn có hiệu lực, có token/cache cũ không?
5. **Ai** ra quyết định, **ở đâu** thực thi, có đường nào không qua PEP?
6. Nếu policy lỗi, worker chạy muộn hoặc event revoke bị mất, hệ thống sẽ làm gì?
7. **Bằng chứng nào** chứng minh câu trả lời? Code, config, test, audit hay mới là giả định?

Ưu tiên thảo luận các đường có tác động lớn thay vì cố ghi mọi khả năng lý thuyết. Với mỗi câu hỏi chưa có lời giải, tạo finding/verification task có owner và hạn phù hợp.

### Sau review

Ghi quyết định với **phiên bản mô hình** và liên kết tới bản kiến trúc hoặc chính sách được đánh giá. Không tuyên bố “an toàn toàn hệ thống” nếu chỉ xét một endpoint. Kết luận của review nên bao gồm **phạm vi đã bao phủ**, **các giả định/giới hạn**, **phát hiện**, **quyết định xử lý rủi ro** và **điều kiện review lại**.

Một mẫu báo cáo gọn:

```yaml
review_id: AUTH-TMR-2026-011
system: billing-saas
model_revision: "arch-17"
scope:
  services: [billing-api, export-worker]
  actions: [invoice.read, invoice.export, tenant.role.assign]
  tenants: [tenant-a, tenant-b]
assumptions:
  - "Resource tenant is read by the server from the invoice store"
  - "Workers re-check initiator permissions before export"
open_evidence:
  - "No fault-injection result yet for PDP timeout in worker"
findings:
  - id: TM-01
    status: INCONCLUSIVE
    owner: billing-team
    next_action: "Verify cross-tenant export path and side effects"
review_decision: "Conditional acceptance pending TM-01 verification"
next_review_trigger: "Change to export worker, grant policy, or tenant boundary"
```

Đây là **ví dụ format ghi chép**, không phải mẫu chính thức phải tuân theo. Cụm “conditional acceptance” chỉ phù hợp nếu có người có thẩm quyền đồng ý điều kiện và có hành động theo dõi; đối với rủi ro không chấp nhận được, cần chặn release theo quy trình của tổ chức.

## 11. Những sai lầm thường gặp khi review

| Sai lầm | Hệ quả | Cách sửa |
|---|---|---|
| Chỉ kiểm sơ đồ gateway và API | Bỏ qua worker, job, export và đường service nội bộ | Rà soát mọi đường truy cập tài nguyên nhạy cảm |
| Nhầm authentication với authorization | Token hợp lệ được xem như có mọi quyền | Kiểm subject/action/resource/context trên server |
| Chỉ xét role name | Không thấy quyền trực tiếp, ACL, ABAC, tenant và kế thừa | Mở rộng entitlement theo phạm vi và thời gian |
| Chỉ xét quyền ở thời điểm hiện tại | Không phát hiện token/cache stale hoặc quyền sau revoke | Định nghĩa mốc hiệu lực, test thay đổi quyền |
| Xem mọi threat là lỗi đã xác nhận | Tạo báo cáo sai và ưu tiên không hợp lý | Tách hypothesis, confirmed, blocked, inconclusive |
| Ghi “có middleware” là đã an toàn | Thiếu bằng chứng kiểm tra thực tế | So decision, HTTP response và side effect |
| Bỏ qua chuyện người duyệt và owner | Quyền tự cấp hoặc tự phê duyệt không được phát hiện | Rà soát separation of duties và phê duyệt |
| Dùng phát hiện không có owner/tiêu chí đóng | Rủi ro tồn đọng, không chứng minh được sửa lỗi | Gắn hành động, deadline, test và xác nhận độc lập |
| Review xong không cập nhật khi kiến trúc đổi | Sơ đồ cũ không còn phản ánh runtime | Theo dõi trigger và phiên bản mô hình |

## 12. Bài tập tình huống: rà soát luồng xuất dữ liệu đa tenant

Một SaaS có hai tenant `alpha` và `beta`. User của `alpha` có role `invoice.viewer`, không có quyền export. Admin có thể cấp `invoice.exporter` trong tenant mình. API nhận invoice ID, kiểm bearer token và dùng PDP để xác minh role. Nếu role cho phép, API xếp job vào queue; worker dùng service account đọc invoice từ DB và lưu CSV vào object storage. URL tải được trả về sau khi job hoàn thành.

Mô hình đe dọa hiện tại ghi: “JWT đã xác thực user; PDP có RBAC; worker đáng tin, vậy luồng export an toàn.” Chưa có mô tả về tenant của resource, quyền của người khởi tạo tại worker, ACL/object, policy lúc revoke hoặc bằng chứng về side effect.

**Yêu cầu:**

1. Nêu ít nhất **bốn giả định** trong mô hình chưa được chứng minh.
2. Chỉ ra **ba ranh giới tin cậy** và một abuse case theo `subject-action-resource-context`.
3. Đề xuất **bốn kiểm thử** (gồm ít nhất một ca ALLOW hợp lệ) và bằng chứng cần lưu.
4. Với tình huống worker còn ALLOW từ cache sau khi quyền export bị thu hồi, đánh giá trạng thái finding và tiêu chí khắc phục.

**Gợi ý đáp án:**

- JWT hợp lệ không chứng minh role hiện hành; PDP chỉ kiểm role có thể thiếu tenant/resource; API enqueue không chứng minh worker sẽ kiểm quyền người khởi tạo; service account có thể đọc mọi tenant; URL tải có thể bị lộ hoặc không giới hạn người nhận; side effect có thể xảy ra trước khi từ chối.
- Các ranh giới: client/API; API/PDP và nguồn thuộc tính; API/queue/worker; worker/storage; tenant alpha/beta. Abuse case: viewer tenant `alpha` gửi `invoice.export` trên invoice `beta`; cả API và worker phải chặn theo tenant/resource có thẩm quyền.
- Test: viewer không có exporter → DENY và không job/file; exporter alpha trên invoice beta → DENY và không file; exporter alpha trên invoice alpha được duyệt → ALLOW và tải đúng file; revoke exporter sau enqueue nhưng trước worker chạy → worker áp dụng quyền theo hợp đồng. Lưu revision policy, mốc revoke, request ID, log decision, job/file result và coverage theo replica.
- Nếu chưa có bằng chứng ALLOW sau revoke, đánh dấu HYPOTHESIS hoặc INCONCLUSIVE, xác minh mốc hiệu lực. Nếu test chứng minh worker tạo CSV trái phép sau mốc hiệu lực, ghi CONFIRMED và xử lý theo tác động. Chỉ chuyển sang MITIGATED khi sửa đã triển khai, kiểm thử token/cache cũ trên đường worker thực tế cho kết quả từ chối đúng hạn và không có artifact trái phép.

## 13. Checklist hoàn thành threat model review

1. Phạm vi, phiên bản kiến trúc, tài sản, principal, action, resource và context đã rõ.
2. Mọi đường truy cập nhạy cảm (API, worker, job, export, admin, internal service) đã được xem xét.
3. Các ranh giới tin cậy và nguồn có thẩm quyền cho user, role, tenant, ACL và resource được ghi rõ.
4. STRIDE/abuse case bao gồm IDOR/BOLA, tăng đặc quyền, truy cập xuyên tenant, quyền trực tiếp, ABAC và service làm thay.
5. Control được đặt đúng PEP và có bằng chứng, kể cả response và side effect.
6. Token/session, cache, policy version, revoke, lỗi hạ tầng và request chạy kéo dài có hành vi được định nghĩa.
7. Mọi phát hiện có trạng thái chứng cứ, tác động, owner, hướng xử lý, ưu tiên và tiêu chí test lại.
8. Rủi ro còn lại được người có thẩm quyền xem xét; kết luận nêu rõ giới hạn và trigger review tiếp theo.

**Ghi nhớ:** Review mô hình đe dọa là kiểm tra có phương pháp xem **hệ thống đã được hiểu đúng chưa, đường lạm dụng nào có thể xảy ra và biện pháp nào thực sự chặn chúng**. Đối với authorization, cần chứng minh quyết định tại server đúng theo chủ thể, hành động, tài nguyên và ngữ cảnh, đồng thời giữ ranh giới quyền theo object và tenant trong toàn bộ luồng xử lý.

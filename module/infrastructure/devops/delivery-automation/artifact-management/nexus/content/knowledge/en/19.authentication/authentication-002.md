# Tạo tài khoản cục bộ và quản lý vòng đời người sử dụng

> **Chương:** Xác thực
> **Học phần:** DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS
> **Phạm vi:** Quản trị user local trong Sonatype Nexus Repository: bootstrap, tạo tài khoản, role/privilege, thay đổi trạng thái, chuyển nhóm, offboarding và kiểm toán quyền.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:
1. Phân biệt user local với danh tính LDAP/SSO hoặc identity provider khác.
2. Tạo tài khoản local và cấp quyền tối thiểu.
3. Thiết kế role/privilege cho developer, CI, publisher và administrator.
4. Quản lý account từ yêu cầu cấp quyền đến thay đổi, tạm khóa, thu hồi và xóa.
5. Xử lý chuyển nhóm, token bị lộ, account không hoạt động và nghỉ việc.
6. Kiểm tra quyền hiệu lực tại repository/group bằng identity thực tế.
7. Lập quy trình audit định kỳ và lưu bằng chứng thay đổi.

**Nguyên tắc:** Mỗi tài khoản phải có chủ sở hữu, mục đích, phạm vi quyền và thời hạn xem xét. Account không rõ owner hoặc có quyền rộng hơn công việc cần làm sẽ làm tăng rủi ro chuỗi cung ứng artifact.

## 2. User local trong Nexus là gì?

User local là danh tính được tạo và lưu trong chính Nexus Repository. Nexus kiểm tra credential của user và áp dụng role/privilege khi user truy cập UI, repository hoặc API.

| Thành phần | Vai trò | Ví dụ |
| --- | --- | --- |
| **User** | Danh tính đăng nhập | dev-an, ci-publisher |
| **Credential** | Bí mật xác thực | Password hoặc credential/token được hỗ trợ |
| **Role** | Tập hợp privilege | role-maven-team-read |
| **Privilege** | Quyền trên hành động/tài nguyên | Browse, read, add, edit, delete |
| **Repository** | Nơi lưu/proxy artifact | maven-releases, npm-internal |
| **Realm** | Cơ chế xác thực danh tính | Local, LDAP hoặc realm khác |

Đăng nhập thành công chưa có nghĩa user được phép đọc hoặc publish. **Authentication** trả lời “bạn là ai”; **authorization** quyết định “bạn được làm gì”.

### 2.1. Local user và external identity

| Loại | Nơi quản lý chính | Khi dùng |
| --- | --- | --- |
| Nexus local user | Nexus Repository | Break-glass admin, service account nội bộ nhỏ, lab hoặc môi trường cô lập |
| LDAP/Active Directory | Directory service | Nhân sự doanh nghiệp được quản lý tập trung |
| SSO/SAML/OIDC hoặc proxy identity | Identity provider và cấu hình tích hợp | Đăng nhập tập trung, MFA và chính sách truy cập tổ chức |

Không mặc định mọi Nexus edition/version hỗ trợ cùng giao thức SSO hoặc cách cấu hình realm. Bài này thao tác vòng đời **user local**. Với user do LDAP/SSO cấp, disable/delete thường phải thực hiện tại identity provider hoặc directory owner.

### 2.2. Khi nào nên tạo user local?

- Account khẩn cấp được kiểm soát chặt để phục hồi khi identity provider gián đoạn, nếu policy cho phép.
- Service identity cho pipeline khi chưa có workload identity/token ngắn hạn phù hợp.
- User lab để học mô hình user/role/privilege.
- Nhà thầu hoặc môi trường cô lập khi không thể tích hợp directory, với owner và ngày hết hạn rõ ràng.

Không tạo user local tùy tiện cho từng pipeline nếu tổ chức đã có secret manager/workload identity phù hợp.

## 3. Bootstrap quản trị và bảo vệ tài khoản đầu tiên

Khi triển khai Nexus mới, quá trình bootstrap tạo hoặc yêu cầu thiết lập tài khoản quản trị ban đầu tùy phiên bản/phương thức cài đặt. Credential đầu tiên có thể được sinh trong quá trình triển khai hoặc lưu ở vị trí bootstrap do sản phẩm chỉ định.

Quy trình bootstrap an toàn:

1. Xác nhận đúng instance, hostname, phiên bản và người chịu trách nhiệm.
2. Lấy credential ban đầu qua kênh được phê duyệt; không gửi password qua chat/ticket.
3. Đăng nhập qua HTTPS và xác nhận đúng instance.
4. Đổi credential bootstrap theo hướng dẫn phiên bản.
5. Tạo hoặc xác nhận một admin identity dự phòng có owner.
6. Cấu hình MFA/SSO nếu tính năng và policy hỗ trợ.
7. Bảo quản break-glass credential trong vault có kiểm soát.
8. Kiểm tra audit log, backup cấu hình và quy trình khôi phục.

Không để admin credential trong Docker image, pipeline variables dùng chung, script bootstrap đã commit hoặc file cấu hình không mã hóa. Không xóa file bootstrap theo suy đoán; làm theo hướng dẫn chính thức của phương thức cài đặt.

### 3.1. Break-glass account

Break-glass account phục hồi quyền quản trị khi identity provider bên ngoài không sẵn sàng. Nếu tổ chức sử dụng:

- Giới hạn số account và người được phép lấy credential.
- Dùng password mạnh, lưu trong vault và luân chuyển theo policy.
- Cảnh báo khi login hoặc thay đổi quyền.
- Chỉ dùng cho sự cố có ticket/incident record.
- Sau khi sử dụng, kiểm tra audit trail và đổi credential nếu cần.
- Định kỳ thử quy trình phục hồi trong môi trường phù hợp.

Không tạo nhiều admin local không có owner chỉ để dự phòng.

## 4. Chuẩn bị trước khi tạo tài khoản

Yêu cầu account cần cho biết ai cần truy cập, repository nào và làm hành động gì.

| Trường | Nội dung |
| --- | --- |
| Người/đơn vị yêu cầu | Nhân sự hoặc service owner |
| Username | Theo quy ước định danh |
| Account type | Human hoặc service identity |
| Mục đích | Đọc dependency, publish release, quản trị |
| Repository scope | Repository/group cụ thể |
| Actions | Browse/read/add/edit/delete hoặc hành động được duyệt |
| Role | Role hiện có hoặc role mới đã review |
| Owner | Người/team chịu trách nhiệm |
| Expiry/review date | Ngày hết hạn hoặc kỳ rà soát |
| Approval | Manager/repository owner/security tùy quyền |

Trước khi tạo user, kiểm tra account trùng tên, role có sẵn và quyền đã được gán từ group/external mapping. Không tạo role mới nếu role hiện tại đáp ứng đủ nhu cầu.

### 4.1. Quy ước username

Username nên duy nhất, truy nguyên được owner, phân biệt human/service identity, không chứa password/token và không được tái sử dụng của nhân viên đã rời tổ chức.

Ví dụ:

```text
human: an.nguyen
service: svc-ci-maven-publisher
service: svc-release-readonly
```

Đây là quy ước minh họa; dùng chính sách định danh của tổ chức.

## 5. Tạo user local qua giao diện Nexus

Đường dẫn và nhãn UI thay đổi giữa các phiên bản. Với giao diện Classic phổ biến, thao tác thường ở khu vực **Security → Users** hoặc mục quản trị tương đương.

Quy trình tổng quát:

1. Đăng nhập bằng admin identity được phê duyệt.
2. Mở phần quản lý Security/Users.
3. Chọn tạo user mới.
4. Nhập username duy nhất, tên hiển thị và email công việc nếu policy yêu cầu.
5. Đặt trạng thái account phù hợp, thường là active sau khi phê duyệt.
6. Đặt password/credential theo chính sách; không dùng password mẫu trong tài liệu.
7. Gán role đã review, bắt đầu bằng quyền tối thiểu.
8. Lưu user.
9. Đăng xuất admin và thử đăng nhập bằng account mới.
10. Kiểm tra thao tác được phép và thao tác phải bị từ chối.

Tên field/màn hình có thể khác theo Nexus release. Nếu UI khác, dùng tài liệu của đúng phiên bản; không sửa database để tạo user.

### 5.1. Kiểm tra sau khi tạo

Account chỉ sẵn sàng khi:
- Login thành công qua endpoint HTTPS dự định sử dụng.
- User thấy đúng repository/group cần thiết.
- User thực hiện được thao tác đã phê duyệt.
- User không đọc repository ngoài phạm vi.
- User không publish/delete nếu chỉ cần read.
- Audit log ghi nhận hành động quản trị phù hợp.

Test bằng account vừa tạo, không suy luận quyền hiệu lực chỉ từ tên role.

## 6. Role và privilege: cấp quyền theo công việc

Nexus dùng role và privilege để kiểm soát repository operations. Role thường tập hợp nhiều privilege; user có thể được gán một hoặc nhiều role. Privilege áp dụng theo format, repository, content selector hoặc hành động quản trị tùy tính năng/version.

### 6.1. Phân biệt quyền đọc và ghi

| Hành động | Ý nghĩa tổng quát | Ví dụ nhu cầu |
| --- | --- | --- |
| Browse | Liệt kê/navigate nội dung repository | Developer tìm package |
| Read | Tải/xem artifact | CI resolve dependency |
| Add/Create | Đưa package mới vào repository | Publisher phát hành |
| Edit | Thay đổi component/metadata khi được hỗ trợ | Workflow quản lý artifact |
| Delete | Xóa component/repository content | Chỉ owner được ủy quyền |
| Admin/configure | Thay repository, role, privilege hoặc cấu hình instance | Nexus administrator |

Tên privilege chính xác và hành vi tùy format/version. Kiểm tra privilege hiện có trên instance, không tự đặt tên từ bảng khái quát.

### 6.2. Ma trận role tham khảo

| Role | Repository scope | Quyền khởi đầu | Quyền loại trừ nếu không cần |
| --- | --- | --- | --- |
| Developer read | Group/proxy của team | Browse + Read | Add/Edit/Delete/Admin |
| CI dependency reader | Group read-only | Browse + Read | Publish/Delete/Admin |
| CI publisher Maven | Maven hosted cụ thể | Add/Edit và quyền cần cho workflow | Delete/Admin/repository configuration |
| CI publisher npm | npm hosted cụ thể | Publish privileges cần thiết | Quản trị proxy/group/user |
| Container publisher | Docker hosted cụ thể | Push theo policy | Delete/Admin/role management |
| Auditor | Metadata/audit được cấp | Read/browse/audit view nếu hỗ trợ | Publish/Delete/Admin |
| Repository admin | Repository/role được giao | Privilege quản trị theo phạm vi | Toàn instance nếu không cần |
| Instance admin | Toàn instance | Admin duties | Chỉ một số ít người |

Role mẫu phải điều chỉnh theo format và mô hình vận hành. Maven deploy, npm publish và Docker push không nhất thiết dùng cùng privilege.

### 6.3. Quyền hiệu lực là tổng hợp

Khi user có nhiều role, quyền hiệu lực có thể là tập hợp các privilege được cấp qua role. Role hạn chế không tự triệt tiêu quyền rộng đã được cấp từ role khác. Vì vậy:

1. Kiểm tra toàn bộ role gán trực tiếp và role lồng nhau.
2. Kiểm tra privilege trên repository/group cụ thể.
3. Kiểm tra content selector hoặc external group mapping nếu dùng.
4. Xác minh bằng request thực tế của account đó.

Không chỉ nhìn role gần nhất rồi kết luận user bị hạn chế.

### 6.4. Ví dụ least privilege

Developer chỉ cần tải dependency từ Maven group:

```text
User: dev-an
Role: role-maven-team-a-read
Scope: maven-public-team-a
Allowed: browse, read
Not granted: add, edit, delete, admin
```

CI publisher chỉ phát hành npm package vào hosted:

```text
User: svc-ci-npm-publisher
Role: role-npm-internal-publish
Scope: npm-internal
Allowed: publish privileges needed by workflow
Not granted: proxy/group configuration, user administration
```

Các ví dụ mô tả ý định; mapping privilege chính xác cần theo version/format.

## 7. Tạo role riêng

Trước khi tạo role, lập ma trận quyền theo repository và hành động:

1. Kiểm tra role hiện có có thể tái sử dụng.
2. Xác định repository scope và format.
3. Chọn privilege nhỏ nhất đủ thực hiện công việc.
4. Dùng content selector nếu cần và phiên bản hỗ trợ.
5. Đặt tên role theo quy ước có owner/scope.
6. Ghi purpose, approver và kỳ review.
7. Gán role cho user/service identity.
8. Kiểm thử positive và negative cases.

Không cấp delete/admin theo thói quen. Quyền xóa có thể ảnh hưởng release, build reproducibility và rollback.

### 7.1. Kiểm thử quyền

| Test | Kết quả mong muốn với read-only user |
| --- | --- |
| Browse repository được cấp | Allowed |
| Download artifact được cấp | Allowed |
| Download repository ngoài scope | Denied |
| Upload package | Denied |
| Delete component | Denied |
| Tạo user/role | Denied |
| Sửa remote URL/member order | Denied |

Thực hiện trong lab hoặc với package test an toàn; lưu request/status, user và thời điểm.

## 8. Thay đổi thông tin tài khoản

Vòng đời không dừng ở lúc tạo. Khi user đổi tên hiển thị, email, team hoặc trách nhiệm, thông tin trong Nexus cần đồng bộ với nguồn quản lý chính.

### 8.1. Cập nhật profile

Profile có thể gồm tên hiển thị, email và thuộc tính Nexus version hiện tại hỗ trợ. Quy trình:

1. Xác minh yêu cầu từ owner/HR/manager phù hợp.
2. Kiểm tra username và nguồn danh tính.
3. Chỉnh thuộc tính qua UI/API chính thức.
4. Không đổi quyền nếu request chỉ cập nhật profile.
5. Kiểm tra audit trail nếu tính năng có.

Username thường được tham chiếu trong audit log và automation. Không đổi username hoặc tái sử dụng account nếu chưa đánh giá tác động tới log, script, token và ownership.

### 8.2. Đổi password và credential

User tự thay password theo cơ chế được cấu hình; admin reset credential chỉ theo quy trình hỗ trợ. Với service account:

- Lưu secret trong secret manager, không lưu trong source.
- Đặt rotation theo risk/policy và khả năng hệ thống.
- Cập nhật secret trong CI/CD trước khi revoke credential cũ nếu có thể overlap an toàn.
- Kiểm thử pipeline bằng credential mới.
- Thu hồi credential cũ và tìm các nơi còn tham chiếu.
- Không ghi password/token vào audit note, issue hoặc command output.

Không phải mọi Nexus version/edition có cùng API token/PAT feature. Không suy luận cơ chế token từ UI của bản khác.

### 8.3. Credential bị nghi lộ

Xử lý như incident:

1. Xác định account, credential type, repository scope và thời điểm nghi lộ.
2. Tạm khóa account hoặc revoke credential theo khả năng phiên bản.
3. Tìm log login, upload, download, delete và thay đổi quyền.
4. Xác định artifact/tag/version có thể bị truy cập hoặc thay đổi.
5. Rotate secret và cập nhật consumer hợp lệ.
6. Dùng digest/release record xác minh artifact phát hành.
7. Ghi timeline, quyết định và biện pháp khắc phục.

Không chỉ đổi password rồi đóng incident nếu chưa điều tra artifact có bị thay đổi không.

## 9. Vòng đời user: từ cấp mới đến thu hồi

| Giai đoạn | Sự kiện | Hành động | Bằng chứng |
| --- | --- | --- | --- |
| Requested | Có yêu cầu | Chưa cấp quyền trước approval | Ticket/purpose |
| Provisioned | Tạo local account | Tạo user, role tối thiểu, credential an toàn | User, role, approver |
| Active | Bắt đầu sử dụng | Theo dõi hoạt động và review quyền | Audit/last-use nếu có |
| Changed | Chuyển team/nhiệm vụ | Thu role cũ, thêm role mới đã duyệt | Before/after role diff |
| Suspended | Tạm dừng truy cập | Disable hoặc revoke credential | Incident/HR ticket |
| Offboarded | Nghỉ việc/kết thúc hợp đồng | Disable, revoke secrets, kiểm tra token/session | Completion record |
| Deleted | Hết thời hạn giữ | Xóa khi được phép, giữ evidence cần thiết | Approval/retention record |

Disable thường an toàn hơn delete tức thời vì giữ tham chiếu audit và cho phép điều tra. Xác minh hành vi retention/audit của bản cài trước khi xóa.

### 9.1. Tạo mới

Yêu cầu cần owner, account type, repository scope, actions, role, expiry/review date và approver. Provisioning chỉ hoàn tất sau khi test login và positive/negative authorization.

### 9.2. Chuyển nhóm hoặc đổi công việc

Khi nhân viên chuyển từ team A sang team B:

1. Liệt kê role trực tiếp và quyền kế thừa.
2. Xác nhận repository cũ không còn cần thiết.
3. Thu role cũ trước hoặc đồng thời cấp role mới theo continuity plan.
4. Kiểm tra pipeline/service identity có ownership riêng.
5. Test quyền mới bằng account đó.
6. Lưu role diff trước/sau và approver.

Đừng chỉ thêm role mới mà để lại quyền team cũ.

### 9.3. Tạm khóa account

Tạm khóa khi nhân sự nghỉ dài hạn, account có dấu hiệu bị xâm phạm, hợp đồng tạm dừng hoặc có yêu cầu điều tra. Xác minh:

- Account local hay external identity.
- Disable có chặn login mới không.
- Session hiện tại có bị thu hồi không.
- Token/API credential có cần revoke riêng không.
- CI/CD job nào phụ thuộc account service.
- Có cần giữ account để bảo toàn audit trail không.

Disable login không nhất thiết tự thu hồi mọi token/session trong mọi cấu hình. Kiểm tra từng credential type.

### 9.4. Offboarding

1. Nhận sự kiện từ nguồn có thẩm quyền và xác nhận thời điểm hiệu lực.
2. Disable user local hoặc yêu cầu directory owner thu hồi external identity.
3. Revoke/rotate token và credential đã cấp riêng.
4. Thu role/group mapping và privilege còn hiệu lực.
5. Tìm owner của repository, blob, pipeline và service secrets liên quan.
6. Chuyển ownership sang team/service identity phù hợp.
7. Kiểm tra session/credential cache theo cách phiên bản hỗ trợ.
8. Audit hoạt động gần đây nếu có lý do hoặc theo policy.
9. Ghi kết quả và giữ evidence theo retention.

Không chuyển password account người đã nghỉ cho người thay thế. Tạo account/service identity mới có owner riêng.

## 10. Human account và service account

Service identity cần owner là team, mô tả workload, scope, expiry/review và quy trình rotation; không nên vận hành như user nhân viên.

| Thuộc tính | Human user | Service identity |
| --- | --- | --- |
| Owner | Cá nhân và manager | Team/service owner |
| Mục đích | Tương tác UI/CLI | Pipeline/automation/integration |
| Credential | Theo policy identity | Secret manager/token/workload auth được hỗ trợ |
| Quyền | Theo công việc cá nhân | Chỉ repository/action của workload |
| Rotation | Theo policy identity | Theo vòng đời workload/secret |
| Offboarding | Khi chuyển việc/nghỉ | Khi service/job thay thế hoặc ngừng |
| Review | Manager/resource owner | Service owner + repository owner |

### 10.1. Một identity cho mỗi workload

Tránh dùng một account publisher cho mọi pipeline. Nếu account bị lộ, blast radius gồm tất cả repository credential đó truy cập. Nên phân biệt theo workload/trust boundary, ví dụ Maven release publisher team payments, npm publisher design system, Docker publisher platform và read-only dependency resolver.

Account riêng làm tăng số identity cần quản lý; giảm gánh nặng bằng provisioning tự động, naming convention, owner metadata và review định kỳ.

### 10.2. Không dùng account cá nhân trong CI

Password cá nhân tạo phụ thuộc vào lịch sử nhân sự, nghỉ phép và rotation. Khi người dùng offboard, pipeline có thể dừng hoặc credential bị giữ lại. Dùng service identity có owner là team và tài liệu phục hồi.

## 11. Rà soát định kỳ và kiểm soát số lượng account

Rà soát các trường hợp:

- User active nhưng không có owner/purpose.
- Account không có hoạt động hợp lý hoặc không còn dùng.
- User có nhiều role chồng lấn.
- Service identity được gắn quyền admin.
- Publisher có quyền delete hoặc cấu hình repository không cần thiết.
- User chuyển team nhưng role cũ còn.
- Credential hết hạn/đã rotate nhưng bản cũ còn được chấp nhận.
- Admin account không đáp ứng MFA/break-glass policy nếu tính năng hỗ trợ.

### 11.1. Chu kỳ review tham khảo

| Loại account | Chu kỳ tham khảo | Reviewer |
| --- | --- | --- |
| Instance admin | Hàng quý và sau thay đổi nhân sự trọng yếu | Platform/security owner |
| Repository admin | Hàng quý | Repository owner |
| Human developer | Mỗi 6 tháng hoặc khi đổi team | Manager/team owner |
| CI publisher | Hàng quý và sau thay đổi pipeline | Service owner + repository owner |
| Temporary/contractor | Theo expiry, review ngắn hơn | Sponsor/manager |

Đây là gợi ý quản trị, không phải mặc định Nexus. Điều chỉnh theo risk/compliance.

### 11.2. Bằng chứng review

Ghi ngày/người review, danh sách username/service identity và owner, role/privilege hiện tại, repository scope/purpose, quyết định giữ/giảm quyền/disable/delete, approver/change record và kết quả test sau thay đổi. Không đính kèm plaintext password/token.

## 12. Tự động hóa quản lý user qua API

Nexus có REST API nhưng path, schema và quyền thay đổi theo phiên bản. Dùng API khi xác định đúng tài liệu REST của bản cài.

Nguyên tắc:
- Đọc REST API docs được phục vụ cho đúng instance/version.
- Dùng service identity riêng, giới hạn quyền.
- Không hard-code admin password trong script/source.
- Không giả định endpoint API một version dùng được ở mọi version.
- Idempotent: kiểm tra user/role trước khi tạo/sửa.
- Log username, role diff, actor, timestamp và kết quả; không log credential.
- Có dry-run/report trước khi áp dụng hàng loạt.

Request dưới đây chỉ minh họa cấu trúc HTTP, không phải API contract cho mọi version:

```http
GET /service/rest/v1/security/users
Authorization: <credential lấy từ secret manager>
```

Trước khi dùng, xác định authentication scheme và endpoint trong REST docs của instance. Không dùng bearer syntax nếu instance không cung cấp cơ chế đó.

### 12.1. Workflow provisioning

```text
Input: username, account type, owner, roles, expiry
1. Validate requester approval
2. Check whether user already exists
3. Validate role names and repository scope
4. Create/update user via supported API
5. Assign approved roles
6. Read user/role back
7. Run authorization smoke tests
8. Write audit record without secrets
```

### 12.2. Workflow offboarding

1. Nhận event/ticket đã xác minh.
2. Resolve đúng local user hoặc external identity owner.
3. Disable user hoặc yêu cầu identity provider revoke.
4. Revoke/rotate token theo credential type.
5. Remove role assignments theo policy.
6. Kiểm tra service/pipeline ownership bị ảnh hưởng.
7. Read back trạng thái và thử login bằng test phù hợp.
8. Lưu báo cáo không chứa credential.

Tác vụ hàng loạt nên có allowlist, approval và log. Tránh lệnh xóa user diện rộng không có dry-run.

## 13. Audit và phát hiện thay đổi bất thường

Audit trail giúp xác định ai tạo user, thay role, đổi trạng thái hoặc sử dụng account truy cập repository. Mức chi tiết phụ thuộc phiên bản/logging configuration và hệ thống tích hợp.

| Sự kiện | Vì sao theo dõi |
| --- | --- |
| Tạo user/admin | Phát hiện identity không được phê duyệt |
| Thay role/privilege | Có thể mở rộng read/write/delete |
| Disable/enable user | Phát hiện khóa/mở khóa ngoài quy trình |
| Login thất bại bất thường | Credential stuffing hoặc cấu hình sai |
| Admin login bất thường | Cảnh báo truy cập quản trị |
| Publish/delete artifact | Liên hệ actor với thay đổi repository |
| Thay LDAP/realm config | Có thể đổi nguồn xác thực |
| Tạo/rotate/revoke token | Theo dõi credential lifecycle |

### 13.1. Liên hệ account với artifact

Khi điều tra, nối username/service identity, thời điểm request, source IP nếu có, repository/package/image/version, digest/checksum trước/sau, CI run/commit/release approval và thay đổi role gần thời điểm sự cố.

Login log đơn lẻ không chứng minh account đã publish; cần request/audit evidence của repository. Artifact lạ phải được truy nguyên bằng upload event và digest.

### 13.2. Lưu trữ audit

Đưa log tới hệ thống tập trung/SIEM nếu được hỗ trợ. Đồng bộ thời gian, giới hạn quyền đọc log và giữ đủ thời gian cho incident response. Không cho user có quyền chỉnh repository đồng thời xóa dấu vết audit liên quan.

## 14. Lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Hướng điều tra |
| --- | --- | --- |
| User tạo xong nhưng login fail | Sai password, inactive, sai instance/realm | Xác minh URL, trạng thái, realm |
| Login được nhưng không thấy repository | Thiếu browse/read hoặc group/member privilege | Kiểm tra role hiệu lực và scope |
| Read user upload được artifact | Role khác cấp write hoặc privilege quá rộng | Liệt kê mọi role và test lại |
| Disable rồi request cũ vẫn chạy | Session/token/cache chưa revoke | Kiểm tra từng credential/session |
| Xóa user làm mất truy nguyên | Xóa trước khi lưu audit/ownership | Disable trước, tuân thủ retention |
| CI hỏng sau rotation | Secret mới chưa cập nhật hoặc credential cũ revoke sớm | Cập nhật secret, test pipeline |
| Service account không owner | Provisioning thiếu metadata | Gắn team owner, expiry/review |
| Chuyển team vẫn đọc repo cũ | Role cũ chưa thu | Review role diff và scope |
| Admin có quá nhiều account | Cấp quyền rộng theo thói quen | Review break-glass/repository/instance admin |
| REST API trả 401/403 | Auth scheme sai hoặc identity thiếu quyền | Đối chiếu docs phiên bản và privilege |
| API trả 404/405 | Endpoint/method khác version | Dùng REST API docs đúng instance |
| Password bị ghi trong log | Debug/script không mask secret | Rotate credential và xử lý incident |

### 14.1. Checklist điều tra user không truy cập được

1. Đúng Nexus instance và URL?
2. User là local hay external?
3. Account đang active?
4. Realm/login method đúng?
5. Credential còn hiệu lực?
6. Role được gán trực tiếp và gián tiếp?
7. Privilege áp dụng đúng repository/format/group?
8. Content selector hoặc proxy/group policy có ảnh hưởng?
9. Test bằng account đó có tái hiện?
10. Log cho thấy request bị từ chối ở authentication hay authorization?

Phân biệt HTTP 401 và 403 theo phản hồi thực tế, nhưng không coi status code là bằng chứng duy nhất nếu reverse proxy/SSO đứng trước Nexus.

## 15. Bài thực hành: tạo user read-only và thu hồi quyền

### Điều kiện lab

- Nexus Repository lab có quyền admin quản lý user/role.
- Một Maven hoặc npm repository/group dùng riêng cho bài.
- Admin account do instructor cấp; không dùng production admin.
- Có artifact test không chứa dữ liệu thật.

### Bước A — Thiết kế user

```text
Username: lab-developer-01
Type: Human (lab)
Purpose: Read dependencies from lab repository group
Role: lab-repository-read
Scope: maven-public-lab
```

### Bước B — Tạo role read

1. Kiểm tra privilege hiện có cho format/repository lab.
2. Chọn browse/read trên repository group.
3. Không gán add/edit/delete hoặc user/repository administration.
4. Lưu role và mô tả purpose.

### Bước C — Tạo user và gán role

1. Tạo local user trong UI Security/Users tương ứng version.
2. Đặt credential qua cơ chế an toàn.
3. Gán role read.
4. Đăng xuất admin.
5. Login bằng lab-developer-01.

### Bước D — Kiểm tra positive/negative

| Hành động | Kết quả kỳ vọng | Bằng chứng |
| --- | --- | --- |
| Browse maven-public-lab | Được phép | Điền kết quả |
| Download artifact test | Được phép | Điền kết quả |
| Browse repository ngoài scope | Bị từ chối | Điền kết quả |
| Upload artifact vào hosted | Bị từ chối | Điền kết quả |
| Delete artifact | Bị từ chối | Điền kết quả |
| Tạo user/role | Bị từ chối | Điền kết quả |

Không sử dụng artifact production hoặc thử delete nội dung thật.

### Bước E — Chuyển role

1. Tạo role read-only cho repository group khác trong lab.
2. Thu role cũ và gán role mới theo change record.
3. Kiểm tra account không còn đọc group cũ.
4. Kiểm tra account đọc được group mới.
5. Lưu role diff trước/sau.

### Bước F — Disable/offboard

1. Ghi trạng thái và role hiện tại.
2. Disable lab user qua UI/API được hỗ trợ.
3. Thử login mới và xác minh bị từ chối.
4. Nếu account dùng token/session, kiểm tra revoke riêng theo tính năng version.
5. Lưu audit/evidence rồi quyết định giữ disabled hay xóa theo policy lab.

**Tiêu chí đạt:** user có owner/purpose; role chỉ cho browse/read trong scope; upload/delete/admin bị từ chối; chuyển role thu hồi quyền cũ; disable chặn login mới theo hành vi đã xác nhận; evidence không chứa secret.

## 16. Checklist quản trị vòng đời user

- [ ] Có owner và purpose cho từng account.
- [ ] Phân biệt human, service identity và external directory user.
- [ ] Local account chỉ tạo khi có nhu cầu và approval phù hợp.
- [ ] Bootstrap/admin credential được bảo vệ, có break-glass procedure.
- [ ] Tái sử dụng role phù hợp, tránh quyền trùng lặp tùy tiện.
- [ ] Cấp browse/read/add/edit/delete/admin theo công việc tối thiểu.
- [ ] Kiểm tra tổng quyền từ mọi role và mapping.
- [ ] Human/service identities có quy trình credential riêng.
- [ ] Password/token lưu trong secret manager, không nằm trong source/log.
- [ ] Rotation có kiểm thử consumer và revoke credential cũ.
- [ ] Chuyển team phải thu role cũ.
- [ ] Offboarding disable/revoke identity và xử lý ownership.
- [ ] Session/token được xem xét riêng.
- [ ] Account tạm thời có expiry/review date.
- [ ] Audit log ghi user/role/repository changes.
- [ ] Review account không owner, dư quyền hoặc không còn dùng.
- [ ] REST API automation đúng docs version, có dry-run/readback.
- [ ] Backup/restore và incident process không phụ thuộc một admin.

## 17. Tài liệu tham khảo

Đối chiếu theo phiên bản/edition Nexus Repository đang chạy:

1. [Sonatype — User Management](https://help.sonatype.com/en/user-management.html): user và cấu hình quản lý danh tính.
2. [Sonatype — Roles and Privileges](https://help.sonatype.com/en/roles-and-privileges.html): mô hình role/privilege và quyền repository.
3. [Sonatype — Realms](https://help.sonatype.com/en/realms.html): local và external authentication realms.
4. [Sonatype — REST API](https://help.sonatype.com/en/rest-apis.html): API của Nexus Repository.
5. [Sonatype — Security](https://help.sonatype.com/en/security.html): khái niệm và cấu hình bảo mật.
6. [OWASP — Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html): least privilege và kiểm tra quyền.
7. [OWASP — Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): lưu trữ, rotation và quản lý bí mật.

Liên kết Sonatype có thể đổi theo phiên bản tài liệu/UI. Dùng trang Help chính thức tương ứng release đang triển khai để xác nhận field, endpoint API và privilege cụ thể.

## 18. Tổng kết

Quản lý user local là một phần của vận hành Nexus, nhưng account chỉ an toàn khi vòng đời được kiểm soát từ bootstrap, tạo mới, cấp quyền, thay đổi nhiệm vụ, tạm khóa đến offboarding. Role/privilege phải phản ánh hành động và repository scope; authentication thành công không đồng nghĩa user được phép truy cập hoặc publish.

Phân biệt local user với LDAP/SSO, human user với service identity và read với publish/admin. Mỗi account cần owner, purpose, credential được bảo vệ, review date và audit evidence. Khi thu hồi, cần xem xét token/session, pipeline ownership và khả năng truy nguyên artifact. Kiểm thử bằng account thật với cả hành động được phép lẫn bị từ chối là bằng chứng tốt nhất rằng chính sách quyền đang có hiệu lực.

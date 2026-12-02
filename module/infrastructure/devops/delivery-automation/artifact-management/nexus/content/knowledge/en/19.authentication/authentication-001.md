# Phân biệt xác thực danh tính với phân quyền thao tác

## 1. Mục tiêu và phạm vi

Trong **Sonatype Nexus Repository**, câu hỏi “người dùng có đăng nhập được không?” và “người dùng được phép làm gì?” là hai câu hỏi khác nhau. **Authentication (xác thực)** xác minh danh tính hoặc nguồn danh tính của principal; **Authorization (phân quyền)** quyết định principal được thực hiện thao tác nào trên hệ thống và repository.

Bài học thuộc chương **Xác thực**, tập trung phân biệt hai khái niệm này trong vận hành Nexus. Nội dung đi từ luồng request, Security Realm, local user, LDAP/SAML, user token, anonymous access đến role, privilege, content selector và REST API. Ví dụ dùng Nexus Repository 3 self-hosted làm nền; giới hạn Cloud được nêu riêng.

Sau bài học, bạn có thể phân tích request từ credential đến principal/realm/role/privilege; phân biệt lỗi xác thực với thiếu quyền; chọn local authentication, LDAP, SAML/SSO, user token hoặc anonymous access; thiết kế role read-only/publisher/admin theo least privilege; dùng content selector; quản lý token/offboarding; và kiểm thử quyền dương tính/âm tính.

> **Mốc đối chiếu:** 30/11/2026. Tính năng/edition theo tài liệu Sonatype hiện hành tại ngày này. User Tokens cần licensed entitlement; Nexus Repository Cloud được Sonatype quản lý realms và không cho anonymous access. Xác minh edition/license/build trên instance trước khi áp dụng.

## 2. Authentication và Authorization là hai bước khác nhau

### 2.1. Authentication — xác minh principal

Authentication trả lời: Request được gửi bởi ai? Credential/token/session có hợp lệ không? Danh tính được xác minh qua local realm, LDAP, SAML/IdP hay phương thức phù hợp nào? Request được gắn với user/principal nào?

Thông tin xác thực có thể là username/password, session sau SSO, user token hoặc cơ chế được cấu hình qua authentication realm. Kết quả là một **principal** được xác định hoặc lỗi xác thực như 401.

### 2.2. Authorization — quyết định quyền thao tác

Authorization trả lời principal được browse/read repository nào, có được upload hoặc overwrite asset không, có được tạo/xóa repository hay chỉnh security realm/user/role không, và có được truy cập path/format cụ thể không.

Nexus sử dụng **roles**, **privileges**, và khi cần **content selectors** để mô tả quyền. Principal đã xác thực thành công vẫn có thể bị từ chối vì thiếu quyền. Kết quả thường là 403 hoặc thông báo access denied tùy endpoint/client.

### 2.3. Luồng request khái quát

~~~mermaid
flowchart TD
    A["Client gửi request + credential"] --> B["Authentication"]
    B --> C{"Realm / IdP xác minh?"}
    C -->|Không| D["401 / challenge / login failure"]
    C -->|Có| E["Principal được xác định"]
    E --> F["Authorization: roles + privileges"]
    F --> G{"Có quyền với thao tác/tài nguyên?"}
    G -->|Không| H["403 / access denied"]
    G -->|Có| I["Nexus thực hiện thao tác"]
~~~

Đây là mô hình khái niệm. Một số format client có challenge/response, token exchange hoặc anonymous principal; status code còn tùy endpoint, reverse proxy và format. Đừng phân loại chỉ dựa vào chữ “login failed” trong UI.

### 2.4. Ví dụ thực tế

| Tình huống | Authentication | Authorization | Kết luận |
|---|---|---|---|
| Build bot nhập sai token | Thất bại | Chưa tới bước kiểm quyền | Kiểm tra credential/realm/token |
| Developer login SAML thành công nhưng không đọc Maven Hosted | Thành công | Thiếu repository read privilege | Bổ sung role/privilege đúng scope |
| CI có read nhưng push npm thất bại | Thành công | Thiếu add/edit trên Hosted | Cấp publisher privilege riêng |
| User có quyền read nhưng URL sai repository | Có thể thành công | Không truy cập được tài nguyên theo URL | Sửa URL/format/path |
| Anonymous pull được public repository | Không xác thực cá nhân; dùng anonymous principal | Anonymous role cho phép read | Không chứng minh user đã login |

**Quy tắc chẩn đoán:** xác minh principal trước; sau đó xác minh role/privilege; cuối cùng mới kết luận URL hoặc repository content sai.

## 3. Mô hình bảo mật trong Nexus Repository

| Thành phần | Vai trò | Câu hỏi |
|---|---|---|
| **Identity Provider / User Store** | Lưu hoặc xác minh danh tính: local Nexus, LDAP hoặc SAML/SSO | Ai yêu cầu truy cập? |
| **Security Realm** | Nguồn Nexus dùng để xác thực người dùng | Realm nào xác minh principal? |
| **User / Principal** | Danh tính được xác minh hoặc anonymous identity | Request thuộc về ai? |
| **Role** | Tập hợp privilege, gắn trực tiếp hoặc qua nhóm/role mapping | User thuộc nhóm quyền nào? |
| **Privilege** | Quyền cụ thể trên hệ thống, repository hoặc nội dung | Được làm thao tác gì? |
| **Content Selector** | Điều kiện giới hạn nội dung theo format/repository/path | Được thao tác trên phần nào? |
| **Anonymous profile** | Principal cho request không credential | Request chưa xác thực được phép làm gì? |

Authentication source **không tự quyết định toàn bộ quyền**. LDAP có thể xác thực user, nhưng Nexus vẫn cần external role mapping hoặc role/privilege mapping. SAML có thể tạo session cho UI, nhưng format client cần credential phù hợp.

### 3.1. Ví dụ luồng quyền

Giả sử user `linh` thuộc LDAP group `artifact-publishers`. Nexus xác thực `linh` từ LDAP; external role mapping gắn group đó với role `python-publisher`; role có privilege upload vào `pypi-internal` Hosted. Kết quả:

1. LDAP xác minh username/password.
2. Nexus xác định principal `linh`.
3. LDAP group mapping đưa `linh` vào role `python-publisher`.
4. Privilege của role cho phép publish trên `pypi-internal`.
5. Cùng user đó có thể không có quyền push Docker Hosted hoặc xóa repository.

Đây là cách phân tách **nguồn danh tính** và **chính sách thao tác** để offboard người dùng dễ hơn và hạn chế quyền.

## 4. Security Realms: nguồn xác thực của Nexus

Realm xác định Nexus có thể nhận dạng user qua nguồn nào. Trong self-hosted, quản trị viên vào **Settings → Security → Realms** để đưa realm vào danh sách **Active**.

Sonatype cảnh báo: **không xóa toàn bộ active realms**. Nếu mọi realm bị vô hiệu hóa, Nexus có thể không xác thực được cả administrator. Thứ tự realm active ảnh hưởng ưu tiên nếu cùng định danh xuất hiện ở nhiều realm.

### 4.1. Local Authentication

Local Realm lưu user trực tiếp trong Nexus. Cách này tiện cho bootstrap, tài khoản dịch vụ đặc biệt hoặc môi trường nhỏ:

- Quản trị user trong Nexus UI hoặc REST API.
- User được gắn role/privilege trong Nexus.
- Đổi password/reset/disable ở Nexus.
- Offboarding cần thao tác trên Nexus và kiểm soát credential/token liên quan.

Nhược điểm là user lifecycle phân tán giữa các hệ thống. Khi tổ chức lớn, quản lý local account thủ công dễ tạo user tồn dư và sai lệch role.

### 4.2. LDAP

LDAP tích hợp directory service của tổ chức để xác thực tập trung. Nexus hỗ trợ LDAP authentication và external role mapping:

1. Bật **LDAP Realm** trong Active Realms.
2. Cấu hình LDAP server connection, bind account và search base theo directory.
3. Kiểm tra user search, group search và group membership mapping.
4. Tạo external role mapping để ánh xạ LDAP group sang Nexus roles.
5. Thử user thuộc group đúng và user không thuộc group.

Sonatype khuyến nghị ủy quyền authentication cho LDAP và authorization cho LDAP groups vì giảm công việc quản trị user. Nexus duy trì cache authentication information để giảm request tới LDAP; khi cập nhật group membership, cần hiểu cache/refresh behavior của build hiện tại.

**LDAP xác thực không đồng nghĩa user tự có quyền repository.** Nếu login thành công nhưng 403, kiểm tra external role mapping và privilege, không đổi bind password hoặc realm order ngẫu nhiên.

### 4.3. SAML / Single Sign-On

SAML kết nối Nexus với Identity Provider để user đăng nhập UI bằng SSO:

- User chọn Single Sign-On tại màn hình login.
- IdP xác thực user và trả kết quả tới Nexus.
- Nexus tạo session cho UI.
- Role có thể được administrator gán/mapping trong Nexus.
- User có thể tạo User Token để client tooling xác thực.

**Maven, Docker và npm format client không thực hiện SAML browser login trực tiếp.** Những client này cần User Token hoặc credential method mà Nexus/client hỗ trợ. Vì vậy SSO cho UI không tự làm `mvn deploy`, `docker push` hay `npm publish` hoạt động.

Logout khỏi Nexus không nhất thiết logout khỏi IdP. Tương tự, tắt user ở IdP ngăn họ đăng nhập SAML tiếp, nhưng token đã tạo trong Nexus có thể còn tồn tại; cần revoke token theo quy trình.

### 4.4. OpenID Connect và external realms

Tài liệu Authentication hiện hành liệt kê external authentication integrations; self-hosted có thể cấu hình external realm theo tính năng/edition được hỗ trợ, còn Cloud tích hợp Identity Provider thông qua my.sonatype.com. Cấu hình OIDC hoặc SAML phải theo hướng dẫn riêng của release/deployment; không coi mọi IdP protocol là thay thế lẫn nhau.

### 4.5. Nexus Repository Cloud

| Hạng mục | Self-hosted | Nexus Repository Cloud |
|---|---|---|
| Realm management | Admin cấu hình Active Realms | Sonatype quản lý; người dùng không cấu hình danh sách realm |
| Identity provider | LDAP/SAML/external realm theo entitlement | Kết nối qua my.sonatype.com / IdP của tenant |
| Anonymous access | Có thể bật/tắt và gán role | Không khả dụng |
| User Token | Theo license entitlement | Hỗ trợ theo Cloud entitlement |
| Local user/security settings | Có thể quản trị phần tương ứng | Một số chức năng do Sonatype quản lý |

Không áp dụng hướng dẫn thay đổi Active Realm self-hosted vào Cloud tenant.

## 5. User Tokens: credential cho format clients

User Token là cặp token gồm hai phần (token name và token passcode), cho phép user dùng token thay plain username/password khi tool kết nối Nexus. Đây là lựa chọn an toàn hơn so với lưu mật khẩu cá nhân có thể tái sử dụng trong Maven settings.xml, npmrc, Docker config hoặc pipeline.

### 5.1. Entitlement và enablement

Theo tài liệu hiện hành, User Tokens chỉ có trong licensed Nexus entitlements phù hợp, ví dụ Pro/Pro+ và Cloud. Quản trị viên cần privilege `nx-usertoken-settings` để bật tính năng tại Settings → User Token.

Khi enable, Nexus tự thêm và activate **User Token Realm**. Realm này mặc định được đặt ưu tiên cao; token được dùng trước nếu có name collision giữa realm.

Có thể bật thêm:

- **Require User Tokens for Repository Authentication:** yêu cầu token đối với repository content access, cả read lẫn write.
- **User Token Expiration:** giới hạn số ngày token còn hiệu lực. Tài liệu ghi default 30 ngày, range 1–999 ngày; tính năng được giới thiệu ở 3.69.0.

Khi bật expiration trên deployment đã tồn tại, thiết lập có thể áp dụng cả token cũ; token tạo trước đó có thể đã vượt hạn tính từ ngày tạo.

### 5.2. Client format và token

| Client | Dùng token ở đâu? | Ví dụ vị trí |
|---|---|---|
| Maven | Server credentials trong settings.xml | ~/.m2/settings.xml |
| npm | Credentials/token theo registry | User/project .npmrc |
| Docker | Docker login vào registry host/port | Docker credential store/config |
| pip/Twine | HTTP auth phù hợp tool | .netrc/.pypirc hoặc secret mechanism |
| Gradle | Maven repository credentials | CI secret/project configuration |

Mỗi client format có quy tắc riêng cho encoding và endpoint. Đừng sao chép nguyên cặp token vào nơi không được hỗ trợ.

### 5.3. Tạo token trong UI

**Nexus One UI:**

1. Mở **Account Settings → Tokens and Keys** từ menu người dùng.
2. Chọn **User Token**.
3. Chọn **Generate Token**.
4. Lưu hai phần token vào secret manager ngay sau khi tạo.

**Classic UI:**

1. Chọn username ở góc trên.
2. Mở tab **User Token**.
3. Chọn **Access User Token**.
4. Xác thực lại theo yêu cầu.
5. Sao lưu token name/passcode an toàn.

User cần privilege `nx-usertoken-current` để xem/truy cập user token của mình. Không gửi token qua email/chat/ticket; không paste vào console đã bật command tracing.

### 5.4. Require User Tokens và lỗi 401 đặc trưng

Nếu admin bật **Require User Tokens for Repository Authentication**, request repository content dùng plain username/password có thể trả:

~~~text
401 Content access is protected by token
~~~

Đây không nhất thiết là password sai; có thể là policy bắt buộc token name/passcode. Xem thông báo cụ thể, cấu hình User Token và client credential. **Docker nuance:** yêu cầu token cho repository authentication không hoạt động nếu Docker repository bật Allow anonymous Docker pull; cần thiết kế hai cài đặt phù hợp.

### 5.5. Rotate, expire và revoke

Quy trình token nên có owner và ứng dụng tiêu thụ rõ ràng cho từng token; expiration/rotation định kỳ; secret store thay token cũ theo quy trình deploy không downtime; revoke token cũ sau khi xác minh client mới hoạt động; và xử lý runner thất lạc, user offboard hoặc nghi ngờ lộ credential.

Admin có thể quản lý user token qua UI hoặc User Tokens API nếu entitlement/privilege cho phép. API hỗ trợ tạo, lấy metadata, liệt kê và xóa token; passcode chỉ hiển thị lúc tạo nên phải lưu ngay trong secret manager.

## 6. Anonymous Access: request không cung cấp credential

Anonymous Access cho phép request không đăng nhập sử dụng anonymous user profile và role. Đây là principal riêng; request chưa xác thực được cấp các privilege của anonymous user.

Trong self-hosted, Nexus One UI thường ở **Settings → Security → Anonymous Access**; Classic UI có mục tương ứng. Cần `nx-settings` read/update privileges để xem và đổi cấu hình.

### 6.1. Default anonymous role

Tài liệu Sonatype mô tả role `nx-anonymous` mặc định là read-only, thường gồm:

- `nx-healthcheck-read`
- `nx-search-read`
- `nx-repository-view-*-*-read`
- `nx-repository-view-*-*-browse`

Role mặc định có thể mở read/browse trên nhiều repository. Nếu chỉ một số package public được tải anonymous, hãy tạo role custom với phạm vi tối thiểu thay vì mở toàn bộ.

### 6.2. Khi nào bật anonymous?

Có thể phù hợp khi public artifact cần tải mà không cấp danh tính cho từng consumer, mirror package chỉ phục vụ mạng tin cậy và không chứa artifact private, hoặc endpoint public-read đã được phê duyệt và kiểm soát nội dung.

Không bật chỉ để sửa lỗi 401/403. Trước khi bật, đánh giá repository nào sẽ public, search/browse có lộ metadata không và có cần anonymous pull Docker hay không.

### 6.3. Docker có cài đặt anonymous riêng

Global Anonymous Access quản lý nhiều hành động anonymous trên các format. Docker pull còn yêu cầu cài đặt **Allow anonymous Docker pull** ở từng Docker repository. Vì vậy anonymous access toàn cục bật chưa chắc Docker pull được; bật Docker anonymous mà không quản lý global permissions cũng không thay thế role policy.

### 6.4. Cloud

Nexus Repository Cloud **không cung cấp anonymous access**. Mọi client access cần authentication; không dùng ví dụ self-hosted anonymous trong Cloud.

## 7. Authorization: roles và privileges

Nexus dùng RBAC để gán tập quyền cho user/group. **Role** là tập hợp privilege; **privilege** biểu diễn hành động hoặc quyền truy cập có phạm vi cụ thể.

### 7.1. Những nhóm privilege thường gặp

| Nhóm | Ví dụ | Dùng để |
|---|---|---|
| Repository view | read, browse | Tải asset hoặc xem danh sách/nội dung |
| Repository edit | add, edit, delete | Upload, thay đổi hoặc xóa component tùy format |
| Repository administration | nx-repository-admin-*-* | Quản lý cấu hình repository |
| Search | nx-search-read | Tra cứu qua Search API/UI |
| User/security | nx-users, nx-roles, nx-ldap-all, nx-settings | Quản lý user, role, realm/settings |
| System/task | nx-tasks, health/system privileges | Quản trị tác vụ và trạng thái hệ thống |

Tên privilege và semantics có thể thay đổi theo version/format. Tạo privilege từ UI hoặc API docs của chính server; không hardcode wildcard không hiểu ý nghĩa.

### 7.2. Repository privilege: read, browse và write

- **Read:** cho phép truy cập/tải asset hoặc nội dung được bảo vệ.
- **Browse:** cho phép duyệt/xem metadata/danh sách tùy API/UI.

Một consumer có thể cần cả hai nếu tool đọc danh sách trước khi tải; đừng mặc định một privilege thay thế mọi trường hợp. Kiểm tra bằng đúng client/workflow.

Quyền write thường gồm add/edit/delete tùy thao tác và format. CI publisher không cần quyền browse/search toàn hệ thống hoặc quyền xóa repository.

### 7.3. Mô hình role theo công việc

| Role | Privilege điển hình | Không cấp |
|---|---|---|
| maven-consumer | Read/browse trên Maven Group | Add/edit/delete |
| maven-publisher | Add/edit trên Maven Hosted cụ thể | Repository admin, delete toàn kho |
| docker-puller | Read/browse trên Docker Group | Push |
| docker-publisher | Add/edit trên Docker Hosted | Admin hệ thống |
| repo-auditor | Search/read/browse | Thay đổi cấu hình |
| repo-operator | Quản lý repository trong phạm vi phụ trách | nx-admin mặc định |

Role là ví dụ; privilege cụ thể cần xác nhận theo format và API action.

### 7.4. Least Privilege

Theo **Principle of Least Privilege**, mỗi user, process và build job chỉ nhận quyền tối thiểu cần để hoàn thành công việc:

- Pull request pipeline chỉ read dependency và push image vào sandbox Hosted nếu được duyệt.
- Release pipeline publish vào một Hosted cụ thể.
- Developer đọc qua Group, không dùng account publisher để install package.
- Nexus administrator dùng account riêng, MFA/SSO và không dùng cho script thường xuyên.
- Anonymous role chỉ có quyền đọc repository thực sự public.

## 8. Content Selectors: giới hạn nội dung sâu hơn repository

Repository-level privilege có thể quá rộng khi nhiều team dùng chung Hosted. **Content Selector** cho phép lọc nội dung theo repository, format, path hoặc thuộc tính mà Nexus hỗ trợ; role/privilege kết hợp selector để scope quyền.

Ví dụ team Python chỉ cần package dưới namespace/path `com/acme/team-a/` trong Maven repository. Selector có thể giới hạn privilege trên nhóm content đó thay vì toàn repository. Cú pháp selector và thuộc tính khả dụng phụ thuộc format/version; thử nghiệm trên staging.

Content Selector không phải authentication method. Nó chỉ tác động authorization sau khi principal đã xác định. Selector sai hoặc quá rộng có thể làm user mất quyền hợp lệ hoặc nhìn thấy nội dung ngoài dự kiến.

### 8.1. Quy trình thiết kế selector

1. Xác định repository và format cần giới hạn.
2. Xác định path/coordinate/content thuộc team.
3. Tạo selector qua UI/API bằng cú pháp được hỗ trợ.
4. Gắn selector với privilege đúng loại thao tác.
5. Gán privilege đó vào role.
6. Thử user thuộc team và user ngoài team.
7. Thử cả read lẫn write; selector read không mặc nhiên giới hạn privilege khác.

Không dùng selector thay namespace governance hoặc kiểm tra nguồn dependency. Với Maven/npm có package name trùng nhau, cần kiểm soát Group member order, upstream và policy dependency confusion.

## 9. REST API và vận hành quyền

Nexus cung cấp Security Management API cho users, roles, privileges, content selectors và một số external authentication configurations. Endpoint/payload chi tiết có thể khác theo version; xem **System → API** trên instance để lấy OpenAPI/Swagger phù hợp.

### 9.1. Liệt kê users và roles

Ví dụ endpoint phổ biến trong Nexus Repository 3:

~~~bash
curl --fail --silent --show-error \
  --user "$NEXUS_ADMIN_USER" \
  -H "Accept: application/json" \
  "https://nexus.example.internal/service/rest/v1/security/users"

curl --fail --silent --show-error \
  --user "$NEXUS_ADMIN_USER" \
  -H "Accept: application/json" \
  "https://nexus.example.internal/service/rest/v1/security/roles"
~~~

Sonatype Support lưu ý truy vấn user ở realm ngoài như LDAP có giới hạn trả về 100 user theo thiết kế để tránh áp lực bộ nhớ. Không coi kết quả list đầu tiên là export đầy đủ của directory lớn.

### 9.2. Kiểm soát REST API

- Dùng service account có quyền đọc cần thiết để audit.
- Chỉ role security administrator mới được sửa user/role/realm.
- Không đưa password vào script literal; dùng credential manager/CI secret.
- Ghi audit log/change ticket cho mọi mutation quyền.
- Chạy negative test sau thay đổi.

Không tự gửi POST/PUT/DELETE trong production chỉ dựa trên ví dụ; kiểm tra payload schema trong API Reference của instance và có approval cho thao tác thay đổi quyền.

## 10. SSO, SCIM và vòng đời người dùng

### 10.1. SSO không đồng nghĩa user provisioning

SAML/SSO xử lý login, nhưng Sonatype ghi **SCIM không được hỗ trợ trực tiếp** trong Nexus Repository. User provisioning/deprovisioning và group membership changes từ IdP không tự động đồng bộ đầy đủ vào Nexus. External role mapping và quản lý user/role vẫn cần được tổ chức xử lý bằng tay hoặc API integration được quản trị.

Điều này có nghĩa:

- IdP vô hiệu user có thể chặn đăng nhập SAML tiếp theo.
- User token đã tạo ở Nexus có thể còn cho tới khi bị revoke/expire.
- Thay đổi group membership bên IdP có thể cần đồng bộ external role mapping/identity state theo cách được hỗ trợ.
- Không giả định xóa user ở IdP đã xóa mọi credential/token trong Nexus.

### 10.2. Offboarding có kiểm soát

1. Vô hiệu danh tính ở IdP/LDAP theo quy trình HR/security.
2. Revoke user token của user trên Nexus, kể cả token build runner dùng.
3. Kiểm tra local users, service accounts và role assignments nếu có.
4. Rotate secrets dùng chung có liên quan.
5. Kiểm tra access logs, last activity và job đang dùng token.
6. Xác minh user không thể login UI hoặc truy cập repository content.

### 10.3. LDAP → SAML migration

Sonatype có hướng dẫn migration user tokens từ LDAP sang SAML trong một số điều kiện, gồm username/role/group mapping tương thích; built-in task được giới thiệu từ 3.80.0. Không tự sửa token database hoặc chạy script cũ không đúng version. Thử trên staging, backup và theo runbook của release.

## 11. Permissions cache

Từ **Nexus Repository 3.89.0**, Sonatype thêm permissions cache để lưu computed permissions cho mỗi user và tái sử dụng trong các lần kiểm tra, giảm việc tính lại. Cache tự clear khi có thay đổi security như user role hoặc authorization settings.

Điểm vận hành:

- Sau khi đổi role/privilege bằng UI/API, Nexus tự xử lý cache theo cơ chế hỗ trợ.
- Nếu quyền không cập nhật, ghi thời điểm và thay đổi, xác minh node/build và xem logs trước.
- Với HA/multi-node, kiểm tra propagation và trạng thái từng node theo tài liệu.
- Không restart hoặc xóa data/cache thủ công như phản xạ đầu tiên.

Tài liệu nêu có thể disable qua property `nexus.security.principal.permissions.cache.enabled=false` trong nexus.properties, nhưng đây là can thiệp cấu hình vận hành; chỉ xem xét khi Sonatype support/runbook yêu cầu và đã đánh giá hiệu năng.

## 12. Ma trận kiểm thử Authentication và Authorization

Mỗi change security nên có cả **positive** và **negative tests**. Không chỉ xác nhận admin đăng nhập được.

| Principal | Authentication test | Authorization test | Kỳ vọng |
|---|---|---|---|
| Developer LDAP | Login UI hoặc token client | Read Group, không push Hosted | Read pass, write denied |
| CI publisher | User token hợp lệ | Upload đúng Hosted, không upload kho khác | Scoped write pass |
| Anonymous | Request không credential | Chỉ read public repo được duyệt | Public read pass; private deny |
| Auditor | Login/local/SSO | Browse/search theo scope | Không sửa config |
| Disabled user | Credential cũ | Repository access | Login/token denied hoặc token revoked |
| Expired token | Dùng token hết hạn | Read/write content | Authentication denied |
| User ngoài LDAP group | LDAP login thành công | Read/write protected repo | Không có privilege tương ứng |

### 12.1. Chẩn đoán status và thông báo

| Tín hiệu | Kiểm tra đầu tiên | Không nên suy luận |
|---|---|---|
| 401 Unauthorized | Credential, active realm, token realm, token expiry, auth challenge | Không tự kết luận thiếu read privilege |
| 401 Content access is protected by token | Require User Tokens setting, client đang dùng plain password | Không nhất thiết token passcode sai |
| 403 Forbidden | Principal đã nhận diện chưa; role/privilege/selector | Không đổi realm để cấp quyền |
| 404 Not Found | Repository URL, format/path, Group member, content | Có thể endpoint che resource không được phép; xem logs |
| Login UI pass nhưng Maven/Docker/npm fail | Client SSO/token support, registry host/realm, credential format | Không giả định SSO cookie được CLI dùng |
| Anonymous read quá rộng | Anonymous role và repository exposure | Không cần bật admin để điều tra |
| User mới có auth nhưng không có quyền | LDAP group mapping/SAML role assignment | Không thêm nx-admin làm workaround |

## 13. Checklist thiết kế bảo mật

- [ ] Xác định principal source cho từng nhóm user/service account.
- [ ] Active Realms có thứ tự chủ đích; không vô hiệu hóa tất cả realm.
- [ ] LDAP/SAML/SSO cấu hình theo IdP chính thức và có kiểm tra fallback.
- [ ] Authentication và authorization được ghi riêng trong thiết kế.
- [ ] Role chỉ chứa privilege cần thiết; không cấp nx-admin theo thói quen.
- [ ] Read, browse, add, edit, delete và repository admin được tách đúng.
- [ ] Content Selector được thử positive/negative khi cần giới hạn path.
- [ ] User Tokens chỉ bật khi license/entitlement cho phép; token được bảo vệ và có expiry/rotation.
- [ ] SAML/format clients có cơ chế token riêng; không kỳ vọng Maven/Docker/npm browser SSO.
- [ ] Anonymous access tắt nếu không cần; nếu bật, role custom chỉ đọc phạm vi public.
- [ ] Docker anonymous pull được đánh giá thêm ở repository-level.
- [ ] Cloud tenant không được thiết kế dựa trên anonymous hoặc thao tác Realm self-hosted.
- [ ] SCIM không được giả định có sẵn; offboarding/revoke tokens có quy trình.
- [ ] Permissions cache behavior theo build đã biết; không xóa cache/database tùy tiện.
- [ ] REST API mutations có schema validation, audit và change control.
- [ ] Có positive/negative tests sau mỗi lần đổi quyền.

## 14. Bài thực hành: user đăng nhập được nhưng không publish được

**Bối cảnh:** tổ chức có Nexus self-hosted. Developer `minh` đăng nhập UI bằng SAML thành công. Tuy nhiên Maven deploy tới Hosted trả 403. Admin định thêm role Administrator để giải quyết nhanh.

### Nhiệm vụ A — phân tích luồng

1. SAML thành công chứng minh bước nào?
2. Lệnh Maven có dùng được SAML browser session không?
3. 403 nhiều khả năng thuộc Authentication hay Authorization?
4. Credential nào phù hợp cho Maven client?
5. Role/privilege nào cần kiểm tra trước khi cấp thêm?

### Nhiệm vụ B — sửa quyền tối thiểu

1. Xác nhận `minh` là principal từ SAML realm.
2. Tạo/gán User Token theo entitlement và policy.
3. Cấu hình Maven settings.xml bằng token trong secret store.
4. Tạo role `maven-publisher-team-a` có add/edit trên Maven Hosted được giao.
5. Không cấp delete, repository admin hoặc nx-admin nếu workflow không cần.
6. Thử deploy vào Hosted đúng scope.
7. Thử deploy sang Hosted team khác; phải bị từ chối.
8. Thử download từ Group bằng read role.

### Nhiệm vụ C — xử lý offboarding

Giả sử `minh` rời nhóm:

1. Vô hiệu account ở IdP.
2. Revoke token trong Nexus.
3. Xóa role mapping/team assignment theo quy trình.
4. Rotate token pipeline nếu secret có dùng chung.
5. Xác minh request cũ không còn truy cập.

### Đáp án định hướng

- SAML login chứng minh IdP đã xác thực người dùng và Nexus tạo session; nó chưa chứng minh có quyền publish.
- Maven format client không dùng SAML browser SSO trực tiếp; dùng user token hoặc auth method được hỗ trợ.
- 403 nghiêng về Authorization; kiểm tra role/privilege/repository mapping.
- User Token yêu cầu entitlement phù hợp; không phải tính năng mặc định cho mọi Community installation.
- Role publisher chỉ cần add/edit trên Hosted mục tiêu; không cần Administrator.
- SAML disable user không tự revoke Nexus user token; phải xử lý token riêng.

**Tiêu chí đạt:** giải thích được auth vs authorization, chỉ ra điểm thất bại, cấu hình client credential đúng, cấp quyền tối thiểu và chứng minh negative access test.

## 15. Tài liệu tham khảo chính thức

1. [Sonatype — Authentication](https://help.sonatype.com/en/authentication.html): authentication methods, realms, local/anonymous/user tokens.
2. [Sonatype — Realms](https://help.sonatype.com/en/realms.html): Active Realms, thứ tự ưu tiên và giới hạn Nexus Cloud.
3. [Sonatype — LDAP](https://help.sonatype.com/en/ldap.html): LDAP authentication, external role mapping và group mapping.
4. [Sonatype — SAML](https://help.sonatype.com/en/saml.html): SSO, format client user tokens, revoke access.
5. [Sonatype — User Tokens](https://help.sonatype.com/en/user-tokens.html): enablement, entitlement, token generation, expiration và User Token Realm.
6. [Sonatype — Anonymous Access](https://help.sonatype.com/en/anonymous-access.html): anonymous role, permissions và Docker-specific setting.
7. [Sonatype — Access Control](https://help.sonatype.com/en/access-control.html): roles, privileges, least privilege và permissions cache.
8. [Sonatype — Security Management API](https://help.sonatype.com/en/security-management-api.html): users, roles, privileges, content selectors và external auth.
9. [Sonatype — User Tokens API](https://help.sonatype.com/en/user-tokens-api.html): tạo, list, metadata và revoke user tokens.
10. [Sonatype — Migrating User Tokens from LDAP to SAML](https://help.sonatype.com/en/migrating-from-ldap-to-saml.html): migration token và built-in task từ 3.80.

**Ghi nhớ:** Authentication xác định principal qua realm/IdP/credential; Authorization quyết định principal được làm gì bằng role, privilege và content selector. Login thành công không tự cấp quyền publish. SAML dành cho UI không có nghĩa Maven/Docker/npm client dùng SSO trực tiếp; format clients cần credential/token tương thích. Thiết kế Nexus an toàn phải tách read/write/admin, quản lý anonymous và user token có kiểm soát, đồng thời thử cả quyền được phép và quyền bị từ chối.

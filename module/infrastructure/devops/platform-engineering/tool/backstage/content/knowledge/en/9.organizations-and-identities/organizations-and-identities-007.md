# Kiểm soát thay đổi thành viên và tài khoản đã ngừng hoạt động

## 1. Vì sao phải quản lý vòng đời thành viên?

Trong module **DEVOPS_BACKSTAGE**, Software Catalog không chỉ lưu Component, API và System mà còn phản ánh cơ cấu tổ chức thông qua các entity `User` và `Group`. Quan hệ thành viên giúp Backstage biết một người thuộc nhóm nào, nhóm nào sở hữu dịch vụ và người dùng có những ownership references nào khi sử dụng portal.

Trong một tổ chức thực tế, thành viên liên tục thay đổi: nhân viên gia nhập nhóm, chuyển bộ phận, kiêm nhiệm nhiều vai trò, nghỉ việc hoặc tài khoản bị khóa vì lý do bảo mật. Nếu Catalog không được cập nhật, portal có thể tiếp tục hiển thị owner cũ, nhóm cũ hoặc quan hệ thành viên không còn đúng. Ngược lại, nếu xóa User entity quá sớm mà chưa chuyển quyền sở hữu dịch vụ, đội vận hành có thể mất thông tin liên hệ quan trọng.

Điều quan trọng là phân biệt ba lớp:

1. **Dữ liệu tổ chức trong Catalog:** User, Group, membership và ownership.
2. **Danh tính và xác thực:** Identity Provider (IdP) xác nhận người đăng nhập là ai và tài khoản có được phép đăng nhập hay không.
3. **Quyền truy cập:** Backstage permission policy và quyền ở các hệ thống đích quyết định người dùng được làm gì.

Thay đổi một quan hệ thành viên trong Catalog không tự động khóa tài khoản ở IdP. Xóa một User entity cũng không đảm bảo mọi auth resolver đều từ chối người đó. Vì vậy, quy trình offboarding phải phối hợp nguồn danh tính, Catalog, quyền và credential ở hệ thống DevOps.

## 2. User và Group trong Software Catalog

Backstage mô hình hóa người dùng và nhóm bằng hai entity kind:

- **User:** đại diện cho một danh tính người dùng trong tổ chức.
- **Group:** đại diện cho team, phòng ban, đơn vị tổ chức hoặc nhóm có trách nhiệm.

Ví dụ User:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: User
metadata:
  name: jane-doe
  namespace: default
  annotations:
    acme.org/employee-id: 'E-10482'
spec:
  profile:
    displayName: Jane Doe
    email: jane.doe@acme.example
  memberOf:
    - group:default/team-platform
    - group:default/security-reviewers
~~~

Ví dụ Group:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Group
metadata:
  name: team-platform
  namespace: default
spec:
  type: team
  profile:
    displayName: Platform Engineering
    email: platform@acme.example
  parent: group:default/engineering
  children: []
~~~

Trong ví dụ:

- `metadata.name` và namespace tạo EntityRef ổn định của User/Group.
- `spec.profile` giữ tên hiển thị, email liên hệ và các thông tin profile khác.
- `spec.memberOf` mô tả các Group mà User trực tiếp là thành viên.
- `spec.parent` mô tả nhóm cha trong cấu trúc tổ chức.
- Annotation `acme.org/employee-id` là ví dụ về mã nhân sự ổn định do tổ chức định nghĩa; nó không phải trường bắt buộc của Backstage.

Với Group, `spec.children` là danh sách Group con và phải có mặt (có thể là mảng rỗng); `spec.members` là danh sách User trực tiếp và là trường tùy chọn. Membership có thể được biểu diễn từ phía User qua `spec.memberOf` hoặc từ phía Group qua `spec.members`; hãy chọn một nguồn authoritative để tránh hai phía khai báo mâu thuẫn.

Catalog tạo các relation như `memberOf` từ User tới Group và `hasMember` theo chiều ngược lại. Group hierarchy có thể tạo các relation `childOf` và `parentOf`. Quan hệ được sinh từ metadata đã ingest; nó không phải một hệ thống quản lý nhân sự độc lập.

### 2.1. Thành viên trực tiếp và nhóm lồng nhau

Một User có thể thuộc nhiều Group:

~~~yaml
spec:
  memberOf:
    - group:default/team-platform
    - group:default/on-call
~~~

Một Group có thể thuộc Group cha:

~~~yaml
spec:
  parent: group:default/engineering
~~~

Điều này cho phép Catalog biểu diễn cấu trúc như:

~~~mermaid
flowchart TD
    ENG["Group: engineering"]
    PLATFORM["Group: team-platform"]
    SECURITY["Group: security-reviewers"]
    JANE["User: jane-doe"]
    ENG -->|"parentOf"| PLATFORM
    PLATFORM -->|"hasMember"| JANE
    SECURITY -->|"hasMember"| JANE
~~~

Khi tính ownership references trong sign-in flow, helper `ctx.resolveOwnershipEntityRefs` mặc định lấy chính User và các Group có quan hệ `MEMBER_OF` trực tiếp. Không nên giả định mọi Group cha đều tự động được thêm vào ownership references. Nếu chính sách cần membership bắc cầu, phải thiết kế và kiểm thử logic riêng.

### 2.2. Phân biệt User entity với tài khoản IdP

Một User entity có thể được đồng bộ từ LDAP, Microsoft Entra ID, GitHub, GitLab hoặc hệ thống HR. Nó là bản mô tả trong Catalog, có EntityRef riêng như `user:default/jane-doe`.

Tài khoản IdP là bản ghi xác thực ở hệ thống danh tính. Nó có thể có immutable subject/object ID, trạng thái enabled/disabled, session, refresh token và credential. Hai đối tượng cần được ánh xạ ổn định, nhưng không phải cùng một bản ghi vật lý.

Không nên dùng email làm định danh duy nhất nếu email có thể đổi hoặc được cấp lại cho người khác. Hãy ưu tiên immutable ID từ nguồn danh tính, ánh xạ nó vào annotation hoặc một quy ước EntityRef ổn định. Email và display name phù hợp để hiển thị/liên hệ hơn là làm khóa nhận diện lâu dài.

## 3. Nguồn sự thật cho thành viên và nhóm

Đội platform nên chọn một nguồn authoritative cho dữ liệu tổ chức. Nguồn này thường là:

| Nguồn | Dữ liệu phù hợp |
| --- | --- |
| LDAP / Active Directory | User, Group, membership, group hierarchy và trạng thái tài khoản theo schema directory |
| Microsoft Entra ID | User, group, directory object và thông tin trạng thái từ Microsoft Graph |
| GitHub / GitLab | Tổ chức, team và thành viên liên quan tới quyền phát triển phần mềm |
| Hệ thống HR | Hồ sơ nhân sự, mã nhân viên, phòng ban, ngày bắt đầu/nghỉ việc |
| Identity Governance / IAM | Trạng thái cấp quyền, nhóm truy cập và quy trình joiner/mover/leaver |
| API nội bộ | Nguồn dữ liệu tùy chỉnh khi tổ chức có hệ thống riêng |

Backstage khuyến nghị ingest User và Group theo lô từ nguồn tổ chức thay vì chỉ tạo User khi người đó đăng nhập lần đầu. Catalog có thể trở thành nơi tra cứu owner, team và đường liên hệ ngay cả với người chưa từng mở portal.

### 3.1. Một nguồn có thẩm quyền cho mỗi loại dữ liệu

Nếu LDAP và GitHub cùng phát ra `user:default/jane-doe` nhưng khác email hoặc membership, Catalog có thể gặp xung đột nguồn dữ liệu. Hãy xác định rõ:

- Nguồn nào sở hữu User entity.
- Nguồn nào sở hữu Group entity.
- Nguồn nào được phép cập nhật `spec.memberOf`.
- Nguồn nào được phép cập nhật profile.
- Provider nào có trách nhiệm loại bỏ entity khi tài khoản không còn đủ điều kiện.

Không nên để nhiều provider cùng phát ra một EntityRef như các nguồn độc lập. Nếu cần tổng hợp nhiều hệ thống, hãy xây một provider/transformer có quy tắc hợp nhất rõ ràng và giữ một nguồn authoritative cho từng trường.

## 4. Đồng bộ tổ chức từ LDAP

Backstage có LDAP organizational data provider để ingest User và Group từ dịch vụ tương thích LDAP. Provider không được cài sẵn trong mọi backend; cần thêm module:

~~~bash
yarn --cwd packages/backend add @backstage/plugin-catalog-backend-module-ldap
~~~

Sau đó nạp module vào backend:

~~~ts
// packages/backend/src/index.ts
backend.add(import('@backstage/plugin-catalog-backend'));
backend.add(import('@backstage/plugin-catalog-backend-module-ldap'));
~~~

Ví dụ cấu hình rút gọn:

~~~yaml
catalog:
  providers:
    ldapOrg:
      default:
        target: ldaps://directory.acme.example
        bind:
          dn: uid=backstage-reader,ou=service,dc=acme,dc=example
          secret: ${LDAP_SECRET}
        users:
          - dn: ou=people,dc=acme,dc=example
            options:
              scope: sub
              filter: (&(uid=*)(accountStatus=active))
            map:
              rdn: uid
              name: uid
              displayName: cn
              email: mail
              memberOf: memberOf
            set:
              metadata.namespace: default
        groups:
          - dn: ou=groups,dc=acme,dc=example
            options:
              scope: sub
              filter: (objectClass=groupOfNames)
            map:
              rdn: cn
              name: cn
              description: description
              memberOf: memberOf
              members: member
            set:
              metadata.namespace: default
        schedule:
          frequency: { minutes: 30 }
          timeout: { minutes: 10 }
~~~

Đây là ví dụ minh họa. `accountStatus`, giá trị `active`, objectClass và các thuộc tính LDAP phụ thuộc schema của từng directory; phải thay bằng thuộc tính thật của Active Directory/OpenLDAP/FreeIPA hoặc hệ thống tương ứng. Không sao chép filter mẫu vào production nếu chưa kiểm tra kết quả truy vấn LDAP.

### 4.1. Lọc tài khoản đã ngừng hoạt động

LDAP provider cho phép dùng `users.options.filter` để chọn tập user cần ingest. Tài liệu Backstage nêu rõ filter có thể được dùng để loại disabled users. Ví dụ ở trên chỉ ingest user có `accountStatus=active`, giả định directory của tổ chức có thuộc tính đó.

Khi tài khoản chuyển sang disabled:

1. IdP/LDAP cập nhật trạng thái tài khoản.
2. Lần đồng bộ tiếp theo không còn trả về user đó nếu filter chỉ nhận tài khoản active.
3. Provider cập nhật tập entity mà nó quản lý.
4. Catalog xử lý thay đổi và có thể loại User entity không còn được provider phát ra.

Với provider dùng full update, entity không còn trong snapshot có thể bị loại khỏi bucket của provider. Khi provider phát lệnh xóa entity, Catalog áp dụng eager deletion cho entity đó và dữ liệu con do nó sinh ra nếu không còn parent/source khác giữ lại. Hãy kiểm tra chính xác semantics của provider đang dùng và cấu hình removal trước khi triển khai.

Phân biệt một kết quả đồng bộ hợp lệ không còn user disabled với một lần đọc directory thất bại do mạng, bind credential hoặc timeout. Provider không nên phát snapshot rỗng chỉ vì nguồn tạm thời không truy cập được; hãy kiểm tra log, retry và hành vi lỗi của provider trước khi bật cơ chế xóa theo kết quả đồng bộ.

Nếu tổ chức muốn giữ hồ sơ User đã nghỉ để tra cứu ownership hoặc lịch sử, có thể thiết kế một quy trình lưu trữ riêng hoặc giữ User entity với trạng thái tùy chỉnh. Tuy nhiên, việc giữ entity không được phép làm tài khoản tiếp tục đăng nhập hoặc giữ quyền ở hệ thống ngoài.

### 4.2. Membership mapping

LDAP provider có thể map thuộc tính `memberOf` của user sang `spec.memberOf`. Với Group, provider cũng có thể đọc quan hệ group hierarchy từ thuộc tính `memberOf` và danh sách member theo schema tương ứng.

Trong cấu hình LDAP provider, mapping ở khối `users` và `groups` có ý nghĩa khác nhau: `users.map.memberOf` đưa membership của User vào `spec.memberOf`; `groups.map.memberOf` dùng để xác định Group cha (`spec.parent`); `groups.map.members` dùng để xác định các Group con (`spec.children`). Đừng nhầm thuộc tính LDAP `member` của Group với danh sách User `spec.members`; hãy kiểm tra cách directory biểu diễn membership và kết quả entity được provider sinh ra.

Khi người dùng rời nhóm:

- Directory cập nhật membership.
- Provider đọc quan hệ mới trong lần đồng bộ kế tiếp.
- User entity được cập nhật `spec.memberOf`.
- Catalog tính lại các relations `memberOf`/`hasMember`.
- Các ownership references mới được sử dụng ở lần sign-in/identity resolution tiếp theo theo cơ chế auth của ứng dụng.

Nếu LDAP dùng DN phân biệt chữ hoa/thường, cần cấu hình và kiểm thử `vendor.dnCaseSensitive` phù hợp để tránh mất liên kết membership do khác casing giữa `dn`, `member` và `memberOf`.

## 5. Thay đổi thành viên: joiner, mover và leaver

Quản lý membership thường được chia thành ba loại sự kiện:

| Sự kiện | Thay đổi nguồn tổ chức | Thay đổi trong Catalog |
| --- | --- | --- |
| Joiner | Người mới được tạo hoặc kích hoạt và được thêm vào nhóm | Tạo/cập nhật User, thêm `memberOf` |
| Mover | Người chuyển nhóm, vai trò hoặc đơn vị | Cập nhật membership và profile/metadata liên quan |
| Leaver | Tài khoản bị khóa hoặc nhân sự rời tổ chức | Xóa membership, xử lý User entity theo retention policy |

### 5.1. Joiner: thêm thành viên

Khi Jane gia nhập Platform Engineering:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: User
metadata:
  name: jane-doe
  namespace: default
spec:
  profile:
    displayName: Jane Doe
    email: jane.doe@acme.example
  memberOf:
    - group:default/team-platform
~~~

Provider ingest User và Group, Catalog tạo relation `memberOf`. Nếu sign-in resolver dùng Catalog để tìm User, entity phải được ingest và xử lý trước khi Jane đăng nhập thành công theo resolver đó.

### 5.2. Mover: chuyển nhóm

Nếu Jane chuyển từ Platform Engineering sang Security:

~~~yaml
spec:
  profile:
    displayName: Jane Doe
    email: jane.doe@acme.example
  memberOf:
    - group:default/team-security
~~~

Membership cũ bị loại khỏi `spec.memberOf`, membership mới được thêm. Không nên chỉ thêm nhóm mới mà quên xóa nhóm cũ; khi đó Catalog vẫn coi Jane là thành viên của cả hai nhóm và ownership references có thể giữ quyền rộng hơn dự kiến.

Khi chuyển nhóm, cần kiểm tra:

- Owner của các Component/API mà Jane đang phụ trách.
- Quyền truy cập CI/CD, cloud, repository và môi trường production.
- Các nhóm phê duyệt, on-call hoặc security reviewer.
- Workflow và Software Template có dựa vào membership cũ hay không.

### 5.3. Leaver: tài khoản rời tổ chức

Khi Jane nghỉ việc, có thể giữ lại hồ sơ nhân sự trong HR theo chính sách lưu trữ, nhưng Backstage phải phản ánh việc tài khoản không còn được phép sử dụng portal và các hệ thống liên quan. Thực hiện khóa tài khoản tại IdP và thu hồi credential theo quy trình offboarding trước; đồng bộ Catalog là bước phản ánh dữ liệu tổ chức sau đó.

Không nên chỉ xóa `user:default/jane-doe` khỏi Catalog rồi cho rằng việc offboarding đã hoàn tất. Một custom sign-in resolver có thể cấp danh tính mà không cần User entity; các session/token hiện có cũng có vòng đời riêng.

## 6. Phân biệt Catalog membership với authentication và authorization

Ba khái niệm có liên quan nhưng không thay thế nhau:

| Lớp | Câu hỏi cần trả lời | Cơ chế |
| --- | --- | --- |
| Catalog membership | Jane thuộc nhóm nào? | User `spec.memberOf`, Group hierarchy và Catalog relations |
| Authentication | Jane có chứng minh được danh tính và được phép đăng nhập không? | IdP, Auth provider và sign-in resolver |
| Authorization | Jane được xem/thực hiện hành động nào? | Backstage permission policy và quyền ở hệ thống đích |

### 6.1. Sign-in resolver ánh xạ identity

Backstage cần ánh xạ identity từ auth provider bên ngoài sang User identity trong Backstage. Resolver có thể tra User entity trong Catalog bằng annotation, email hoặc tên tùy provider. Identity trong Backstage gồm User EntityRef và tập ownership references.

Ví dụ cấu hình GitHub resolver:

~~~yaml
auth:
  providers:
    github:
      production:
        clientId: ${AUTH_GITHUB_CLIENT_ID}
        clientSecret: ${AUTH_GITHUB_CLIENT_SECRET}
        signIn:
          resolvers:
            - resolver: userIdMatchingUserEntityAnnotation
~~~

Resolver `userIdMatchingUserEntityAnnotation` là resolver dành riêng cho GitHub provider và cần annotation phù hợp trong User entity. Các provider khác có resolver tương ứng; phải chọn theo dữ liệu identity mà provider trả về.

### 6.2. Không phải mọi resolver đều bắt buộc User entity

Nhiều built-in resolver dùng Catalog để tìm User. Nếu User không tồn tại, sign-in có thể thất bại. Tuy nhiên, Backstage cũng cho phép viết custom resolver không tra Catalog và cấp identity dựa trên thông tin từ IdP hoặc nguồn ngoài.

Do đó:

- Xóa User entity khỏi Catalog có thể làm một resolver yêu cầu Catalog lookup từ chối lần đăng nhập tiếp theo.
- Xóa User entity không phải cơ chế chặn đăng nhập phổ quát.
- Một resolver bỏ qua Catalog có thể tiếp tục cho phép user đăng nhập nếu nó không kiểm tra trạng thái tài khoản ở nguồn authoritative.
- Việc disable account ở IdP và revoke session/credential là bước bắt buộc trong quy trình offboarding thực tế.

Không nên bật cơ chế cho phép sign-in mà không có User trong Catalog trong production nếu chưa có resolver và policy kiểm soát rõ ràng. Backstage cảnh báo cấu hình bỏ qua Catalog user check có thể cho phép người dùng ngoài dự kiến và làm permission áp dụng không như mong đợi.

### 6.3. Membership và ownership references

Khi sign-in resolver dùng `ctx.signInWithCatalogUser`, Backstage có thể lấy User entity và các Group mà user trực tiếp là thành viên để tạo ownership references. Trong backend system mới, thông tin user/ownership được cung cấp qua auth user info API; ở backend cũ, ownership references có thể nằm trong claim `ent` của token.

Khi membership thay đổi, Catalog sẽ cập nhật quan hệ theo lần đồng bộ/processing tiếp theo. Tuy nhiên, không nên giả định mọi phiên đăng nhập đang hoạt động lập tức nhận ownership references mới. Tùy backend system, phiên bản và cách ứng dụng refresh identity, ownership có thể được giữ trong token hoặc lấy qua user info endpoint. Hãy kiểm thử vòng đời session/refresh và thiết kế thời gian hiệu lực phù hợp.

### 6.4. Authorization vẫn cần kiểm tra ở điểm thực thi

Một Group relation trong Catalog không tự cấp quyền ở GitHub, Kubernetes, cloud hoặc CI/CD. Plugin có thể dùng ownership references để quyết định ai được xem hoặc thao tác trong Backstage, nhưng hệ thống đích vẫn phải có quyền riêng.

Khi một nhân viên rời nhóm:

- Cập nhật membership Catalog.
- Cập nhật policy/permission của Backstage nếu dựa vào Group.
- Thu hồi membership và credential ở Git provider, cloud, Kubernetes, CI/CD và secret manager.
- Kiểm tra service account, token cá nhân và key được tạo trong thời gian làm việc.

## 7. Quản lý tài khoản đã ngừng hoạt động

Backstage không định nghĩa một cờ `active: false` chung có thể tự động khóa mọi auth provider cho tất cả loại User entity. Tổ chức có thể đưa trạng thái riêng vào annotation hoặc custom metadata, nhưng cần resolver/policy hiểu trường đó và thực thi kiểm tra.

Ví dụ User entity được giữ lại để phục vụ tra cứu:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: User
metadata:
  name: jane-doe
  namespace: default
  annotations:
    acme.org/account-status: disabled
    acme.org/employee-id: 'E-10482'
spec:
  profile:
    displayName: Jane Doe (Inactive)
  memberOf: []
~~~

Annotation `acme.org/account-status` là quy ước riêng của tổ chức, không phải trường chuẩn tự động được Backstage Auth thực thi. Muốn nó có tác dụng bảo mật, resolver phải đọc trạng thái authoritative hoặc kiểm tra annotation theo cách đáng tin cậy và từ chối cấp token cho tài khoản disabled.

Nếu User entity bị loại khỏi provider snapshot, Catalog có thể xóa entity do provider quản lý. Nếu entity được giữ lại, cần bảo đảm membership đã bị loại bỏ và resolver không cho phép user đăng nhập chỉ vì entity vẫn tồn tại.

### 7.1. Ba chiến lược đối với User đã nghỉ

| Chiến lược | Hành vi | Khi phù hợp |
| --- | --- | --- |
| Xóa User khỏi Catalog | Provider ngừng phát entity; Catalog loại bỏ bản ghi nếu không còn nguồn khác | Chỉ cần dữ liệu active và resolver dùng Catalog làm allow-list |
| Giữ User nhưng đánh dấu inactive | Giữ entity và thông tin nhận diện, loại membership và kiểm tra trạng thái trong resolver/policy | Cần hiển thị lịch sử ownership hoặc tra cứu người từng phụ trách |
| Lưu hồ sơ lịch sử ở hệ thống khác | Catalog chỉ giữ người đang hoạt động; HR/IAM/audit giữ hồ sơ đã nghỉ | Cần retention/audit dài hạn và Catalog gọn |

Không có chiến lược nào thay thế việc khóa tài khoản ở IdP và thu hồi credential. Hãy chọn dựa trên nhu cầu ownership, audit và cách resolver đang hoạt động.

## 8. Quy trình offboarding an toàn

Một quy trình leaver nên bắt đầu từ hệ thống danh tính authoritative, sau đó cập nhật các hệ thống phụ thuộc:

~~~mermaid
flowchart TD
    EVENT["HR/IAM: nhân sự rời tổ chức"]
    IDP["Disable account tại IdP<br/>Revoke sessions / refresh tokens"]
    ACCESS["Thu hồi quyền và credential<br/>Git, CI/CD, Cloud, Kubernetes"]
    ORG["Cập nhật HR/Directory<br/>membership và account status"]
    CATALOG["Provider đồng bộ User/Group<br/>Catalog cập nhật relations"]
    OWNER["Chuyển ownership<br/>Component/API/System"]
    VERIFY["Xác minh sign-in, permissions<br/>và audit"]
    EVENT --> IDP --> ACCESS
    EVENT --> ORG --> CATALOG
    CATALOG --> OWNER --> VERIFY
    ACCESS --> VERIFY
~~~

Các bước cụ thể:

1. **Khóa danh tính:** disable user tại IdP, revoke refresh token/session theo khả năng của hệ thống và chặn đăng nhập mới.
2. **Thu hồi quyền ngoài Backstage:** loại user khỏi nhóm GitHub/GitLab, CI/CD, cloud IAM, Kubernetes RBAC, VPN và secret manager.
3. **Thu hồi credential cá nhân:** personal access token, SSH key, deploy key, API token, certificate và các secret mà người đó sở hữu.
4. **Cập nhật nguồn tổ chức:** đặt trạng thái inactive, xóa membership và cập nhật manager/team trong LDAP/Entra/HR.
5. **Đồng bộ Catalog:** chờ provider chạy hoặc kích hoạt sync theo cơ chế hỗ trợ; xác minh User và Group relations đã cập nhật.
6. **Chuyển ownership:** chuyển các Component/API/System mà user là owner sang Group hoặc người phụ trách mới.
7. **Kiểm tra quyền:** xác minh user không thể đăng nhập mới, không còn ownership/permission ngoài ý muốn và các token/session cũ đã được xử lý.
8. **Lưu audit:** ghi nhận thời điểm, hệ thống, người phê duyệt và kết quả thu hồi theo quy trình tổ chức.

### 8.1. Chuyển ownership trước khi xóa hồ sơ

Nếu một Component đang khai báo:

~~~yaml
spec:
  owner: user:default/jane-doe
~~~

Khi Jane rời tổ chức, nên chuyển owner sang Group chịu trách nhiệm:

~~~yaml
spec:
  owner: group:default/team-platform
~~~

Việc này giúp trang Component tiếp tục hiển thị owner hợp lệ và tránh để dịch vụ không còn người chịu trách nhiệm. Nên ưu tiên Group làm owner cho tài sản do cả team duy trì; User cụ thể có thể được lưu ở metadata hoặc vai trò maintainer nếu mô hình cần.

### 8.2. Kiểm tra các hệ thống có liên quan

Không chỉ kiểm tra Backstage UI. Hãy kiểm tra:

- IdP không còn cho phép xác thực tài khoản.
- Refresh token và session bị thu hồi hoặc hết hiệu lực theo chính sách.
- Sign-in resolver từ chối tài khoản không hợp lệ.
- Backstage permission không còn ownership references cũ sau khi identity refresh.
- Git, CI/CD, cloud, cluster và secret store không còn credential của user.
- Service account hoặc automation không bị xóa nhầm nếu chúng không phải tài khoản nhân sự.

## 9. Xử lý lỗi đồng bộ membership và tài khoản

| Triệu chứng | Nguyên nhân thường gặp | Cách điều tra |
| --- | --- | --- |
| User vẫn thuộc Group cũ | Directory chưa cập nhật, provider chưa chạy hoặc mapping sai | Kiểm tra LDAP `memberOf`, filter, schedule và User entity đầu ra |
| User biến mất khỏi Catalog | Provider không còn phát entity hoặc bucket mutation loại entity | Kiểm tra log provider, nguồn authoritative và orphan/provider strategy |
| User vẫn đăng nhập được sau khi bị xóa khỏi Catalog | Resolver không yêu cầu User entity hoặc session/token còn hiệu lực | Kiểm tra IdP, sign-in resolver và session revocation |
| User không đăng nhập được sau khi chuyển nhóm | User entity không được tìm thấy hoặc identity mapping thay đổi | Kiểm tra EntityRef, annotation và resolver |
| Owner cũ vẫn xuất hiện trên Component | Component metadata chưa chuyển owner hoặc Catalog chưa xử lý lại | Kiểm tra `spec.owner`, processing errors và relations |
| Membership bị thiếu do DN khác chữ hoa/thường | LDAP mapping phân biệt DN case | Kiểm tra `vendor.dnCaseSensitive` và các thuộc tính DN |
| Group vẫn chứa user đã nghỉ | Filter chỉ loại user nhưng dữ liệu Group membership chưa được đồng bộ | Kiểm tra cả `memberOf` ở User và `member` ở Group |
| User bị xóa rồi xuất hiện lại | Một nguồn khác vẫn phát EntityRef hoặc provider tiếp tục ingest | Tìm nguồn sở hữu entity và provider ID |
| User có nhiều identity khác nhau | Mapping bằng email/username không ổn định hoặc nhiều resolver không nhất quán | Chọn immutable identifier và thống nhất EntityRef |

## 10. Vận hành và kiểm soát chất lượng dữ liệu tổ chức

Để giữ dữ liệu tổ chức đáng tin cậy, đội platform nên theo dõi:

| Chỉ số | Ý nghĩa |
| --- | --- |
| Số User/Group được ingest | Phát hiện nguồn dữ liệu mất hoặc tăng bất thường |
| Số User không có `memberOf` | Tìm người chưa được gán team hoặc mapping lỗi |
| Số membership thay đổi mỗi lần sync | Phát hiện đợt thay đổi lớn ngoài dự kiến |
| Số User inactive vẫn còn trong Catalog | Kiểm tra retention policy và resolver |
| Số owner trỏ tới User không còn tồn tại | Tìm tài sản cần chuyển ownership |
| Provider last run, duration và errors | Đánh giá độ mới của dữ liệu |
| Sign-in failures theo resolver | Phát hiện lỗi ánh xạ identity hoặc tài khoản bị từ chối |

### 10.1. Kiểm tra định kỳ

1. Đối chiếu số lượng User/Group trong Catalog với nguồn authoritative.
2. Kiểm tra những User không có Group hoặc thuộc nhóm không còn hoạt động.
3. Kiểm tra Component/API có owner trỏ tới User đã nghỉ.
4. Xác minh các annotation định danh không trùng hoặc thay đổi ngoài dự kiến.
5. Kiểm thử quy trình joiner/mover/leaver trong môi trường staging.
6. Kiểm tra resolver có chỉ cho phép đúng nhóm người dùng đăng nhập.
7. Kiểm tra ownership references sau khi membership thay đổi và user refresh identity.
8. Kiểm tra quyền ở hệ thống ngoài Backstage theo lịch audit.

### 10.2. Tránh dùng Catalog như hệ thống HR hoặc audit

Catalog là mô hình dữ liệu phục vụ khám phá phần mềm, ownership và quan hệ. Nó không thay thế HR, IAM, directory service hoặc hệ thống audit. Các dữ liệu như ngày nghỉ việc, lý do chấm dứt hợp đồng, hồ sơ nhân sự và lịch sử phê duyệt cần được quản lý tại hệ thống có thẩm quyền và chính sách retention phù hợp.

Trong Catalog, chỉ đưa những thuộc tính cần cho trải nghiệm developer portal. Hạn chế dữ liệu cá nhân không cần thiết, tránh ghi thông tin nhạy cảm vào annotations và không log toàn bộ profile/identity payload.

## 11. Nguyên tắc thiết kế cho DEVOPS_BACKSTAGE

1. **Chọn nguồn authoritative:** thống nhất nơi quản lý User, Group và membership.
2. **Dùng immutable identity:** ánh xạ User theo ID ổn định thay vì email hoặc display name dễ đổi.
3. **Đồng bộ theo lô hoặc event:** đảm bảo thay đổi thành viên được phản ánh với độ trễ phù hợp.
4. **Loại tài khoản inactive có kiểm soát:** dùng LDAP/IdP filter dựa trên schema thực tế, kiểm tra tác động trước khi triển khai.
5. **Tách membership khỏi sign-in:** cập nhật Group relation không tự khóa tài khoản.
6. **Tách Catalog khỏi authorization:** permission policy và hệ thống đích phải thực thi quyền riêng.
7. **Chuyển ownership trước khi xóa:** đảm bảo Component/API/System vẫn có owner chịu trách nhiệm.
8. **Không phụ thuộc custom active flag mặc định:** nếu dùng annotation trạng thái, resolver/policy phải đọc và thực thi nó.
9. **Kiểm tra session và token:** membership mới không đảm bảo mọi phiên đang hoạt động cập nhật ngay.
10. **Lưu audit ở hệ thống phù hợp:** Catalog không phải kho lưu lịch sử nhân sự bất biến.

## 12. Bài thực hành định hướng

Giả sử Jane đang thuộc `team-platform` và `security-reviewers`, đồng thời là owner của `platform-api`. Jane chuyển sang `team-security`, sau đó một tháng rời tổ chức.

Hãy thực hiện:

1. Tạo User và Group entity với `spec.memberOf`, `spec.parent` phù hợp.
2. Cấu hình LDAP provider ingest User/Group, map `memberOf` và đặt filter cho tài khoản active theo schema directory thử nghiệm.
3. Chuyển Jane từ `team-platform` sang `team-security`; xác minh relation cũ bị loại và relation mới xuất hiện.
4. Kiểm tra ownership references trước và sau khi identity refresh.
5. Chuyển `platform-api.spec.owner` sang Group chịu trách nhiệm mới.
6. Disable Jane tại IdP, revoke session/refresh token và thu hồi quyền ở Git/CI/CD/cloud.
7. Cập nhật directory để Jane không còn nằm trong kết quả active-user filter.
8. Chạy đồng bộ provider và xác minh User entity được giữ hay loại bỏ theo policy đã chọn.
9. Thử đăng nhập lại bằng tài khoản đã disable và xác minh resolver/IdP từ chối.
10. Ghi lại kết quả offboarding, những credential đã thu hồi và các ownership đã chuyển.

**Kết quả mong đợi:** người học có thể mô hình hóa User/Group membership, đồng bộ thay đổi từ nguồn tổ chức, phân biệt Catalog membership với authentication/authorization, và thiết kế quy trình offboarding bảo đảm tài khoản bị khóa, quyền được thu hồi, ownership được chuyển giao và dữ liệu Catalog được cập nhật.

## Tài liệu tham khảo

- [Backstage – Descriptor Format of Catalog Entities](https://backstage.io/docs/features/software-catalog/descriptor-format/)
- [Backstage – LDAP Organizational Data](https://backstage.io/docs/integrations/ldap/org/)
- [Backstage – Sign-in Identities and Resolvers](https://backstage.io/docs/auth/identity-resolver/)
- [Backstage – Authentication in Backstage](https://backstage.io/docs/auth/)
- [Backstage – Catalog FAQ](https://backstage.io/docs/features/software-catalog/faq/)
- [Backstage – The Life of an Entity](https://backstage.io/docs/features/software-catalog/life-of-an-entity/)
- [Backstage – Catalog Configuration](https://backstage.io/docs/features/software-catalog/configuration/)

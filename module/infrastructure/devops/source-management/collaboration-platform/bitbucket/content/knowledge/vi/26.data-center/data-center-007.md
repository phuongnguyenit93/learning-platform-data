# Kết nối danh bạ người dùng, SSO và phân quyền nhóm

Một tổ chức có thể dùng Microsoft Active Directory, LDAP hoặc Atlassian Crowd để quản lý hàng nghìn tài khoản nhân viên, nhưng vẫn cần Bitbucket Data Center kiểm soát ai được đăng nhập, ai được xem repository và ai được push hoặc merge. Nếu mỗi ứng dụng tự giữ một bản danh sách user/group riêng, nhóm vận hành phải tạo và thu hồi tài khoản nhiều lần; nếu chỉ kết nối danh bạ rồi cho rằng mọi người đã có quyền Bitbucket, người dùng sẽ gặp lỗi đăng nhập hoặc được cấp quyền vượt nhu cầu.

Để tổ chức danh tính đúng cách, cần phân biệt **directory**, **authentication**, **single sign-on (SSO)**, **group membership** và **authorization**. Directory cung cấp tài khoản/nhóm; LDAP, Crowd hoặc SAML IdP có thể xác thực người dùng; SSO giúp người dùng đăng nhập nhiều ứng dụng theo một phiên xác thực; Bitbucket vẫn phải áp dụng **global, project, repository và branch permissions** để quyết định thao tác nào được phép.

Bài học thuộc chương **Data Center** của mô-đun **COLLABORATION_BITBUCKET**. Nội dung gắn kết nối danh bạ với cộng tác phát triển trên Bitbucket: workspace/instance, Git repository, phân quyền, branch, pull request, code review, merge checks, Pipelines, webhook, runner và bảo mật mã nguồn. Trọng tâm là **Bitbucket Data Center self-managed**; các bước, menu và quyền của Bitbucket Cloud không được dùng thay cho Data Center.

> **Nguyên tắc cốt lõi:** **SSO xác thực người dùng; directory cung cấp user/group; Bitbucket permissions cấp quyền ứng dụng.** Kết nối LDAP/Crowd/Jira không tự cấp global Bitbucket access. SAML SSO không tự đồng bộ group membership hoặc cấp Read/Write cho repository. Cần kiểm chứng cả ba phần riêng biệt trước khi triển khai rộng.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt bốn chức năng **authentication, authorization, user management và group membership**.
2. Mô tả vai trò của **internal directory, LDAP/Active Directory, Jira Data Center, Atlassian Crowd và SAML IdP**.
3. Chọn đúng mô hình **LDAP full user/group management** hoặc **delegated LDAP authentication**.
4. Giải thích vì sao external directory thường là **read-only** trong Bitbucket và nơi cần cập nhật user/group membership.
5. Cấu hình các thông số LDAP quan trọng: host, port, SSL/TLS, bind account, Base DN, user/group filters và schema.
6. Hiểu **directory order**, duplicate usernames/groups, nested groups và đồng bộ nhiều directory.
7. Phân biệt kết nối Jira Data Center với Jira Cloud và hiểu giới hạn của Jira directory integration.
8. Giải thích khi nào nên dùng Crowd làm lớp quản lý user/group và SSO cho nhiều ứng dụng.
9. Mô tả luồng **SAML 2.0 SSO** giữa trình duyệt, Bitbucket Data Center và identity provider (IdP).
10. Cấu hình SAML ở mức khái niệm: issuer, SSO URL, X.509 certificate, NameID/username mapping, ACS URL và Audience/Entity ID.
11. Phân biệt SSO với **JIT provisioning**, directory synchronization và global Bitbucket access.
12. Thiết kế group mapping sang **global/project/repository permissions** theo nguyên tắc least privilege.
13. Kiểm soát license count, onboarding, chuyển nhóm và offboarding.
14. Lập kế hoạch SSO pilot, fallback, kiểm thử và xử lý sự cố mà không khóa toàn bộ quản trị viên.

## 2. Bốn chức năng danh tính phải tách biệt

Atlassian mô tả hệ thống user management gồm bốn thành phần. Một external directory có thể đảm nhiệm một hoặc nhiều thành phần, nhưng **không nên coi chúng là một chức năng duy nhất**.

| Thành phần | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Authentication** | Ai đang đăng nhập? | LDAP xác minh mật khẩu; IdP gửi SAML assertion |
| **Authorization** | Người đó được làm gì? | Bitbucket permission cho phép Read/Write/Admin |
| **User management** | Hồ sơ tài khoản được tạo/cập nhật ở đâu? | LDAP quản lý tên, email, trạng thái |
| **Group membership** | Người đó thuộc nhóm nào? | AD group commerce-developers |

Ví dụ một user tồn tại trong Active Directory:

~~~text
AD user: an.nguyen
  account: active
  group: commerce-developers

Bitbucket:
  LDAP directory: connected
  SAML SSO: successful
  Global Bitbucket User: granted
  Project COM: Write
  Repository payment-service: access via project
  Branch main: protected
~~~

Khi người dùng đăng nhập, SAML/LDAP xác minh danh tính. Sau đó Bitbucket kiểm tra quyền của an.nguyen và group membership đã được đồng bộ. **SAML thành công không có nghĩa Project COM: Write tự xuất hiện**; quyền phải được cấu hình trong Bitbucket.

### 2.1. Sơ đồ tổng thể

~~~mermaid
flowchart TD
    HR["HR / IT: vòng đời nhân viên"] --> IDP["Identity Provider / AD / LDAP"]
    IDP --> DIR["Bitbucket user directory: users + groups"]
    IDP -->|"SAML 2.0 assertion"| SSO["Bitbucket SSO authentication"]
    DIR --> AUTH["Bitbucket identity + group membership"]
    SSO --> AUTH
    AUTH --> GLOBAL["Global permission: login / admin"]
    GLOBAL --> PROJECT["Project permission"]
    PROJECT --> REPO["Repository permission"]
    REPO --> BRANCH["Branch permissions / PR / merge checks"]
    BRANCH --> GIT["Git / pull request / release actions"]
~~~

**Sơ đồ thể hiện hai luồng song song:** directory và SSO có thể cùng lấy dữ liệu từ IdP/enterprise identity, nhưng Bitbucket vẫn cần kiểm tra user/group và các quyền riêng. Thay đổi group trong AD cần đồng bộ directory; thay đổi SAML policy không tự thay group mapping.

## 3. Internal directory và external directory

### 3.1. Internal directory

Bitbucket Data Center có **internal user directory** được bật sẵn sau khi cài đặt. Tài khoản quản trị đầu tiên cũng được lưu tại đây. Admin/System Admin có thể tạo user, group, sửa hồ sơ, thay đổi membership và gán quyền cho các tài khoản nội bộ.

Internal directory phù hợp khi:

- Instance có số lượng người dùng nhỏ hoặc môi trường lab.
- Tổ chức muốn Bitbucket tự quản lý user/group.
- Chưa có hệ thống danh bạ doanh nghiệp.
- Cần một tài khoản nội bộ dự phòng theo quy trình quản trị/khôi phục.

Nhược điểm là user/group có thể trùng lặp với các ứng dụng khác; việc onboarding, đổi nhóm và offboarding cần lặp lại trong từng hệ thống.

### 3.2. External directory

Bitbucket Data Center hỗ trợ các mô hình danh bạ doanh nghiệp như:

- **Microsoft Active Directory**.
- LDAP/LDAPS và các LDAP-compatible directories như OpenLDAP.
- **Atlassian Crowd**.
- **Atlassian Jira Data Center** trong mô hình delegate user management được hỗ trợ.

External directory cho phép tái sử dụng tài khoản/nhóm đã có và tập trung thay đổi ở hệ thống nguồn. Với external directory ở chế độ read-only, Bitbucket lấy users/groups/memberships từ nguồn và không cho chỉnh sửa chúng trực tiếp trong UI Bitbucket.

### 3.3. External directory không tự cấp quyền đăng nhập

Đây là điểm quan trọng nhất khi triển khai:

~~~text
LDAP account exists                   : YES
LDAP group membership                 : YES
Bitbucket directory sync              : SUCCESS
Global Bitbucket User permission      : NO
Bitbucket login                       : DENIED
~~~

Sau khi cấp quyền global:

~~~text
LDAP account exists                   : YES
LDAP group membership                 : YES
Bitbucket directory sync              : SUCCESS
Group has Global Bitbucket User       : YES
Bitbucket login                       : ALLOWED
Project / repository permissions     : evaluated separately
~~~

Bitbucket yêu cầu cấp **global access permission** cho user hoặc group. Thông thường tổ chức dùng một group như bitbucket-users hoặc bb-users và gán global **Bitbucket User** cho group đó. Những người trong group đủ điều kiện đăng nhập; project/repository permissions vẫn được cấu hình riêng.

## 4. Chọn mô hình LDAP phù hợp

Bitbucket hỗ trợ hai cách phổ biến kết nối LDAP; cần chọn đúng ngay từ đầu.

### 4.1. LDAP quản lý user/group và xác thực

Mô hình **Connect to an LDAP directory** sử dụng LDAP cho user authentication và account management:

1. Bitbucket kết nối LDAP và đồng bộ user/group/membership vào dữ liệu directory của ứng dụng.
2. LDAP là nguồn chuẩn cho thuộc tính và group membership.
3. Bitbucket xác thực mật khẩu bằng LDAP.
4. Bitbucket áp dụng permissions dựa trên group/user data đã đồng bộ.
5. Thay đổi user details hoặc group membership phải thực hiện tại LDAP.

Phù hợp khi doanh nghiệp muốn AD/LDAP làm **source of truth** cho user và group.

### 4.2. LDAP chỉ xác thực, Bitbucket quản lý user/group

Mô hình **Internal with LDAP Authentication** dùng LDAP để kiểm tra mật khẩu nhưng giữ user/group management trong Bitbucket internal directory:

- Bitbucket quản lý tài khoản và nhóm.
- LDAP xác nhận password khi user đăng nhập.
- Có thể tạo user thủ công trong internal directory hoặc dùng tùy chọn **Copy users on login** để tạo tài khoản khi người dùng đăng nhập lần đầu.
- Group membership được quản lý tại Bitbucket.

Phù hợp khi doanh nghiệp chỉ muốn dùng LDAP làm authentication provider, còn quản trị user/group trong Bitbucket.

### 4.3. So sánh hai mô hình

| Tiêu chí | LDAP user/group management | Delegated LDAP authentication |
| --- | --- | --- |
| User profile source | LDAP | Bitbucket internal directory |
| Group membership source | LDAP | Bitbucket internal directory |
| Password verification | LDAP | LDAP |
| User/group edit trong Bitbucket | Không với directory read-only | Có trong internal directory |
| Đồng bộ user/group | Có | Không theo mô hình quản lý nội bộ |
| Copy user on login | Không phải mục tiêu chính | Có thể bật |
| Nơi offboarding | LDAP, sau đó kiểm tra Bitbucket grants | Bitbucket account/group và LDAP password state |
| Dùng khi | Tổ chức đã chuẩn hóa danh bạ doanh nghiệp | Chỉ muốn ủy quyền authentication |

**Đừng cấu hình hai mô hình chỉ để thử nghiệm trên cùng user/group mà không hiểu directory order và duplicate names.** Nếu user tồn tại ở nhiều directory, kết quả tìm kiếm và membership có thể phụ thuộc thứ tự.

## 5. Kết nối LDAP/Active Directory

### 5.1. Điều kiện tiên quyết

Trước khi thêm directory:

1. Có Bitbucket Admin được ủy quyền để cấu hình User Directories.
2. Xác định LDAP host/FQDN, port và network path từ tất cả Bitbucket nodes.
3. Có **bind account** chỉ đủ quyền đọc users, groups và memberships cần đồng bộ.
4. Biết Base DN, User DN, Group DN, schema attributes và membership model.
5. Có TLS certificate hợp lệ nếu dùng LDAPS/SSL.
6. Xác định user/group nào được đồng bộ bằng LDAP filters.
7. Kiểm tra license user count và group mapping trước khi cấp global access.
8. Có admin nội bộ dự phòng và phương án rollback nếu directory mới lỗi.

### 5.2. Các trường cấu hình quan trọng

| Trường | Ý nghĩa | Ví dụ minh họa |
| --- | --- | --- |
| Directory name | Tên nhận biết directory | Corporate Active Directory |
| Directory type | Loại schema | Microsoft Active Directory |
| Hostname | FQDN LDAP server | ad.example.internal |
| Port | Port LDAP/LDAPS | 389 hoặc 636 theo cấu hình |
| Use SSL | Dùng kết nối SSL/TLS | Bật khi đã cài trust certificate |
| Username / Bind DN | Account để Bitbucket query LDAP | cn=bb-reader,ou=service,dc=example,dc=com |
| Password | Mật khẩu bind account | Lưu trong cấu hình bảo mật, không ghi vào tài liệu |
| Base DN | Root DN cho truy vấn | dc=example,dc=com |
| Additional User DN | Nhánh tìm users | ou=Users |
| Additional Group DN | Nhánh tìm groups | ou=Groups |
| User schema | Username, display name, email attributes | uid, cn, mail tùy schema |
| Group schema | Group name và object class | cn, group tùy schema |
| Membership schema | Cách biểu diễn thành viên group | member, memberOf hoặc thuộc tính tương ứng |

Các giá trị trên **chỉ là ví dụ**. Không sao chép uid, cn, member hay Base DN từ một môi trường khác mà chưa xác minh schema của directory thật.

### 5.3. LDAP và LDAPS

Tài liệu Atlassian minh họa LDAP port 389 và port 636 cho SSL. Hãy chọn theo cấu hình LDAP thực tế:

- **LDAP thường:** kết nối không mã hóa ở tầng transport nếu không bật StartTLS; tránh dùng qua mạng không tin cậy.
- **LDAPS/SSL:** cần certificate chain được Bitbucket JVM trust; kiểm hostname, expiry và CA.
- **StartTLS:** chỉ dùng nếu cấu hình và version hỗ trợ đúng; không nhầm với tùy chọn Use SSL của giao diện.

Không vô hiệu hóa certificate validation để chữa lỗi TLS. Cập nhật truststore/certificate đúng quy trình của tổ chức.

### 5.4. Quyền của bind account

Bind account nên có quyền tối thiểu để:

- Bind tới LDAP.
- Read user records.
- Read group records và membership attributes.
- Đọc các thuộc tính cần cho incremental sync nếu bật.
- Truy cập Deleted Objects hoặc các vùng đặc biệt chỉ khi tính năng sync thực sự cần và đã được cấp đúng quyền.

Không cần dùng domain administrator chỉ vì Bitbucket cần đọc directory. Quyền thiếu có thể làm full/incremental sync thất bại hoặc không cập nhật group membership.

### 5.5. LDAP filters để giới hạn đồng bộ

LDAP filters giúp chỉ đồng bộ nhóm user/group cần cho Bitbucket, giảm dữ liệu thừa và thời gian tìm kiếm.

Ví dụ minh họa lọc hai group:

~~~ldap
(&(objectClass=group)(|(cn=bitbucket-users)(cn=commerce-developers)))
~~~

Filter thực tế phụ thuộc schema và naming convention của directory. Một Active Directory có thể dùng objectCategory, objectClass, sAMAccountName, memberOf; OpenLDAP có thể dùng các thuộc tính khác. **Kiểm tra bằng LDAP browser hoặc công cụ được IT phê duyệt** trước khi đưa filter vào production.

### 5.6. Cấu hình trong Bitbucket UI

Đường dẫn tổng quát:

~~~text
Bitbucket Data Center
  → Administration
  → Accounts
  → User Directories
  → Add Directory
  → Microsoft Active Directory / LDAP
  → nhập Server, LDAP schema, permissions và advanced settings
  → Test connection
  → Save
  → kiểm tra Directory order
~~~

Sau khi lưu:

1. Chờ đồng bộ hoàn tất.
2. Kiểm số lượng users/groups và một vài membership mẫu.
3. Kiểm user name/email có khớp tài khoản Bitbucket hiện hữu không.
4. Kiểm global Bitbucket access groups.
5. Thử login bằng test account.
6. Thử clone repository bằng quyền đã cấp.

## 6. LDAP permissions, synchronization và nested groups

### 6.1. Read Only

Với LDAP **Read Only**, user/group/membership được đọc từ directory server. Bitbucket không cho chỉnh sửa những dữ liệu đó trong màn hình quản trị ứng dụng; thay đổi phải thực hiện tại LDAP.

### 6.2. Read Only, with Local Groups

Một số cấu hình cho phép dùng **Read Only, with Local Groups**:

- Users, groups và memberships gốc từ LDAP vẫn chỉ được sửa ở LDAP.
- Admin có thể tạo group cục bộ trong internal directory.
- Có thể thêm LDAP users vào local groups để bổ sung cách cấp quyền riêng trong Bitbucket.

Mô hình này hữu ích khi enterprise directory quản lý user gốc, nhưng Bitbucket cần vài nhóm cục bộ cho quyền dự án. Cần đặt tên rõ ràng để phân biệt group LDAP và local group.

### 6.3. Synchronization

Bitbucket đồng bộ dữ liệu user/group từ external directory theo lịch cấu hình. Có thể dùng **incremental synchronization** để chỉ lấy thay đổi kể từ lần sync trước; một số thay đổi lớn hoặc lỗi membership có thể cần full synchronization.

Những yếu tố ảnh hưởng:

- Số users, groups và group memberships.
- LDAP search scope và filters.
- Base DN quá rộng.
- Nested groups và schema membership.
- Quyền đọc của bind account.
- Network latency và directory availability.
- Synchronization interval và cache.

Không giả định thay đổi group ở AD xuất hiện ngay lập tức trong Bitbucket. Hãy xác định sync interval, theo dõi logs và kiểm thời điểm group membership có hiệu lực.

### 6.4. Nested groups

Nested groups cho phép group nằm trong group khác. Ví dụ:

~~~text
bitbucket-users
  ├── commerce-developers
  │     ├── checkout-team
  │     └── payment-team
  └── platform-engineers
~~~

Nếu bật nested group support:

- Xác minh LDAP/Crowd thực sự hỗ trợ nested groups.
- Kiểm tra parent và child groups được đồng bộ.
- Thử user thuộc child group nhận đúng quyền từ parent group.
- Kiểm tra hiệu năng sync khi có nhiều cấp nesting.
- Không tạo vòng lặp group membership.

Nested group không tự tạo permission. Nó chỉ cung cấp membership để Bitbucket đánh giá các grants đã cấu hình.

### 6.5. Cảnh báo về Manage User Status Locally

Tài liệu LDAP Bitbucket nêu tùy chọn **Manage User Status Locally** không hoạt động trong Bitbucket và không nên bật. Không dựa vào tùy chọn này để deactivate một user LDAP đang hoạt động; hãy thay đổi trạng thái ở directory nguồn và kiểm chứng đồng bộ.

## 7. Directory order và nhiều directory

### 7.1. Directory order ảnh hưởng gì?

Bitbucket tìm users/groups theo thứ tự các directories trong **User Directories**:

- Directory đứng trước được tìm trước.
- Khi có thay đổi user/group, ứng dụng chỉ ghi vào directory đầu tiên mà ứng dụng có quyền thay đổi.
- Nếu nhiều directories chứa username/group name trùng nhau, thứ tự có thể ảnh hưởng identity được tìm thấy và membership hiệu lực.

Ví dụ:

~~~text
Order 1: Internal Directory
Order 2: Corporate LDAP
Order 3: Contractor LDAP
~~~

Nếu an.nguyen tồn tại ở cả Internal và Corporate LDAP, thứ tự directory cần được thiết kế có chủ đích. Không tạo duplicate usernames để rồi trông chờ Bitbucket tự gộp hồ sơ đúng.

### 7.2. Quy tắc đặt tên

- Tránh trùng usernames giữa internal và external directories.
- Tránh group names trùng nhau nếu membership khác nhau.
- Dùng prefix thể hiện nguồn, ví dụ ad-, crowd-, local-, khi tổ chức có nhiều nguồn.
- Ghi rõ directory owner và source of truth.
- Không đổi username của nhân viên đang có PR, commit, access tokens hoặc audit records mà chưa đánh giá tác động.

### 7.3. Aggregating và non-aggregating membership

Khi kết nối nhiều directories, Bitbucket có thể dùng hai cách tính group memberships:

| Cách | Ý nghĩa | Rủi ro cần kiểm tra |
| --- | --- | --- |
| **Aggregating membership** | Gộp memberships từ các directories phù hợp | Xóa khỏi một group có thể cần xóa khỏi nhiều directory records |
| **Non-aggregating membership** | Membership lấy theo directory/identity precedence được mô tả | User có thể còn membership ở directory khác |

Tài liệu hiện hành nêu aggregating membership được dùng mặc định ở một số cài đặt mới; với Crowd multi-directory, scheme cũng có thể được cấu hình. Thay đổi scheme có thể ảnh hưởng authorization và thao tác thêm/xóa user khỏi group. **Không đổi membership scheme trên production mà chưa chạy ma trận test.**

### 7.4. Thứ tự và trạng thái user

Với nhiều directories, Bitbucket có thể kiểm tra trạng thái active/inactive của user trong directory có độ ưu tiên cao nhất nơi user được tìm thấy. Nếu cùng username nằm ở nhiều nơi, một bản ghi inactive ở directory ưu tiên có thể ảnh hưởng login dù một bản ghi khác còn active.

Giải pháp:

1. Dọn duplicate usernames/groups trước khi kết nối nhiều directory.
2. Xác định directory priority.
3. Kiểm user status và memberships theo từng nguồn.
4. Thử cả login, global access và project/repository authorization.
5. Ghi rõ nơi có quyền ghi và nơi chỉ đọc.

## 8. Khi nào dùng Jira Data Center làm user directory?

Bitbucket Data Center có thể kết nối tới **Atlassian Jira Data Center** để delegate user/group management và authentication. Kết nối này là **read-only** từ phía Bitbucket: users/groups được quản lý ở Jira server, không sửa trong Bitbucket.

**Không dùng Jira Software Cloud để quản lý users/groups của Bitbucket Data Center** theo hướng dẫn này. Jira Cloud và Jira Data Center là hai mô hình khác nhau.

### 8.1. Khi phù hợp

- Tổ chức đã có Jira Data Center và muốn dùng user/group chung.
- Quy mô/độ phức tạp directory ở mức phù hợp.
- Đã có Jira admins và Bitbucket System Admin phối hợp.
- Không cần Crowd để hợp nhất nhiều directory phức tạp.

### 8.2. Quy trình tổng quát

1. Jira administrator cho phép Bitbucket kết nối thông qua Jira User Server/application connection theo tài liệu Jira tương ứng.
2. Khai báo tên ứng dụng và credential giữa hai ứng dụng.
3. Giới hạn kết nối theo IP/CIDR của Bitbucket instance.
4. Trong Bitbucket, mở **Administration → Accounts → User Directories → Add Directory → Atlassian Jira**.
5. Nhập Jira URL, application name/password theo cấu hình đã tạo ở Jira.
6. Test connection, save và đặt directory order.
7. Tạo/định nghĩa các groups dành cho Bitbucket trong Jira.
8. Gán global Bitbucket permissions cho groups phù hợp.

### 8.3. Group bitbucket-users

Atlassian hướng dẫn có thể dùng group như bitbucket-users để kiểm soát ai được sử dụng Bitbucket. User phải thuộc group này hoặc được gán Bitbucket global permission phù hợp.

Ví dụ:

~~~text
Jira Data Center:
  bitbucket-users
    ├── commerce-developers
    ├── platform-engineers
    └── security-auditors

Bitbucket:
  bitbucket-users       → Global Bitbucket User
  commerce-developers   → Project COM / Write
  platform-engineers   → Project PLAT / Write
  security-auditors    → Project COM / Read
~~~

Group mapping chỉ là thiết kế; cần tạo các group và grants thật trong đúng sản phẩm. Đừng nhầm việc user có tài khoản Jira với quyền Bitbucket.

**Lưu ý về group nền:** ví dụ trên giả định các nhóm vai trò là thành viên của `bitbucket-users` thông qua nested groups được hỗ trợ, hoặc mỗi nhóm vai trò cũng được cấp global Bitbucket User trực tiếp. Nếu directory không hỗ trợ nested groups, hãy cấp global login access cho từng nhóm cần đăng nhập hoặc quản lý membership bằng cách khác đã kiểm chứng. Chỉ gán Project Write cho `commerce-developers` không tự làm cho thành viên của nhóm đăng nhập được.

## 9. Khi nào dùng Atlassian Crowd?

**Crowd** là framework quản lý identity/access cho nhiều web applications và user directories. Bitbucket Data Center có thể kết nối Crowd để dùng user/group management, authentication và authorization.

### 9.1. Crowd phù hợp khi

- Tổ chức có nhiều ứng dụng web cần cùng nguồn danh tính.
- Có nhiều loại directories và muốn hợp nhất trong Crowd.
- Cần centralized user/group management.
- Cần SSO giữa các ứng dụng tích hợp Crowd.

### 9.2. Kết nối Bitbucket với Crowd

Quy trình tổng quát:

1. Trong Crowd, tạo application entry cho Bitbucket.
2. Giới hạn IP address/CIDR được phép kết nối.
3. Tạo application name/password riêng, bảo vệ credential.
4. Trong Bitbucket, mở **Administration → Accounts → User Directories → Add Directory → Atlassian Crowd**.
5. Nhập Crowd server URL, application name/password.
6. Test connection và save.
7. Đặt directory order.
8. Chọn group mapping và cấp global/project/repository permissions trong Bitbucket.

Crowd directories được Bitbucket sử dụng ở chế độ **Read Only**: sửa users/groups/memberships ở Crowd, không sửa chúng từ Bitbucket.

### 9.3. Crowd SSO

Crowd có thể cung cấp SSO cho các ứng dụng được cấu hình làm client. Tài liệu Bitbucket nêu:

- Bitbucket directory cần được cấu hình để dùng Crowd SSO.
- Crowd application cần cho phép **generate user tokens**.
- Shared domain/cookie scope của các ứng dụng phải được cấu hình đúng.
- shared/bitbucket.properties có thể cần thuộc tính plugin.auth-crowd.sso.enabled=true theo hướng dẫn phiên bản.

Ví dụ thuộc tính:

~~~properties
# Chỉ áp dụng khi dùng Crowd SSO và đúng phiên bản được hỗ trợ.
plugin.auth-crowd.sso.enabled=true
~~~

Đây là cấu hình cấp instance; thay đổi cần admin, backup và rolling maintenance phù hợp. Không thêm thuộc tính này nếu chỉ dùng Crowd làm directory mà không triển khai Crowd SSO.

## 10. SAML SSO cho Bitbucket Data Center

### 10.1. SAML SSO là gì?

**SAML 2.0** cho phép Bitbucket (Service Provider — SP) chuyển người dùng tới IdP để xác thực. Sau khi user đăng nhập và IdP xác nhận, IdP gửi SAML response/assertion về Bitbucket.

~~~mermaid
sequenceDiagram
    participant U as Người dùng
    participant B as Bitbucket Data Center
    participant I as Identity Provider
    participant D as User Directory
    U->>B: Mở Bitbucket
    B->>I: Redirect tới IdP theo SAML
    I->>U: Password / MFA / Conditional Access
    U->>I: Hoàn tất xác thực
    I-->>B: SAML Response / Assertion
    B->>B: Kiểm chữ ký, issuer, audience, thời hạn
    B->>D: Resolve username và user status
    D-->>B: User + group memberships
    B->>B: Kiểm global/project/repo permissions
    B-->>U: Cấp phiên nếu hợp lệ và có quyền
~~~

### 10.2. Phiên bản và IdP

Tài liệu **SSO for Atlassian Data Center** mô tả tính năng SAML cho **Bitbucket Data Center 7.12 trở lên**. Atlassian Support ghi chú với Bitbucket **trước 7.14** cần cài SSO app từ Marketplace; từ **7.14 trở lên** tính năng được bundle cùng sản phẩm. Với phiên bản cũ hơn hoặc bản Server, tính năng/SSO app có thể khác; kiểm tra release notes và app tương ứng.

SSO app hỗ trợ IdP triển khai **SAML 2.0 Web Browser SSO Profile** với HTTP POST binding. Atlassian nêu các IdP từng được kiểm thử gồm Microsoft Entra ID/Azure AD, ADFS, Okta, OneLogin và PingIdentity; IdP khác có thể dùng được nếu đáp ứng chuẩn và cấu hình tương thích.

### 10.3. SSO chỉ xử lý authentication

Atlassian nêu rõ SSO for Data Center chỉ xử lý **authentication**. Application access và authorization vẫn cần được cấu hình trong user directory và/hoặc Bitbucket.

Vì vậy:

- SAML login thành công không tự thêm user vào bitbucket-users.
- SAML assertion không tự cấp Project Write hoặc Repository Admin.
- User phải được nhận diện trong directory trước khi đăng nhập, trừ khi JIT provisioning được bật và hoạt động đúng.
- SAML group claims không được coi là thay thế LDAP/Crowd group synchronization nếu chưa có cơ chế mapping được hỗ trợ.

## 11. Chuẩn bị SAML: username, certificate và URL

### 11.1. Chọn username ổn định

Bitbucket cần ánh xạ SAML identity tới username đã biết trong user directory. Atlassian yêu cầu NameID/username mapping tương ứng với username của người dùng trong ứng dụng.

Ví dụ:

~~~text
LDAP username : an.nguyen
IdP NameID    : an.nguyen
Bitbucket user: an.nguyen
~~~

Nếu IdP gửi email an.nguyen@example.com trong khi Bitbucket directory chỉ có username an.nguyen, SSO có thể thất bại vì không tìm được user. Đừng đổi username mapping theo email nếu chưa kiểm tra toàn bộ accounts và integrations.

### 11.2. Các thông số SAML

| Thông số | Nguồn | Vai trò |
| --- | --- | --- |
| SSO Issuer / IdP Entity ID | IdP | Xác định IdP mà Bitbucket tin cậy |
| IdP SSO URL | IdP | URL chuyển trình duyệt tới IdP |
| X.509 signing certificate | IdP | Kiểm chữ ký SAML response/assertion |
| Username mapping / NameID | IdP và directory schema | Ánh xạ danh tính tới Bitbucket username |
| Assertion Consumer Service (ACS) URL | Bitbucket | Endpoint nhận SAML response |
| Audience URL / SP Entity ID | Bitbucket | Xác định SP đích của assertion |
| Sign request certificate (nếu dùng) | Bitbucket | Cho IdP xác minh request do SP gửi |

**Không điền giá trị giả vào production.** Lấy URL/certificate từ màn hình Authentication methods và metadata thật của IdP. Không dán private key vào tài liệu, ticket hoặc chat.

### 11.3. Nơi cấu hình

Đường dẫn tổng quát:

~~~text
Bitbucket Data Center
  → Administration
  → Accounts
  → Authentication methods
  → Add configuration
  → SAML single sign-on
  → nhập issuer, SSO URL, X.509 certificate, username mapping
  → lấy ACS URL và Audience URL từ Bitbucket
  → cấu hình IdP tương ứng
  → Save configuration
~~~

Tên menu có thể khác theo phiên bản hoặc SSO app. Với Bitbucket, tài liệu Atlassian chỉ rõ đường dẫn **Administration → Accounts → Authentication methods**.

### 11.4. Các điều kiện bảo mật

- Dùng **HTTPS** cho Bitbucket base URL và IdP endpoints.
- Đồng bộ thời gian giữa Bitbucket nodes và IdP bằng NTP; SAML assertion có thời hạn.
- Xác minh certificate chain, expiry và lịch rotation.
- Đảm bảo assertion được ký theo yêu cầu của Bitbucket/SSO app.
- Giới hạn user/group được phép truy cập application ở IdP.
- Kiểm username mapping và case sensitivity.
- Kiểm ACS URL/Audience URL chính xác, kể cả context path và reverse proxy.
- Không bật SSO primary cho toàn bộ users trước khi có fallback đã kiểm chứng.

## 12. JIT provisioning và directory synchronization

### 12.1. JIT provisioning

Một số cấu hình SSO cho phép **Create users on login to the application**. Khi bật JIT, người dùng có thể được tạo/cập nhật tự động khi đăng nhập SSO lần đầu.

JIT có thể giúp giảm thao tác tạo account trước, nhưng:

- JIT không tự cấp global Bitbucket User permission trừ khi cấu hình/workflow tương ứng cho phép.
- JIT không tự cấp Project/Repository permissions.
- JIT không tự đảm bảo group membership được đồng bộ như LDAP/Crowd.
- Username mapping sai có thể tạo identity không đúng kỳ vọng hoặc khiến login thất bại.
- Cần xác định user nào được phép sử dụng ứng dụng tại IdP.

### 12.2. SAML và LDAP có thể phối hợp

Một mô hình phổ biến:

~~~text
Active Directory:
  source of users and groups

Bitbucket:
  LDAP directory → synchronize users/groups
  Global permissions → grant bitbucket-users
  Project/repository permissions → map AD groups

IdP:
  SAML SSO → authenticate browser login
  MFA / Conditional Access → identity policy
~~~

LDAP cung cấp danh tính và memberships; SAML xử lý browser authentication; Bitbucket permissions xử lý authorization. Ba lớp bổ trợ nhau.

### 12.3. Không nhầm group claims với group sync

Một IdP có thể gửi thuộc tính group trong SAML assertion. Nhưng không mặc định Bitbucket sẽ tạo group, lưu group membership hoặc cấp project permission từ claim đó. Hãy dùng mô hình directory/group integration được Atlassian hỗ trợ và kiểm tra user/group thật trong Bitbucket trước khi áp policy.

## 13. SSO fallback và phòng ngừa lockout

### 13.1. Rủi ro

Nếu SAML là primary authentication và IdP/metadata/certificate bị cấu hình sai, người dùng có thể bị chuyển tới login endpoint không hoạt động và không vào được form login nội bộ. Nếu tất cả admin cũng bị khóa, việc sửa cấu hình trở nên khó khăn.

### 13.2. Kế hoạch fallback

Trước khi bật SSO:

1. Giữ một tài khoản quản trị khẩn cấp có owner và credential được quản lý an toàn.
2. Kiểm tài khoản này không phụ thuộc vào cùng IdP đang thay đổi.
3. Cấu hình **Authentication Fallback** theo tài liệu Atlassian đúng phiên bản.
4. Thử đường dẫn fallback trên môi trường staging/sandbox.
5. Ghi rõ người có quyền bật/tắt fallback và điều kiện sử dụng.
6. Sau bảo trì, tắt fallback để khôi phục chính sách SSO dự kiến.
7. Lưu log và audit mỗi lần dùng.

### 13.3. Authentication fallback với SSO for Atlassian Data Center

Atlassian Support mô tả cơ chế fallback cho SSO app từ phiên bản 7.12 trở lên. Cấu hình có thể được kiểm tra qua REST endpoint:

~~~text
GET /rest/authconfig/1.0/sso
~~~

Khi đã được phê duyệt, admin có thể dùng phương thức **PATCH** tới endpoint trên để bật enable-authentication-fallback theo hướng dẫn:

~~~json
{
  "enable-authentication-fallback": true
}
~~~

Đường dẫn login fallback được mô tả:

~~~text
/login?auth_fallback
~~~

Đây là **quy trình khẩn cấp dành cho admin**, không phải endpoint cho người dùng thông thường. Phải:

- Xác thực đúng base URL/context path và phiên bản.
- Dùng REST client/credential manager an toàn, không ghi password vào shell history hoặc ticket.
- Chỉ bật trong maintenance window.
- Theo dõi yêu cầu rolling restart/cache nếu KB áp dụng cho phiên bản đó.
- Tắt fallback ngay sau khi sửa xong SSO.

Không sửa trực tiếp database để tắt SSO theo các SQL không được hỗ trợ. Dùng REST/API và runbook chính thức.

## 14. SSO web khác Git, SSH và REST API

SAML SSO cho trình duyệt không tự tạo Git SSH key hoặc HTTP access token. Người dùng có thể đăng nhập web thành công nhưng git clone, git fetch, git push hoặc REST API vẫn thất bại nếu credential/method không hợp lệ.

| Kênh | Cơ chế cần kiểm tra |
| --- | --- |
| Browser login | SAML SSO / Crowd SSO / directory authentication |
| Git over SSH | SSH public key, user association, SSH access policy |
| Git over HTTPS | HTTP access token/password method được hỗ trợ theo version và policy |
| REST API | HTTP access token, OAuth/plugin auth hoặc phương thức được instance hỗ trợ |
| CI service account | Bot identity, scoped token, permission, expiry và rotation |

Nếu SAML là primary authentication và instance bật CAPTCHA, Atlassian cảnh báo các HTTP Basic requests (ví dụ REST hoặc Git HTTPS) có thể bị khóa sau nhiều lần nhập sai password. Vì vậy cần test riêng Git/API authentication, không kết luận mọi thứ đã hoạt động chỉ từ browser login.

## 15. Nhóm người dùng và quyền Bitbucket

### 15.1. Group không tự tạo quyền

Một group chỉ là tập user. Quyền phát sinh khi group được gán vào:

1. **Global permissions:** cho phép đăng nhập và một số quyền quản trị instance.
2. **Project permissions:** cấp Read/Write/Create repository/Admin trong project.
3. **Repository permissions:** cấp Read/Write/Admin riêng cho repo.
4. **Branch permissions:** giới hạn thao tác trên branch/tag sau khi user có quyền repo.

### 15.2. Mẫu group mapping

| Group từ directory | Global permission | Project / Repository grant | Mục đích |
| --- | --- | --- | --- |
| bitbucket-users | Bitbucket User | Không tự có repo access | Được phép đăng nhập |
| bb-project-creators | Project Creator | Theo dự án được giao | Tạo project |
| commerce-developers | Bitbucket User qua group nền | Project COM / Write | Phát triển Commerce |
| commerce-auditors | Bitbucket User qua group nền | Project COM / Read | Audit |
| payment-maintainers | Bitbucket User qua group nền | payment-service / Admin | Quản trị repo |
| bb-app-admins | Admin | Quyền quản trị toàn instance | Quản trị ứng dụng |
| bb-sysadmins | System Admin | Quyền hệ thống | Vận hành hạ tầng |

Các group names là ví dụ. Quyền phải được gán trong Bitbucket Global permissions, Project permissions hoặc Repository permissions; **SAML login hoặc LDAP group sync không tự tạo các grants này**.

### 15.3. Global Bitbucket access

Global **Bitbucket User** là điều kiện để một user có thể đăng nhập vào Bitbucket. Một user có trong LDAP/Jira/Crowd nhưng chưa được cấp global access vẫn không thể sử dụng ứng dụng.

Thông thường:

~~~text
Global permissions:
  Group: bitbucket-users
  Permission: Bitbucket User

Project permissions:
  Group: commerce-developers
  Project: COM
  Permission: Write

Repository permissions:
  Group: payment-maintainers
  Repository: payment-service
  Permission: Admin
~~~

### 15.4. Group membership và permission inheritance

Nếu commerce-developers có Project Write trong COM, các thành viên nhận quyền đó trên repositories thuộc project. Nếu user thuộc nhiều groups, quyền có thể được cấp từ nhiều nguồn. Vì vậy audit cần kiểm:

- Direct user grants.
- Group grants ở global scope.
- Project permissions.
- Repository-specific entries.
- Branch permissions/exemptions.
- Membership từ nested groups và các directories trùng tên.

Không dùng group all-employees để cấp Write vào project có mã nguồn nhạy cảm.

## 16. License count và global access

Bitbucket Data Center tính user có quyền global **Bitbucket User** trở lên vào số người dùng được cấp quyền ứng dụng. User tồn tại trong LDAP nhưng không có global Bitbucket access không nhất thiết tiêu thụ license seat.

Nếu directory sync đưa hàng nghìn user vào Bitbucket, **đừng cấp Bitbucket User cho toàn bộ directory** nếu chỉ 200 người cần sử dụng Bitbucket.

Quy trình:

1. Tạo group ứng dụng bitbucket-users ở nguồn directory.
2. Chỉ thêm nhân viên thực sự cần Bitbucket.
3. Đồng bộ group vào Bitbucket.
4. Gán global Bitbucket User cho group.
5. Theo dõi user count và license limit.
6. Kiểm user có nhận Bitbucket access từ group khác/direct grant hay không.

Atlassian FAQ nêu nếu vượt license limit, Bitbucket có thể cảnh báo và sau grace period có thể ngăn users push commits cho tới khi số người được cấp quyền phù hợp hoặc license được nâng. Không đợi đến khi team không push được mới kiểm user count.

## 17. Thiết kế group theo vai trò

### 17.1. Quy tắc đặt tên

Đặt tên thể hiện phạm vi và mục đích:

~~~text
bb-users
bb-global-admins
bb-project-creators
proj-com-developers
proj-com-auditors
repo-payment-maintainers
repo-payment-release
~~~

Tránh group names mơ hồ như admins, developers, users nếu không biết chúng thuộc global, project hay repository scope.

### 17.2. Một group nên có một mục đích rõ

- bb-users: đủ điều kiện đăng nhập.
- proj-com-developers: quyền Write trong project COM.
- proj-com-auditors: quyền Read trong project COM.
- repo-payment-maintainers: quyền Admin trên payment-service.
- bb-global-admins: global Admin.

Không gộp developer, release operator và admin vào cùng một group nếu trách nhiệm và quyền khác nhau.

### 17.3. Group từ directory và local groups

Nếu LDAP là read-only:

- Group gốc phải được tạo/quản lý tại LDAP.
- Bitbucket có thể dùng **Read Only, with Local Groups** trong trường hợp cần group bổ sung nội bộ.
- Local group nên có prefix local- hoặc tên khác biệt rõ.
- Không cố sửa group LDAP từ Bitbucket UI.

### 17.4. Nested group

Nếu AD group nesting được bật:

~~~text
bitbucket-users
  ├── engineering
  │     ├── commerce-developers
  │     └── platform-developers
  └── security
        └── source-auditors
~~~

Hãy kiểm nested group sync thực tế trước khi dựa vào parent group để cấp global permission. Nếu child membership không được đồng bộ, user có thể không nhận quyền login hoặc project.

## 18. Onboarding: nhân viên mới vào nhóm

**Bối cảnh:** lan.tran gia nhập nhóm Checkout và cần đọc/ghi repository checkout-api.

### Quy trình

1. HR/IT tạo account trong AD/LDAP và đặt trạng thái active.
2. Thêm user vào bitbucket-users và commerce-developers.
3. Chờ Bitbucket directory sync hoặc chạy đồng bộ theo quy trình được duyệt.
4. Kiểm tra user và group membership xuất hiện trong Bitbucket.
5. Đảm bảo bitbucket-users có global Bitbucket User permission.
6. Đảm bảo commerce-developers có Project COM / Write.
7. User đăng nhập qua SAML SSO.
8. User thử clone repository bằng SSH key hoặc HTTP token theo policy.
9. Tạo feature branch và PR; xác minh branch restrictions/merge checks.
10. Reviewer xác nhận đúng quyền và team owner ghi nhận onboarding hoàn tất.

### Acceptance criteria

~~~text
Directory user active             : PASS
Directory group membership        : PASS
Bitbucket sync                    : PASS
Global Bitbucket User             : PASS
SAML browser login                : PASS
Project COM Write                 : PASS
Repository checkout-api access    : PASS
Protected main direct push        : DENIED
Feature branch push               : ALLOWED
PR workflow                       : PASS
~~~

## 19. Offboarding: nhân viên nghỉ việc hoặc chuyển nhóm

### 19.1. Không chỉ xóa tài khoản

Offboarding cần xử lý đồng thời:

- Deactivate user trong directory nguồn.
- Gỡ user khỏi bitbucket-users hoặc group phù hợp.
- Đồng bộ thay đổi vào Bitbucket.
- Rà direct global/project/repository grants.
- Thu hồi SSH keys, HTTP access tokens và credentials cá nhân theo chính sách.
- Chuyển quyền sở hữu repository, hooks, service integrations hoặc automation nếu cần.
- Rà pull requests, approvals, deployment responsibilities và access keys.
- Kiểm audit logs và ghi ticket hoàn tất.

### 19.2. Chuyển nhóm khác với nghỉ việc

Nếu user chuyển từ Payments sang Checkout:

1. Gỡ khỏi payment-developers.
2. Thêm vào commerce-developers.
3. Chờ group sync.
4. Kiểm quyền hiệu lực ở cả hai project.
5. Xem direct repo grants có còn cấp Write/Admin trong Payments không.
6. Chuyển reviewer/PR ownership và rotate credentials nếu cần.

Nếu user rời công ty, deactivate account tại directory nguồn và thu hồi toàn bộ grants/tokens liên quan.

## 20. Bảo mật khi kết nối directory và SSO

### 20.1. Directory connection

- Dùng TLS/LDAPS và certificate chain hợp lệ.
- Bind account có quyền đọc tối thiểu.
- Giới hạn Base DN và LDAP filters.
- Không sync toàn bộ directory nếu chỉ một nhóm nhỏ dùng Bitbucket.
- Kiểm tra sync interval, nested groups và directory order.
- Bảo vệ bind credentials trong cấu hình và hệ điều hành.

### 20.2. SAML SSO

- Bật HTTPS ở cả Bitbucket và IdP.
- Kiểm issuer, audience, ACS URL và username mapping.
- Yêu cầu chữ ký SAML theo cấu hình bảo mật được hỗ trợ.
- Theo dõi certificate expiry và rotation.
- Đồng bộ clock/NTP.
- Test login/logout/session behavior.
- Cấu hình MFA/Conditional Access ở IdP.
- Có fallback admin và runbook lockout recovery.

### 20.3. Permissions

- Chỉ group cần thiết nhận global Bitbucket User.
- Không cấp Global Admin/System Admin cho developer thông thường.
- Project Write dùng cho nhóm phát triển; repository Admin cho owner phù hợp.
- Branch restrictions bảo vệ main và release/*.
- Merge checks và review policy kiểm soát PR.
- Rà group membership định kỳ và khi thay đổi tổ chức.

## 21. Kiểm thử trước khi bật SSO/directory trên production

| Kịch bản | Kết quả mong muốn |
| --- | --- |
| LDAP host sai | Test connection fail rõ, chưa thay directory hiện tại |
| LDAP certificate hết hạn/không trust | TLS connection fail, cảnh báo được xử lý |
| Bind account thiếu quyền | Sync hoặc query fail; xác định quyền cần bổ sung |
| Base DN quá rộng | Thời gian sync/login tăng; thu hẹp scope |
| User có trong LDAP nhưng không global access | Không login được vào Bitbucket |
| User thuộc bitbucket-users | Login được nếu sync và global grant đúng |
| User SAML NameID không khớp username | Login fail; sửa mapping trước rollout |
| SAML certificate không khớp | Assertion verification fail |
| IdP MFA chưa hoàn tất | Login bị từ chối theo policy |
| User có SSO nhưng không có project permission | Login thành công, repo access bị từ chối |
| Group membership thay đổi | Sau sync, permission hiệu lực thay đổi đúng |
| Nested group | Child user nhận quyền nếu membership sync đúng |
| Duplicate username trong nhiều directories | Phát hiện precedence/identity collision |
| Directory order thay đổi | Không đổi identity hoặc membership ngoài dự kiến |
| Directory unavailable | Có hành vi outage/recovery đã xác định |
| SAML primary config sai | Admin dùng fallback được theo runbook |
| Git SSH sau SSO | SSH key vẫn xác thực theo policy |
| Git HTTPS sau SSO | Token/credential hợp lệ, không phụ thuộc browser cookie |
| License count vượt | Alert trước khi ảnh hưởng push |
| Offboarding user | Không còn global/project/repo access và credentials được thu hồi |

## 22. Bài thực hành 1: thiết kế LDAP group mapping

**Mục tiêu:** thiết kế group từ directory và ánh xạ tới quyền Bitbucket.

### Bối cảnh

Tổ chức có:

~~~text
Active Directory
  bitbucket-users
  commerce-developers
  commerce-auditors
  payment-maintainers
~~~

Yêu cầu:

- Thành viên bitbucket-users được phép đăng nhập.
- commerce-developers có Write trong project COM.
- commerce-auditors có Read trong project COM.
- payment-maintainers có Admin trên repository payment-service.
- Không cấp global Admin cho các nhóm trên.

### Bài làm mẫu

| Group | Directory | Bitbucket grant |
| --- | --- | --- |
| bitbucket-users | AD/LDAP | Global Bitbucket User |
| commerce-developers | AD/LDAP | Project COM / Write |
| commerce-auditors | AD/LDAP | Project COM / Read |
| payment-maintainers | AD/LDAP | Repository payment-service / Admin |

### Bước kiểm tra

1. Đồng bộ users/groups từ AD vào Bitbucket.
2. Xác minh membership của một user thử nghiệm.
3. Gán global permission cho bitbucket-users.
4. Gán project/repository grants theo bảng.
5. Kiểm tra một user developer đăng nhập và push feature branch.
6. Kiểm tra auditor chỉ đọc.
7. Kiểm tra maintainer chỉ có Admin ở repo cần thiết.
8. Kiểm tra direct grants và group grants không cấp thừa quyền.

## 23. Bài thực hành 2: mô phỏng SAML SSO pilot

**Mục tiêu:** xác định cấu hình SAML cần thiết và kiểm tra username mapping.

### Chuẩn bị

- Bitbucket Data Center sandbox.
- IdP test application.
- User lab.dev đã tồn tại trong Bitbucket user directory.
- Global Bitbucket User permission đã cấp cho user.
- Admin dự phòng và fallback runbook.

### Bước thực hiện

1. Tạo SAML application ở IdP.
2. Lấy IdP issuer, SSO URL và X.509 signing certificate.
3. Trong Bitbucket mở **Administration → Accounts → Authentication methods**.
4. Tạo SAML configuration.
5. Nhập issuer, SSO URL, certificate và username mapping.
6. Copy ACS URL và Audience/Entity ID từ Bitbucket sang IdP.
7. Đảm bảo IdP NameID trả lab.dev khớp username trong directory.
8. Assign test user cho SAML application ở IdP.
9. Kiểm HTTPS, clock sync và signed assertion.
10. Thử login từ trình duyệt và xem logs nếu thất bại.
11. Xác nhận project/repository permissions vẫn được đánh giá riêng.
12. Thử fallback theo runbook và tắt fallback sau khi kiểm tra.

### Kết quả mong muốn

~~~text
SAML response signature          : VALID
Issuer / Audience / ACS          : MATCH
NameID / Bitbucket username      : MATCH
User exists in directory         : YES
Global Bitbucket User            : YES
Browser SSO                      : SUCCESS
Project permission               : evaluated separately
Repository permission            : evaluated separately
Fallback path                    : tested by admin
~~~

## 24. Bài thực hành 3: LDAP + SAML + permissions

**Mục tiêu:** chứng minh ba thành phần phối hợp đúng.

~~~text
AD / LDAP:
  user = lab.dev
  group = bitbucket-users
  group = commerce-developers

Bitbucket directory:
  user/group sync enabled

SAML IdP:
  NameID = lab.dev
  MFA = required

Bitbucket permissions:
  bitbucket-users → Global Bitbucket User
  commerce-developers → Project COM / Write
  main → Prevent changes without a pull request
~~~

Kiểm tra:

1. Đăng nhập web qua SAML.
2. Kiểm tra group membership trong Bitbucket.
3. Xác nhận user được cấp quyền Project COM / Write.
4. Push feature branch.
5. Thử direct push vào main trong sandbox; phải bị chặn nếu restriction đã bật.
6. Tạo PR và xác nhận merge checks/review workflow.
7. Dùng tài khoản không thuộc bitbucket-users; login phải bị từ chối.
8. Gỡ user khỏi group, chờ sync, kiểm quyền được thu hồi đúng.

## 25. Troubleshooting: lỗi directory, SSO và group permissions

| Triệu chứng | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| LDAP connection timeout | DNS, firewall, route hoặc port sai | Kiểm từ tất cả Bitbucket nodes tới LDAP host |
| LDAP invalid credentials | Bind DN/password sai hoặc account disabled | Kiểm bind account và quyền đọc |
| SSL handshake error | Certificate/CA/hostname mismatch | Cập nhật truststore và certificate chain |
| User không xuất hiện sau sync | User filter, Base DN hoặc schema sai | Kiểm filter, DN và attributes |
| Group không được đồng bộ | Group filter hoặc membership schema sai | Kiểm Group Object Filter và membership attributes |
| Nested group không hoạt động | Directory chưa hỗ trợ hoặc full sync chưa hoàn tất | Kiểm cấu hình nested groups và full sync |
| User tồn tại nhưng không login | Thiếu global Bitbucket User | Gán global access cho user/group |
| User login được nhưng không thấy repo | Project/repository permission thiếu | Kiểm grants và group membership |
| SAML báo user does not exist | NameID không khớp username hoặc directory chưa có user | Đồng bộ/provision user và sửa username mapping |
| SAML invalid issuer | IdP issuer khác cấu hình Bitbucket | Đồng bộ issuer ở hai phía |
| SAML invalid audience | SP Entity ID/Audience URL sai | Copy đúng Audience URL từ Bitbucket |
| SAML invalid signature | Certificate không đúng/expired hoặc assertion không ký | Cập nhật signing certificate và IdP signing policy |
| SAML request expired | Clock lệch | Đồng bộ NTP ở Bitbucket nodes và IdP |
| SSO login loop | Base URL, reverse proxy, domain/cookie hoặc IdP config | Kiểm HTTPS/base URL/context path và logs |
| Tất cả admin bị khóa | SAML primary config lỗi, chưa có fallback | Dùng auth_fallback theo KB và sửa config |
| Crowd SSO không hoạt động | User token generation chưa được phép hoặc domain mismatch | Kiểm Crowd app options và SSO domains |
| Jira directory không cho sửa group | Kết nối read-only | Sửa group tại Jira Data Center |
| Group change không có hiệu lực | Sync interval/cache hoặc membership scheme | Kiểm directory sync và effective membership |
| User trùng tên ở nhiều directories | Directory order và duplicate identities | Loại duplicate hoặc sửa directory precedence |
| License exceeded | Quá nhiều users nhận global access | Rà group bitbucket-users và global grants |
| Git HTTPS fail dù SAML web login thành công | Credential Git/API không đúng | Dùng auth method/token được hỗ trợ |
| SSH clone fail | SSH key chưa đăng ký hoặc SSH access bị tắt | Kiểm SSH key và instance SSH configuration |
| Offboarded user vẫn có quyền | Direct grants, group khác hoặc directory sync chưa hoàn tất | Audit tất cả memberships/grants và revoke credentials |

### Trình tự chẩn đoán

~~~text
1. Xác định Bitbucket version và loại SSO app.
2. Kiểm user directory order và trạng thái connection.
3. Kiểm user có tồn tại trong directory.
4. Kiểm username/NameID mapping.
5. Kiểm group membership sau synchronization.
6. Kiểm global Bitbucket User permission.
7. Kiểm project/repository/branch grants.
8. Kiểm SAML issuer, ACS, audience, certificate, signature và time.
9. Kiểm Bitbucket logs và IdP sign-in logs.
10. Nếu bị lockout, dùng fallback đã phê duyệt.
11. Kiểm Git SSH/HTTPS/API riêng với browser SSO.
12. Ghi root cause, user/group affected và hành động khôi phục.
~~~

## 26. Câu hỏi tự kiểm tra

1. **Authentication khác authorization thế nào?** Authentication xác minh danh tính; authorization xác định quyền thao tác.
2. **External directory có thể quản lý những gì?** Authentication, authorization data, user profiles và group membership theo mô hình kết nối.
3. **Internal directory là gì?** Kho users/groups được Bitbucket quản lý nội bộ và bật sẵn khi cài đặt.
4. **Kết nối LDAP có tự cho user login không?** Không; cần global Bitbucket access permission.
5. **LDAP full user/group management khác delegated LDAP authentication thế nào?** Một mô hình dùng LDAP quản lý user/group; mô hình kia giữ user/group ở internal directory và chỉ ủy quyền xác thực mật khẩu.
6. **External directory read-only có thể sửa user trong Bitbucket không?** Không; phải sửa ở nguồn directory.
7. **Read Only, with Local Groups có ích gì?** Cho phép thêm local groups để gắn LDAP users vào nhóm cục bộ.
8. **Vì sao dùng LDAP filter?** Giới hạn số user/group được đồng bộ và giảm dữ liệu thừa.
9. **LDAP Base DN là gì?** Root DN làm gốc cho các truy vấn directory.
10. **Khi nào cần LDAPS?** Khi cần mã hóa kết nối LDAP và đã cấu hình certificate trust.
11. **Bind account cần quyền gì?** Bind và read các user/group/membership attributes cần thiết.
12. **Directory order ảnh hưởng gì?** Thứ tự tìm users/groups và directory đầu tiên có quyền ghi.
13. **Có nên trùng username giữa nhiều directories không?** Tránh vì có thể gây identity precedence và membership sai.
14. **Nested groups là gì?** Group có thể là thành viên của group khác.
15. **Nested groups có tự tạo quyền Bitbucket không?** Không; chỉ cung cấp membership để grants được đánh giá.
16. **Jira Cloud có dùng làm user directory cho Bitbucket Data Center theo hướng dẫn này không?** Không; tài liệu yêu cầu Jira Data Center.
17. **Crowd cung cấp gì?** Quản lý identity, authentication/authorization và SSO cho ứng dụng tích hợp.
18. **SAML SSO xử lý phần nào?** Authentication.
19. **SAML login thành công có tự cấp Project Write không?** Không.
20. **NameID cần khớp gì?** Username trong Bitbucket application/user directory theo mapping.
21. **ACS URL do ai cung cấp?** Bitbucket Service Provider.
22. **Audience/Entity ID dùng làm gì?** Xác định SP mà assertion dành cho.
23. **X.509 certificate dùng để làm gì?** Xác minh chữ ký SAML.
24. **JIT provisioning là gì?** Tạo/cập nhật user khi login SSO nếu bật.
25. **JIT có tự cấp repository permissions không?** Không.
26. **Vì sao cần NTP?** SAML assertions có thời hạn và kiểm tra thời gian.
27. **Authentication fallback giải quyết gì?** Cho admin đường login nội bộ khi SAML primary bị lỗi.
28. **Vì sao Git SSH có thể vẫn fail sau khi SSO web thành công?** SSH key/SSH access được xác thực riêng.
29. **Global Bitbucket User có nghĩa là được đọc mọi repository không?** Không; project/repository permissions vẫn cần.
30. **Khi offboarding cần kiểm gì ngoài directory account?** Global access, group memberships, direct grants, tokens, SSH keys và integrations.

## 27. Checklist triển khai danh bạ, SSO và group permissions

**Kiến trúc danh tính**

- [ ] Xác định đúng Bitbucket Data Center version và SSO app version.
- [ ] Xác định source of truth cho users, groups và membership.
- [ ] Chọn LDAP full management hay delegated authentication.
- [ ] Xác định có cần Jira Data Center hoặc Crowd không.
- [ ] Tránh dùng Jira Cloud như Jira directory cho Bitbucket Data Center.
- [ ] Kiểm directory order và duplicate usernames/groups.
- [ ] Xác định nested group support và membership aggregation scheme.

**LDAP / Crowd / Jira**

- [ ] Host, port, DNS, firewall và network path được kiểm tra.
- [ ] Bind account có quyền read tối thiểu.
- [ ] TLS/LDAPS certificate được trust và còn hạn.
- [ ] Base DN, user/group filters và schema attributes đã được xác minh.
- [ ] Directory sync thành công; số lượng user/group hợp lý.
- [ ] External read-only users/groups được chỉnh tại source directory.
- [ ] Global access được cấp qua group phù hợp.
- [ ] License count được kiểm soát.

**SAML SSO**

- [ ] IdP app đã tạo và chỉ assign đúng users/groups.
- [ ] Issuer, SSO URL, X.509 certificate chính xác.
- [ ] ACS URL và Audience URL copy từ Bitbucket.
- [ ] NameID mapping khớp Bitbucket username.
- [ ] User tồn tại trong directory hoặc JIT được cấu hình đúng.
- [ ] HTTPS, NTP, signing certificate và assertion signature được kiểm tra.
- [ ] MFA/Conditional Access được cấu hình ở IdP.
- [ ] Browser SSO pilot thành công.
- [ ] Authentication fallback đã được thử và có owner.
- [ ] Fallback được tắt lại sau maintenance.

**Group permissions**

- [ ] bitbucket-users chỉ chứa user cần đăng nhập.
- [ ] Global/project/repository permissions được gán qua groups có mục đích rõ.
- [ ] Group grants không cấp quá rộng.
- [ ] Project inheritance và repository-specific exceptions được rà.
- [ ] Branch permissions và merge checks bảo vệ branches quan trọng.
- [ ] Git SSH/HTTPS/API được kiểm tra riêng với browser SSO.

**Vòng đời và audit**

- [ ] Onboarding có bước sync, global access, project grants và Git credentials.
- [ ] Chuyển nhóm có bước gỡ quyền cũ và cấp quyền mới.
- [ ] Offboarding deactivates source account và thu hồi Bitbucket grants.
- [ ] SSH keys, HTTP tokens, access keys và service credentials được kiểm kê.
- [ ] Có lịch review group membership và global admins.
- [ ] Có log/audit evidence và người chịu trách nhiệm xử lý ngoại lệ.

## 28. Tổng kết và tài liệu tham khảo

Để kết nối danh bạ, SSO và phân quyền nhóm trên Bitbucket Data Center, hãy:

1. **Chọn source of truth** cho user/group và hiểu bốn chức năng identity.
2. **Chọn đúng mô hình LDAP**: LDAP quản lý user/group hoặc LDAP chỉ xác thực.
3. **Cấu hình external directory an toàn**: TLS, bind account tối thiểu, Base DN, filters, schema, sync và directory order.
4. **Dùng Crowd hoặc Jira Data Center** khi mô hình quản trị tập trung cần thiết; nhớ external directory read-only và cần global Bitbucket access riêng.
5. **Cấu hình SAML SSO** với username mapping chính xác, issuer, ACS, audience, certificate, HTTPS và clock sync.
6. **Tách SSO khỏi authorization**: group membership và Bitbucket global/project/repository/branch permissions vẫn cần được gán.
7. **Giữ fallback và kiểm thử pilot** để tránh khóa admin.
8. **Quản lý vòng đời** từ onboarding tới offboarding, bao gồm tokens/SSH keys và license count.

### Tài liệu Atlassian chính thức đã đối chiếu

1. [External user directories — Bitbucket Data Center 10.4](https://confluence.atlassian.com/bitbucketserver104/external-user-directories-1822591459.html) — bốn chức năng user management, LDAP/Jira/Crowd, multiple directories và global access.
2. [Connect to an LDAP directory — Bitbucket Data Center 10.4](https://confluence.atlassian.com/bitbucketserver104/connect-to-an-ldap-directory-1822591464.html) — LDAP sync, filters, authentication, server settings, schema và read-only modes.
3. [Delegate authentication to an LDAP directory](https://confluence.atlassian.com/bitbucketserver/delegate-authentication-to-an-ldap-directory-776640402.html) — LDAP authentication trong khi Bitbucket giữ user/group management.
4. [Connect Bitbucket to Crowd — Bitbucket Data Center 10.5](https://confluence.atlassian.com/bitbucketserver105/connect-bitbucket-to-crowd-1904481105.html) — Crowd application, directory order, read-only, nested groups và SSO.
5. [Delegate user management to Jira — Bitbucket Data Center 11.0](https://confluence.atlassian.com/bitbucketserver/delegate-user-management-to-jira-776640400.html) — Jira Data Center directory, read-only, bitbucket-users và group access.
6. [SAML single sign-on for Atlassian Data Center applications](https://confluence.atlassian.com/enterprise/saml-single-sign-on-for-atlassian-data-center-applications-857050705.html) — SAML 2.0, IdP, ACS, audience, NameID, JIT và fallback guidance.
7. [How to enable auth_fallback functionality when using SSO in Bitbucket Data Center](https://support.atlassian.com/bitbucket-data-center/kb/how-to-enable-auth_fallback-functionality-when-using-sso-in-bitbucket-data-center/) — fallback URL, REST flag và quy trình khôi phục.
8. [How to configure SAML SSO for Bitbucket Data Center with Okta](https://support.atlassian.com/bitbucket-data-center/kb/how-to-configure-saml-sso-for-bitbucket-data-center-with-okta/) — ví dụ cấu hình IdP và Bitbucket.
9. [Bitbucket Data Center FAQ](https://confluence.atlassian.com/bitbucketserver/faq-776640880.html) — license users và tác động khi vượt user limit.
10. [Bitbucket Data Center release notes](https://confluence.atlassian.com/bitbucketserver/bitbucket-data-center-and-server-release-notes-872139866.html) — version history; Bitbucket Data Center 11.0 phát hành ngày 08/12/2026.

*Lưu ý phiên bản và vận hành:* Bài được biên soạn theo tài liệu Atlassian đối chiếu **tháng 12/2026**. Một số trang user directory đang hiển thị bản 10.4/10.5, trong khi tài liệu SSO là tài liệu Enterprise latest và Jira directory có trang 11.0. Menu, schema và tùy chọn có thể khác giữa các version. Bitbucket Server đã kết thúc hỗ trợ; bài tập trung **Bitbucket Data Center**. Không đưa bind passwords, SAML private keys, recovery credentials hoặc dữ liệu nhân sự thật vào bài lab. Thay đổi directory order, sync filters, SAML primary mode, global permissions hay group memberships trên production cần change approval, pilot, fallback và kế hoạch khôi phục.

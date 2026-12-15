# Ánh xạ danh tính, nhóm và quyền sau khi di chuyển

Khi chuyển project và repository sang một Bitbucket Data Center instance mới, Git data và pull request metadata có thể đã được import thành công nhưng người dùng vẫn không đăng nhập được, group grants không còn hiệu lực hoặc một tài khoản khác nhận nhầm quyền. Nguyên nhân thường nằm ở **identity mapping**: migration tool không chuyển toàn bộ user directory; quyền project/repository được ánh xạ theo username; group definitions và memberships phải được target directory cung cấp; global permissions và branch permissions cần được rà soát riêng.

Bài học này hướng dẫn cách chuẩn bị user directory ở target, ánh xạ username, đồng bộ groups, kiểm tra directory priority, khôi phục global/project/repository/branch permissions và xác minh quyền hiệu lực sau migration. Mục tiêu là bảo đảm đúng người dùng truy cập đúng workspace/project/repository, reviewer có thể tiếp tục review pull request, developer có thể push theo branch policy và service accounts/CI integrations hoạt động bằng credential được cấp lại an toàn.

Nội dung thuộc chương **Di chuyển** của mô-đun **COLLABORATION_BITBUCKET**. Trong quy trình cộng tác trên Bitbucket, danh tính và quyền kiểm soát ai có thể đọc repository, tạo branch, push commit, review/approve pull request, thay đổi merge checks, cấu hình Pipelines và phát hành phần mềm theo nhóm.

> **Phạm vi:** Tập trung vào migration giữa các triển khai **Bitbucket Server/Bitbucket Data Center tự quản lý** bằng công cụ Data Center Migration và các quy trình cấu hình directory của Bitbucket Data Center. Tài liệu migration được đối chiếu với Bitbucket Data Center 10.4. Tên menu và hành vi có thể thay đổi theo phiên bản; kiểm tra tài liệu đúng phiên bản nguồn/đích. Không đưa mật khẩu, private key, access token hoặc secret thật vào mapping file, script hay tài liệu kiểm thử.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích khác biệt giữa authentication, authorization, user management và group membership.
2. Hiểu giới hạn của Data Center Migration đối với users, groups, permissions và credentials.
3. Chuẩn bị source/target dùng cùng user directory trước khi import.
4. Lập identity mapping dựa trên username và phát hiện username collision.
5. Kiểm tra group definitions, group membership, directory priority và membership aggregation.
6. Phân biệt global permissions, project permissions, repository permissions và branch permissions.
7. Xác định quyền nào được import và quyền nào phải tái tạo.
8. Khôi phục group grants và kiểm tra quyền hiệu lực trên target.
9. Xử lý service accounts, access keys, HTTP access tokens và integration credentials.
10. Thiết kế positive/negative tests cho login, clone, push, branch protection và pull request.
11. Xử lý lỗi permission không được import, user không tồn tại, group không khớp và duplicate identities.
12. Lập biên bản nghiệm thu danh tính/quyền với owner, evidence và exception rõ ràng.

## 2. Bốn thành phần của hệ thống danh tính

Bitbucket dùng user directory và các permission settings để xác định ai có thể đăng nhập và thao tác trên tài nguyên. Bốn thành phần cần phân biệt:

| Thành phần | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Authentication** | Người gửi request là ai? | Xác thực username/password qua LDAP, Crowd hoặc internal directory |
| **Authorization** | Người đó được phép làm gì? | Có quyền Read/Write/Admin trên project/repository hay không |
| **User management** | Ai tạo, cập nhật, vô hiệu hóa account? | Quản lý user profile trong LDAP/Crowd hoặc Bitbucket internal directory |
| **Group membership** | User thuộc những nhóm nào? | Thành viên của developers, reviewers hoặc release-managers |

Các chức năng này có liên quan nhưng không phải một. Một user có thể được LDAP xác thực thành công nhưng vẫn không có quyền truy cập Bitbucket nếu chưa được cấp global access. Một user có thể tồn tại ở target nhưng không thuộc group mà permission grant của repository đang tham chiếu.

### 2.1. Ví dụ

User **linh.nguyen** xác thực thành công qua LDAP. Tuy nhiên:
- User không thuộc group **payments-developers** ở target.
- Repository **payments-api** chỉ cấp Write cho group đó.
- User không có direct repository permission.

Kết quả: login thành công nhưng không thể push vào repository. Đây là lỗi authorization/group synchronization, không phải lỗi authentication.

### 2.2. Nguồn danh tính

Bitbucket Data Center có internal user directory và có thể kết nối tới các external directories như:
- LDAP/Active Directory.
- Atlassian Crowd.
- Jira applications trong các cấu hình được hỗ trợ.
- Nhiều directories cùng lúc.

External directory có thể cung cấp user authentication, account management, group membership hoặc một phần các chức năng này tùy cấu hình. Phải xác định chính xác directory nào là nguồn sự thật của users và groups trước khi migrate.

## 3. Data Center Migration chuyển gì về users và permissions?

Tài liệu Bitbucket Data Center 10.4 nêu rõ:
- **Users không được migrate** như một bản sao user directory.
- Project/repository permissions được export/import.
- Permission grants cho user được match theo **username**.
- Project/repository group permissions cũng nằm trong danh sách entity được hỗ trợ.
- Nếu user không tồn tại ở target, permission tương ứng có thể không được migrate và import job sẽ ghi warning.
- Nếu source và target dùng các user directories khác nhau, cùng một username có thể đại diện cho hai người khác nhau; khi đó quyền có thể được cấp nhầm.

Atlassian khuyến nghị source và target kết nối **cùng user directory trước khi migration**.

### 3.1. Permission data được import

| Phạm vi | Loại permission được liệt kê trong migration |
| --- | --- |
| Project | User access |
| Project | Group access |
| Project | Public access |
| Project | Default permission |
| Repository | User access |
| Repository | Group access |
| Repository | Public access |

### 3.2. Những phần phải xử lý riêng

Migration tool không thay thế việc chuẩn bị directory và không chuyển mọi loại permission/settings. Các mục cần rà soát riêng gồm:
- User accounts và user directory contents.
- Group definitions và current memberships.
- Global permissions.
- Branch permissions.
- Access keys và HTTP access tokens.
- Merge checks, merge strategies và branching model.
- Default reviewers/default tasks.
- Webhooks và credentials của integrations.
- Plugin-specific roles hoặc data.

Không coi việc permission grant được import là bằng chứng rằng user/group đã tồn tại, active và có membership đúng ở target.

### 3.3. Vì sao username là khóa mapping quan trọng?

Ví dụ source có:
- Username: **alex.tran**
- Display name: Alex Tran
- Email: alex.tran@example.com

Target có một user khác cũng mang username **alex.tran**, nhưng account thuộc một nhân viên khác hoặc directory khác. Vì migration match permission theo username, permission có thể gắn với user không đúng.

Email và display name giúp đối chiếu, nhưng không thay thế quy tắc username matching của migration tool. Phải xác minh identity thật qua directory owner và HR/IdP source-of-truth.

## 4. Chuẩn bị identity inventory

Trước migration, tạo inventory có một dòng cho mỗi username và group quan trọng.

### 4.1. User mapping

Các trường nên có:

| Trường | Mục đích |
| --- | --- |
| Source username | Username tại instance nguồn |
| Source directory | Internal, LDAP, Crowd hoặc directory ID |
| Target username | Username được resolve ở target |
| Target directory | Directory mà target resolve account |
| Immutable identity reference | Object GUID/immutable ID từ IdP nếu có |
| Display name | Hỗ trợ đối chiếu con người |
| Email | Hỗ trợ kiểm tra, không dùng thay username key |
| Active status | User có thể đăng nhập hay không |
| License status | Có nằm trong giới hạn license hay không |
| Owner | Nhóm xác nhận account mapping |
| Mapping result | MATCH / MISSING / COLLISION / REVIEW |

Không export mật khẩu hoặc secret vào mapping inventory.

### 4.2. Group mapping

Với mỗi group, ghi:
- Source group name.
- Source directory.
- Target group name.
- Target directory.
- Membership source.
- User count.
- Group owner.
- Group purpose.
- Permissions đang được group nhận.
- Mapping status và exception.

Group name có thể trùng giữa các directories. Khi có nhiều directories, phải kiểm tra directory priority và membership aggregation vì chúng ảnh hưởng đến group resolution và effective membership.

### 4.3. Permission inventory

Lập inventory theo từng phạm vi:

| Scope | Cần ghi nhận |
| --- | --- |
| Global | Admin/System Admin, user access và các quyền toàn instance |
| Project | Admin/Write/Read grants theo user/group/public/default |
| Repository | Admin/Write/Read grants theo user/group/public |
| Branch | Branch patterns và push/merge restrictions |
| Pull request | Reviewer rules, approvals, merge checks |
| Integrations | Service accounts, webhook credentials, build users |

Global permissions và branch permissions cần kiểm tra riêng vì không nằm trong danh sách project/repository permissions mà Data Center Migration tool công bố.

## 5. Kết nối user directory ở target

### 5.1. Ưu tiên cùng directory

Trước khi import:
1. Xác định source đang kết nối directory nào.
2. Xác nhận target có thể kết nối cùng directory hoặc một bản sao đồng bộ có identity tương đương.
3. Kiểm tra directory URL, bind account, TLS certificate và network access.
4. Xác minh user/group search filters.
5. Đồng bộ users/groups.
6. So username, group name và immutable identity references.
7. Kiểm tra directory order nếu target có nhiều directories.
8. Chỉ import sau khi các identity collisions quan trọng đã được giải quyết.

Dùng cùng directory giúp giảm rủi ro username mapping sai. Nếu buộc phải chuyển sang directory khác, cần một identity mapping được owner phê duyệt và kiểm thử trước.

### 5.2. Kết nối LDAP

Bitbucket Data Center hỗ trợ LDAP/Active Directory theo cấu hình được tài liệu hóa. Trong giao diện quản trị:
1. Đăng nhập bằng System Administrator.
2. Mở **Administration → User Directories**.
3. Chọn **Add Directory**.
4. Chọn loại directory LDAP/Active Directory phù hợp.
5. Nhập host/port, bind DN, credential và search base.
6. Cấu hình user schema, group schema và membership schema.
7. Chọn quyền directory phù hợp, ví dụ Read Only nếu LDAP là nguồn quản lý.
8. Lưu và thực hiện đồng bộ theo hướng dẫn phiên bản.
9. Kiểm tra users/groups được resolve đúng.

Không đặt bind password vào file mapping hoặc repository. Dùng secret store và giới hạn quyền đọc cấu hình.

### 5.3. Read Only và Read Only with Local Groups

Khi dùng LDAP, quyền directory ảnh hưởng nơi có thể quản lý users/groups:
- **Read Only:** users, groups và memberships được lấy từ LDAP; thay đổi phải thực hiện ở directory server.
- **Read Only, with Local Groups:** dữ liệu LDAP vẫn chỉ đọc, nhưng có thể tạo local groups và thêm LDAP users vào các local groups theo hỗ trợ của cấu hình.

Chọn mô hình dựa trên governance của tổ chức. Không cố thay đổi membership trong Bitbucket nếu LDAP là nguồn authoritative và directory được cấu hình read-only.

### 5.4. Directory order và duplicate names

Khi kết nối nhiều directories:
- Directory order quyết định thứ tự tìm user/group.
- Nếu username hoặc group name trùng, Bitbucket cần resolve đúng identity theo directory order và membership configuration.
- Một số cấu hình dùng aggregating membership; một số dùng non-aggregating membership.
- Aggregating membership được bật mặc định trong các installation mới theo tài liệu external directories.
- Thay đổi membership aggregation có thể ảnh hưởng authorization và cách cập nhật memberships.

Không đổi directory order hoặc membership aggregation ngay trong cutover nếu chưa có test, vì một thay đổi nhỏ có thể thay đổi quyền hiệu lực trên nhiều repository.

## 6. Đồng bộ groups và membership

### 6.1. Group grants không tự tạo ra group membership

Migration có thể mang theo project/repository permission grant cho group. Tuy nhiên, target vẫn phải resolve được group đó và membership của group phải đúng.

Ví dụ:
- Repository **payments-api** cấp Write cho **payments-developers**.
- Target import được permission grant.
- Group **payments-developers** chưa tồn tại hoặc chưa được sync.
- Người dùng thuộc team Payments không nhận được Write.

Vì vậy, đồng bộ groups trước import và kiểm tra lại sau import.

### 6.2. Quy trình group synchronization

1. Lập danh sách groups được dùng trong permission inventory.
2. Xác định source directory của từng group.
3. Xác nhận target directory có group tương ứng.
4. So sánh group names và membership counts.
5. Kiểm tra nested groups nếu tổ chức sử dụng.
6. Thực hiện full sync hoặc directory synchronization theo cách được hỗ trợ.
7. Đối chiếu sample users trong từng group.
8. Kiểm tra các group quan trọng có đúng owner và members.
9. Sau import, xác minh group permission grants trên project/repository.

### 6.3. Membership aggregation

Với nhiều directories, Bitbucket có thể tính effective memberships theo hai chế độ:
- **Aggregating:** kết hợp memberships từ các directories theo cơ chế được hỗ trợ.
- **Non-aggregating:** xử lý memberships theo directory/user resolution và thứ tự tương ứng.

Việc thêm user vào group hoặc xóa user khỏi group có thể tác động tới một hoặc nhiều directories tùy chế độ. Vì vậy:
- Ghi lại chế độ hiện tại ở source.
- Giữ target nhất quán nếu dùng cùng directory.
- Không đổi chế độ trong migration nếu không có lý do và test.
- Kiểm tra user thuộc nhiều groups trùng tên.
- Test quyền hiệu lực bằng account thật hoặc test accounts.

## 7. Global, project, repository và branch permissions

### 7.1. Global permissions

Global access là điều kiện để user có thể truy cập Bitbucket. Việc user tồn tại trong LDAP/Crowd không tự động cấp quyền login vào Bitbucket.

Sau migration:
- Kiểm tra global permissions.
- Recreate các global groups/admin roles nếu cần.
- Xác nhận system administrators và administrators.
- Kiểm tra user access theo license.
- Không cấp quyền Admin rộng để giải quyết tạm lỗi login.

### 7.2. Project permissions

Project permissions kiểm soát quyền trên project và thường được cấp theo user hoặc group:
- Read/Browse để xem project/repository.
- Write để đóng góp mã theo policy.
- Admin để quản lý project settings và access.

Data Center Migration hỗ trợ project permission grants theo user, group, public và default permission trong danh sách entity của phiên bản 10.4. Tuy nhiên, target cần resolve đúng users/groups.

### 7.3. Repository permissions

Repository permissions áp dụng cụ thể cho repository:
- Read: clone/fetch và đọc source theo quyền.
- Write: push branch theo branch policy.
- Admin: quản lý repository settings và permissions.

Sau import, đối chiếu:
- Direct user grants.
- Group grants.
- Public/default access.
- Project-level access và repository-level access.
- Service account access.

### 7.4. Branch permissions

Branch permissions là lớp bảo vệ quan trọng cho branch như main/release:
- Hạn chế ai được push.
- Hạn chế ai được merge.
- Áp dụng theo branch pattern.
- Phối hợp với pull request approvals và merge checks.

Branch permissions không nằm trong danh sách settings được Data Center Migration tool chuyển. Cần export/snapshot cấu hình theo phương pháp quản trị được duyệt và tạo lại trên target.

### 7.5. Effective access

Không chỉ đọc một dòng permission rồi kết luận user có quyền. Effective access phụ thuộc:
- Global access.
- Project permissions.
- Repository permissions.
- Group membership.
- Branch restrictions.
- Merge checks và PR policies.
- Public/default permissions.
- App/plugin-specific authorization.

Hãy test thao tác thật bằng user đại diện cho từng role.

## 8. Identity mapping trước import

### 8.1. Ma trận đối chiếu

Ví dụ mapping giả lập:

| Source username | Target resolved username | Group | Expected permission | Kết quả |
| --- | --- | --- | --- | --- |
| **an.nguyen** | **an.nguyen** | payments-readers | Read | MATCH |
| **binh.tran** | **binh.tran** | payments-developers | Write | MATCH |
| **chi.le** | Không tìm thấy | payments-admins | Admin | MISSING |
| **dev.bot** | dev.bot nhưng khác directory identity | ci-service-users | Write | COLLISION |
| **release.bot** | **release.bot** | release-managers | Write | REVIEW |

Đây là dữ liệu minh họa. Không dùng email hoặc display name để tự động gán quyền khi username/identity chưa được xác minh.

### 8.2. Phân loại mapping

- **MATCH:** source và target resolve đúng cùng identity.
- **MISSING:** user/group chưa tồn tại ở target.
- **COLLISION:** cùng username/group name nhưng identity khác.
- **INACTIVE:** account bị vô hiệu hóa hoặc không còn hợp lệ.
- **REVIEW:** cần owner/security xác nhận.
- **EXCEPTION APPROVED:** được chấp thuận không chuyển quyền hoặc chuyển theo mapping mới.

Không import khi còn collision có thể dẫn đến cấp nhầm quyền cho người khác.

### 8.3. Username changes

Nếu tổ chức đổi username trong migration:
- Không tự giả định migration tool sẽ map theo email.
- Xác định mapping source username → target username bằng quy trình được hỗ trợ.
- Kiểm tra tác động tới PR authors/reviewers, commit attribution và permission grants.
- Giữ evidence mapping và owner approval.
- Test trên staging với một nhóm users đại diện.

Nếu cần giữ lịch sử và quyền ổn định, ưu tiên duy trì username ổn định qua migration.

## 9. Quy trình trước khi import

### 9.1. Chuẩn bị source

1. Export user/group/permission inventory.
2. Ghi lại directory configuration và directory order.
3. Xác định source of truth cho từng user/group.
4. Liệt kê groups được dùng trong project/repository permissions.
5. Snapshot global/project/repository/branch permissions.
6. Xác định service accounts, access keys và HTTP tokens.
7. Đánh dấu users inactive và duplicate usernames.
8. Freeze các thay đổi identity/group membership trong migration window hoặc lập quy trình đối chiếu thay đổi.

### 9.2. Chuẩn bị target

1. Kết nối cùng user directory nếu có thể.
2. Nếu dùng directory mới, đồng bộ accounts/groups theo mapping đã duyệt.
3. Kiểm tra directory order và duplicate names.
4. Kiểm tra user/group resolution.
5. Cấp global access cho các administrator và pilot users.
6. Xác nhận license capacity.
7. Tạo local groups cần thiết nếu kiến trúc dùng local groups.
8. Xác minh target không có username collision.
9. Chạy test login và group membership.
10. Chỉ sau khi identity readiness đạt mới thực hiện import.

### 9.3. Kiểm soát thay đổi

Trong thời gian migration:
- Không đổi username tùy tiện.
- Không rename/delete groups đang được permission grants tham chiếu.
- Không thay directory order.
- Không thay membership aggregation.
- Không đổi LDAP filters hoặc group schema.
- Nếu bắt buộc thay đổi, ghi change ticket và chạy reconciliation trước/sau.

## 10. Quy trình sau import

### 10.1. Kiểm tra import messages

Đọc import job messages để tìm:
- User không tồn tại ở target.
- Permission không thể map.
- Group không resolve được.
- Project/repository permission warnings.
- Name collisions.
- Các entity bị bỏ qua.

Không bỏ qua warning chỉ vì job state là completed.

### 10.2. Đối chiếu permission grants

Với mỗi project/repository quan trọng:
1. So source permission inventory với target.
2. Kiểm tra user grants.
3. Kiểm tra group grants.
4. Kiểm tra public/default permissions.
5. Kiểm tra user/group resolution.
6. Kiểm tra branch permissions đã recreate.
7. Kiểm tra merge checks và default reviewers.
8. Ghi mọi exception và owner chấp thuận.

### 10.3. Tạo lại global permissions

Vì global access không nằm trong danh sách project/repository permission migration, cần:
- Cấp quyền login cho user/group được duyệt.
- Cấp System Admin cho số lượng tối thiểu người cần thiết.
- Cấp Admin theo vai trò vận hành.
- Kiểm tra user access và license.
- Xác minh service accounts có đúng quyền.

### 10.4. Tạo lại branch permissions và merge policy

- Khôi phục branch patterns như main, release/* và hotfix/*.
- Khôi phục push/merge restrictions.
- Khôi phục merge checks theo policy.
- Khôi phục default reviewers/default tasks.
- Test PR thiếu approval hoặc build status.
- Test push trực tiếp vào protected branch bị chặn.
- Ghi config diff làm evidence.

## 11. Service accounts, access keys và tokens

Migration tool không chuyển access keys và HTTP access tokens theo danh sách settings không được migrate. Cần xử lý credential riêng.

### 11.1. Service accounts

Lập inventory:
- Username/service identity.
- Owner team.
- Purpose.
- Repository/project scope.
- Permission level.
- Authentication method.
- Credential expiry/rotation date.
- CI/webhook/integration dependency.

Không tạo service account dùng chung cho nhiều hệ thống nếu không có owner và scope rõ ràng.

### 11.2. Access keys và HTTP access tokens

Sau migration:
- Recreate hoặc reissue access keys theo policy.
- Tạo HTTP access tokens mới với scope tối thiểu.
- Cập nhật CI secrets/credential stores.
- Cập nhật webhook consumers và automation.
- Revoke credential cũ sau khi cutover được xác nhận.
- Không copy secret value từ source vào tài liệu hoặc Git.

### 11.3. SSH keys và automation

Kiểm tra user SSH keys, repository/project access keys và automation credentials theo cơ chế đang sử dụng. Nếu credential không được migration hỗ trợ, cấp lại và test clone/push từ runner hoặc máy test. Xác minh fingerprint và owner trước khi thu hồi key cũ.

## 12. Các tình huống thường gặp

### 12.1. User login được nhưng không thấy repository

Nguyên nhân có thể:
- User không thuộc group target.
- Group không tồn tại hoặc chưa sync.
- Permission grant không được import.
- Project/repository visibility hoặc public/default permissions khác.
- User bị resolve từ directory ưu tiên khác.

Cách xử lý:
1. Xác minh user identity và directory.
2. Kiểm tra group membership thực tế.
3. Kiểm tra project/repository permission grant.
4. So import warning.
5. Test bằng user khác trong cùng group để khoanh vùng.

### 12.2. Permission được cấp cho nhầm người

Nguyên nhân:
- Cùng username ở hai directories.
- Target username đã thuộc account khác.
- Directory order khác source.
- Mapping dựa vào display name/email thay vì identity reference.

Cách xử lý:
- Dừng cấp quyền tiếp theo.
- Xác định đúng identity từ directory owner.
- Rà soát toàn bộ permissions có thể bị ảnh hưởng.
- Sửa mapping theo change procedure.
- Chạy lại negative/positive tests.
- Ghi incident và evidence.

### 12.3. Group grant tồn tại nhưng không có ai được quyền

Nguyên nhân:
- Group chưa được sync.
- Group name khác source.
- Membership chưa được đồng bộ.
- User nằm trong directory khác với group.
- Aggregation mode hoặc directory priority khác.

Cách xử lý:
- So group inventory.
- Chạy synchronization theo hướng dẫn directory.
- Kiểm tra membership resolution.
- Xác nhận user có global access.
- Kiểm tra quyền hiệu lực bằng account test.

### 12.4. User tồn tại nhưng không đăng nhập được

Nguyên nhân:
- External directory authentication chưa hoạt động.
- User inactive.
- User chưa được cấp global access.
- LDAP bind/search/filter/schema sai.
- User bị license limit hoặc account mapping sai.

Cách xử lý:
- Kiểm tra authentication riêng với authorization.
- Kiểm tra global permissions.
- Kiểm tra directory logs và sync status.
- Kiểm tra license usage.
- Không cấp Admin để xử lý lỗi login.

### 12.5. Developer clone được nhưng không push được

Nguyên nhân:
- User chỉ có Read.
- Group Write không được resolve.
- Branch permission chặn push.
- SSH/HTTP credential thuộc account khác.
- Repository access token đã hết hạn hoặc không được tạo lại.

Cách xử lý:
- Kiểm tra account thực tế được xác thực.
- Kiểm tra repository/project Write grants.
- Kiểm tra branch restrictions.
- Kiểm tra credential scope/expiry.
- Test push trên branch test.

### 12.6. PR merge bị chặn sau migration

Nguyên nhân:
- Merge checks hoặc branch permissions không được migrate.
- Default reviewers không được migrate.
- Build status integration chưa hoạt động.
- User reviewer không có access.
- Group reviewers chưa được sync.

Cách xử lý:
- Recreate merge policy.
- Kiểm tra reviewer defaults.
- Kiểm tra CI build status/webhook.
- Test PR với đủ/thiếu approval.
- Không nới lỏng branch protection production chỉ để hoàn tất cutover.

## 13. Ma trận kiểm thử danh tính và quyền

Chạy các phép thử có ghi trên repository/project test được phê duyệt.

| ID | Actor | Phép thử | Kết quả mong đợi |
| --- | --- | --- | --- |
| **T01** | LDAP user hợp lệ | Login target | Thành công |
| **T02** | User chưa có global access | Login/đọc Bitbucket | Không được cấp quyền truy cập |
| **T03** | User từ directory ưu tiên | Resolve username | Đúng identity |
| **T04** | Duplicate username test | Kiểm tra mapping | Collision được phát hiện và xử lý |
| **T05** | Group member | Resolve memberships | Membership đúng theo directory |
| **T06** | Group không tồn tại | Kiểm tra permission grant | Warning/exception được phát hiện |
| **T07** | User inactive | Login | Bị từ chối theo policy |
| **T08** | User Read | Clone repository | Thành công |
| **T09** | User Read | Push branch | Bị từ chối |
| **T10** | User Write | Push feature branch | Thành công nếu branch policy cho phép |
| **T11** | User không có repo access | Clone private repo | Bị từ chối |
| **T12** | Project Admin | Thay project setting test | Thành công |
| **T13** | Repository Admin | Thay repository setting test | Thành công |
| **T14** | User thường | Thay permissions | Bị từ chối |
| **T15** | Developer | Push protected main | Bị chặn |
| **T16** | Developer | Merge PR thiếu approval | Bị chặn theo merge policy |
| **T17** | Developer | Merge PR build failed | Bị chặn nếu required build check được cấu hình |
| **T18** | Reviewer | Mở PR và approve | Hoạt động đúng quyền |
| **T19** | CI service account | Clone repo test | Thành công với scope tối thiểu |
| **T20** | CI service account | Push vào repo ngoài scope | Bị từ chối |
| **T21** | Webhook service | Gửi event test | Receiver xác thực và xử lý được |
| **T22** | User từ group đã sync | Truy cập repository | Đúng effective permission |
| **T23** | User từ group đã bị loại | Truy cập repository | Quyền bị thu hồi theo policy |
| **T24** | System Admin | Xem global settings | Chỉ tài khoản được duyệt có quyền |
| **T25** | Target administrator | Kiểm tra license usage | Không vượt giới hạn |
| **T26** | Migration owner | Review import messages | Không còn permission warning chưa xử lý |

## 14. Bài tập thực hành: chuyển nhóm Payments sang target

### 14.1. Bối cảnh

Công ty Acme chuyển project PAY từ Bitbucket Server sang Bitbucket Data Center:
- Source dùng LDAP directory corp-directory.
- Target cũng phải kết nối directory này.
- Project PAY có repository payments-api và payments-web.
- Groups gồm payments-readers, payments-developers, payments-admins, release-managers.
- payments-api/main được bảo vệ; developer không được push trực tiếp.
- CI dùng service account payments-ci.
- PR yêu cầu reviewer approval và build pass.

### 14.2. Nhiệm vụ

1. Lập inventory users/groups và directory order ở source.
2. Kết nối target với cùng LDAP directory.
3. Đồng bộ groups và xác minh membership.
4. Tạo mapping username và phát hiện duplicate identities.
5. Xác minh global access cho pilot users.
6. Preview/import project PAY.
7. Đọc import messages và xác minh group permission grants.
8. Tạo lại global permissions và branch permissions.
9. Tạo lại merge checks/default reviewers.
10. Reissue credential cho payments-ci.
11. Cập nhật webhook/CI secrets.
12. Test Read/Write/Admin và protected branch behavior.
13. Test PR approval/build checks.
14. Lập exception list và signoff.

### 14.3. Tiêu chí đạt

| Tiêu chí | Kết quả |
| --- | --- |
| User mapping | Mọi user quan trọng resolve đúng identity |
| Group mapping | Groups tồn tại và membership đúng |
| Global access | Pilot users đăng nhập theo policy |
| Project/repo grants | User/group/public grants khớp baseline |
| Branch permissions | Main/release branch được bảo vệ |
| Merge checks | Approval/build policy hoạt động |
| CI identity | Service account có scope tối thiểu và chạy được |
| Credentials | Không tái sử dụng secret không được hỗ trợ |
| Negative tests | User ngoài scope bị từ chối |
| Evidence | Có mapping report, permission diff và owner signoff |

## 15. Checklist trước khi ký nghiệm thu

**Directory và identity**
- [ ] Xác định source of truth cho users/groups.
- [ ] Source và target kết nối cùng directory nếu có thể.
- [ ] Directory order được ghi và so sánh.
- [ ] Duplicate usernames/group names đã được phát hiện.
- [ ] User mapping dựa trên username và identity reference.
- [ ] Target users active và không vượt license.
- [ ] Groups/memberships đã sync trước import.
- [ ] Membership aggregation không bị đổi ngoài kế hoạch.

**Permissions**
- [ ] Global permissions được kiểm tra/tái tạo.
- [ ] Project user/group permissions được đối chiếu.
- [ ] Repository user/group permissions được đối chiếu.
- [ ] Public/default permissions đúng.
- [ ] Branch permissions được tái tạo.
- [ ] Merge checks/default reviewers được tái tạo.
- [ ] Service accounts có quyền tối thiểu.

**Credentials và integrations**
- [ ] Access keys và HTTP access tokens được reissue nếu cần.
- [ ] CI secrets và webhook credentials được cập nhật.
- [ ] SSH/automation access được test.
- [ ] Jira/Application Links và integrations được kiểm tra.
- [ ] Không có secret trong mapping report hoặc logs.

**Kiểm thử và signoff**
- [ ] Positive/negative login tests đạt.
- [ ] Clone/fetch/push tests đạt.
- [ ] Protected branch và merge checks hoạt động.
- [ ] Import warnings đã được xử lý.
- [ ] Owner từng group/project xác nhận.
- [ ] Security/Platform ký nghiệm thu.
- [ ] Source và rollback window được giữ theo change plan.

## 16. Tài liệu Atlassian tham khảo

1. [Export and import projects and repositories — Bitbucket Data Center 10.4](https://confluence.atlassian.com/bitbucketserver104/export-and-import-projects-and-repositories-1822591900.html) — user mapping theo username, permissions được import, warnings khi user không tồn tại và dữ liệu/settings không được chuyển.
2. [External user directories — Bitbucket Data Center 10.4](https://confluence.atlassian.com/bitbucketserver104/external-user-directories-1822591459.html) — authentication, authorization, user management, group membership, multiple directories và membership aggregation.
3. [Connect to an LDAP directory — Bitbucket Data Center 10.4](https://confluence.atlassian.com/bitbucketserver104/connect-to-an-ldap-directory-1822591464.html) — kết nối LDAP, user/group schema, synchronization và directory configuration.
4. [Users and groups — Bitbucket Data Center 10.2](https://confluence.atlassian.com/bitbucketserver102/users-and-groups-1791787891.html) — internal directory, user/group administration và yêu cầu global access.
5. [Importing — Bitbucket Data Center 10.4](https://confluence.atlassian.com/bitbucketserver104/importing-1822591902.html) — import job status và warnings/errors.
6. [Troubleshooting, canceling and cleanup — Bitbucket Data Center 10.4](https://confluence.atlassian.com/bitbucketserver104/troubleshooting-canceling-and-cleanup-1822591904.html) — import warnings, errors và partial import.

## 17. Ghi nhớ

**Migration chỉ giữ đúng quyền khi target resolve đúng identity và group membership trước khi permission grants được sử dụng.** Data Center Migration tool không chuyển user directory như một bản sao; project/repository permissions được match theo username. Hãy kết nối source và target với cùng directory nếu có thể, đồng bộ users/groups, xử lý duplicate identities, kiểm tra directory order và membership aggregation, rồi mới import. Sau import, đối chiếu global/project/repository permissions; tạo lại branch permissions, merge checks, access keys, tokens và integrations không được chuyển. Kiểm thử cả login, clone, push, protected branches, PR approvals và CI service accounts. **Chỉ nghiệm thu khi đúng người có đúng quyền, người ngoài phạm vi bị từ chối và mọi ngoại lệ mapping đều có owner phê duyệt.**


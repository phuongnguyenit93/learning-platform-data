# Diễn tập luân chuyển token và thu hồi quyền thành viên

## Mục tiêu bài thực hành

Trong mô-đun **COLLABORATION_BITBUCKET**, workspace, project và repository Bitbucket được truy cập bởi thành viên nhóm, reviewer, administrator, service account và các hệ thống tự động. Những danh tính này có thể sở hữu quyền qua group membership, project/repository permissions, branch restrictions, SSH keys, personal API tokens, HTTP access tokens hoặc resource access tokens.

Khi một thành viên chuyển nhóm, nghỉ việc hoặc bị nghi ngờ làm lộ credential, nhóm cần vừa giữ được hoạt động của Pipelines/CI/CD, vừa bảo đảm người đó và credential cũ không còn truy cập trái phép.

Bài thực hành này mô phỏng hai công việc liên quan:

1. **Luân chuyển token:** thay credential được CI/CD hoặc automation sử dụng bằng token mới, kiểm thử consumer và thu hồi token cũ theo thời điểm phù hợp.
2. **Thu hồi quyền thành viên:** rà soát và gỡ mọi đường truy cập của một thành viên khỏi workspace, project, repository, groups, branch policy và hệ thống liên quan.

Bạn sẽ thực hiện một diễn tập theo lịch nghỉ việc đã được phê duyệt, sau đó so sánh với quy trình phản ứng khẩn cấp khi token bị lộ.

Sau khi hoàn thành, bạn có thể:

- Lập inventory các user, groups, service accounts, tokens, SSH keys và consumer đang dùng credential.
- Phân biệt user API token với repository/project/workspace access token.
- Luân chuyển resource access token trên Bitbucket Cloud và tạo credential thay thế trên Data Center.
- Xác định credential nào phải revoke ngay và credential nào cần chuyển đổi có kiểm soát.
- Gỡ thành viên khỏi các group và quyền truy cập trực tiếp ở nhiều cấp.
- Phân biệt remove product access, suspend access và deactivate managed account.
- Thu hồi personal HTTP access token, API token và SSH key của thành viên.
- Xác minh token cũ không còn hoạt động và thành viên không còn truy cập được repository.
- Kiểm tra Pipelines, runners, webhook và deployment sau khi thay token.
- Lưu bằng chứng, người phê duyệt và thời điểm hoàn tất mà không ghi secret vào tài liệu.

> **Phạm vi:** Kịch bản chính dùng Bitbucket Cloud; phần Data Center trình bày quy trình tương ứng. Thực hiện trên workspace/project/repository sandbox hoặc môi trường lab có phê duyệt. Không thu hồi credential thật của tổ chức trong bài thực hành. Tên tài khoản, token ID, workspace, repository, ngày giờ và kết quả dưới đây đều là dữ liệu giả lập. Không đưa giá trị token, password, private key, cookie hoặc Authorization header vào Markdown, ticket, screenshot hay log.

## 1. Kịch bản diễn tập

### 1.1. Bối cảnh

Nhóm Platform đang chuẩn bị bàn giao một thành viên tên **Nguyễn Minh An** khỏi nhóm phát triển dự án CORE. Thành viên này hiện có quyền truy cập một số repository và từng thiết lập credential cho các công cụ tự động.

~~~text
Workspace: learning-platform-lab
Project: CORE
Repositories:
  orders-api
  payments-api
  customer-profile

Thành viên cần offboard:
  Username: an.nguyen-lab
  Email: an.nguyen@example.test
  Workspace role: Member
  Groups:
    core-developers
    payments-reviewers

Quyền trực tiếp:
  orders-api: Write
  payments-api: Read

Credential liên quan:
  Atlassian API token: an-local-git
  Repository access token: orders-ci-readwrite
  Personal SSH key: an-workstation
  Data Center HTTP token: an-dc-personal (ở môi trường DC lab)

Automation:
  Jenkins job: orders-build
  Bitbucket Pipelines: deployment test
  Webhook consumer: internal-ci-lab
~~~

Giả định token cá nhân của thành viên được dùng trên máy phát triển. Một repository access token riêng được dùng cho Jenkins job. Nhóm phải xác định ai đang sở hữu và sử dụng từng credential trước khi thu hồi.

### 1.2. Các vai trò tham gia

| Vai trò | Trách nhiệm |
| --- | --- |
| Line manager / project owner | Xác nhận ngày offboard, phạm vi công việc và người nhận bàn giao |
| Bitbucket workspace admin | Thu hồi workspace membership/product access và rà soát quyền |
| Project/repository admin | Kiểm tra quyền trực tiếp, group access, branch rules và resource tokens |
| IAM/organization admin | Suspend/remove product access, xử lý managed account và group provisioning |
| CI/CD owner | Thay credential trong Jenkins/Pipelines/runner/secret manager |
| Security | Xử lý trường hợp token lộ, phê duyệt revoke khẩn cấp và xem audit evidence |
| Người thực hiện diễn tập | Ghi inventory, chạy test và tổng hợp kết quả |

Một người có thể kiêm nhiều vai trò trong lab, nhưng phải ghi rõ người phê duyệt và người thực hiện. Không để người sắp rời nhóm tự phê duyệt việc thu hồi quyền của chính họ.

### 1.3. Phân biệt hai tình huống

| Tình huống | Mục tiêu | Thứ tự ưu tiên |
| --- | --- | --- |
| Offboarding theo lịch | Bàn giao công việc và tránh làm gián đoạn CI/CD | Kiểm kê → tạo credential thay thế → cập nhật/test consumer → thu hồi credential cũ → gỡ quyền thành viên → xác minh |
| Nghi ngờ token bị lộ | Chặn truy cập trái phép nhanh nhất có thể | Suspend/disable identity theo incident procedure → revoke token/key bị ảnh hưởng → cô lập consumer → điều tra log → cấp credential mới → phục hồi dịch vụ |

Với offboarding theo lịch, có thể duy trì một khoảng chuyển đổi ngắn để cập nhật consumer nếu credential cũ chưa bị xâm phạm. Với token bị lộ, không chờ quy trình bàn giao thông thường: revoke hoặc disable ngay theo incident procedure, sau đó khôi phục automation bằng credential mới.

## 2. Inventory trước khi thay đổi

### 2.1. Lập danh sách danh tính và quyền

Không bắt đầu bằng thao tác xóa user. Trước tiên, ghi mọi nơi mà thành viên có thể được cấp quyền.

| Lớp truy cập | Cần kiểm tra | Ví dụ |
| --- | --- | --- |
| Atlassian organization | Organization roles, managed account, app access | Organization user, Bitbucket product access |
| Bitbucket workspace | Workspace membership và workspace-level access | Workspace member/admin |
| Groups | Thành viên và group nesting/provisioning | core-developers |
| Project | Project permissions trực tiếp hoặc qua group | CORE: Write |
| Repository | Repository permissions trực tiếp hoặc qua group | orders-api: Write |
| Branch | Branch restrictions, exemptions, merge permissions | Release branch exemption |
| Credentials | API tokens, access tokens, HTTP tokens, SSH keys | an-local-git |
| Automation | Jenkins, Pipelines, runners, webhooks, deploy scripts | orders-build |
| External systems | Jira, artifact registry, cloud roles, secret manager | Deployment role |

Một người có thể không còn xuất hiện trong project permission list nhưng vẫn được truy cập repository qua group hoặc quyền trực tiếp ở repository. Phải kiểm tra cả các đường cấp quyền độc lập.

### 2.2. Lập token inventory

Mỗi credential cần một record. Không lưu secret value.

| Trường | Ví dụ |
| --- | --- |
| Credential ID/name | orders-ci-readwrite |
| Credential type | Bitbucket Cloud repository access token |
| Owner | CI Platform |
| Resource | CORE/orders-api |
| Purpose | Jenkins checkout và publish build metadata |
| Scopes/permissions | Repository Read + Write |
| Consumer | Jenkins job orders-build |
| Secret reference | vault/bitbucket/orders-ci-readwrite |
| Created/expiry date | Ngày tạo và ngày hết hạn |
| Rotation owner | CI Platform on-call |
| Last verified | Ngày test gần nhất |
| Disposition | Keep / Rotate / Revoke |
| Approval/ticket | Mã thay đổi hoặc incident |

Phân biệt owner với người biết secret. Token có thể được tạo bởi một cá nhân nhưng đang được dùng bởi nhiều automation. Người tạo token rời nhóm không có nghĩa token đó chỉ được sử dụng trên máy cá nhân.

### 2.3. Inventory SSH keys và deploy/access keys

Ghi:

- Tên/key fingerprint.
- User account hay repository/project access key.
- Owner và mục đích.
- Repository/project được phép truy cập.
- Read-only hay read/write.
- Máy, runner hoặc automation đang sử dụng.
- Consumer cần chuyển sang key mới hay có thể bỏ.
- Ngày kiểm tra và trạng thái thu hồi.

Không copy private key vào inventory. Chỉ lưu fingerprint, key ID và secret reference nếu key được quản lý trong secret manager.

### 2.4. Tìm consumer đang sử dụng credential

Tìm trong:

- Jenkins credentials và job configuration.
- Bitbucket Pipelines repository/workspace/deployment variables.
- Self-hosted runner environment và secret injection.
- Webhook consumers.
- Deployment scripts, release automation và scheduled jobs.
- Git credential managers trên máy developer.
- Secret manager, vault và CI credential stores.
- Mirror/replication, backup, monitoring hoặc custom integration.

Dùng tên secret reference để tìm consumer; không tìm bằng cách in token ra log hoặc chạy lệnh có token trong command line.

### 2.5. Mẫu inventory CSV

~~~csv
identity,resource,access_path,credential_id,consumer,owner,action,validation,status
an.nguyen,workspace-member,workspace,,interactive-user,iam-team,remove,login-denied-after-cutoff,Pending
an.nguyen,CORE,group:core-developers,,git-and-pr,core-lead,remove-membership,group-membership-check,Pending
an.nguyen,orders-api,direct-repository-write,,git-push,repo-owner,remove-direct-access,push-denied,Pending
ci-platform,CORE/orders-api,repository-token,orders-ci-readwrite,jenkins-orders-build,ci-team,rotate,build-and-checkout-pass,Pending
an.nguyen,Bitbucket Cloud,user-api-token,an-local-git,developer-workstation,iam-team,revoke,token-auth-rejected,Pending
~~~

Không đưa password/token/private key vào CSV. Trường credential_id chỉ lưu tên hoặc reference, không lưu giá trị secret.

## 3. Phân biệt token theo nền tảng

### 3.1. Bitbucket Cloud user API token

Atlassian API token gắn với Atlassian account của một user hoặc service account. Token có thể được dùng để xác thực API của sản phẩm mà token được cấp scope.

Với offboarding:

- Xác định token nào của managed account thuộc thành viên.
- Xác định token được dùng cho Bitbucket hay cho ứng dụng Atlassian khác.
- Revoke đúng token nếu chỉ cần thu hồi credential cụ thể.
- Revoke tất cả API tokens chỉ khi có phê duyệt và đã đánh giá ảnh hưởng tới các consumer khác.
- Nếu user là managed account, organization admin có thể quản lý/revoke token qua Atlassian Administration theo quyền và tính năng tổ chức đang có.
- User cũng có thể tự revoke token của mình trong account security settings.

Một Atlassian API token của user có thể được dùng cho nhiều script/integration. Trước khi revoke, kiểm tra token name, app/scope, owner và consumer. Với incident token leak, revoke ngay; không giữ token cũ chỉ để tránh gián đoạn.

### 3.2. Bitbucket Cloud repository/project/workspace access token

Resource access token gắn với repository, project hoặc workspace, không gắn với danh tính của người tạo như personal API token.

| Loại | Phạm vi |
| --- | --- |
| Repository access token | Một repository |
| Project access token | Một project và repositories trong project |
| Workspace access token | Một workspace và resources trong phạm vi |

Các token này thường dùng cho một automation cụ thể. Người rời nhóm có thể đã biết secret, nhưng việc gỡ người đó khỏi workspace không tự động làm resource token mất hiệu lực. Phải rotate hoặc revoke token riêng.

**Rotate theo lịch:** Bitbucket Cloud cho phép rotate resource access token. Token mới giữ resource scope/permissions của token được rotate và có expiry mới. Sau rotation, token cũ có khoảng chuyển tiếp ngắn: nếu còn hơn 30 phút, thời hạn cũ được rút xuống 30 phút; nếu còn không quá 30 phút, nó có thể tiếp tục dùng trong phần thời gian còn lại. Token đã hết hạn không được làm sống lại. Cập nhật consumer và kiểm thử ngay trong khoảng chuyển đổi này.

**Revoke khẩn cấp:** Nếu token bị lộ hoặc người không còn được phép biết secret, revoke token ngay. Tạo token mới sau khi đã xác định consumer, scope và owner; không dựa vào khoảng chuyển tiếp của rotation trong tình huống compromise.

### 3.3. Bitbucket Data Center personal HTTP access token

Personal HTTP access token gắn với user Data Center và có thể được dùng cho Git qua HTTPS hoặc REST API theo quyền token.

Khi offboard:

- Ghi lại token name, owner và consumer nếu biết.
- User có thể revoke token của mình.
- System administrator có thể mở **Administration → Users → chọn user → HTTP access tokens** để edit/delete token.
- Admin không tạo personal token thay cho user; việc thu hồi và kiểm tra thuộc quyền quản trị.
- Nếu token có expiry, ngày hết hạn đã đặt không thể chỉnh sửa.
- System administrator có thể yêu cầu expiry và đặt số ngày tối đa cho token mới.

Nếu user nằm trong LDAP/AD/IdP, disable identity tại nguồn danh tính theo quy trình IAM và xác minh Bitbucket đồng bộ trạng thái. Thu hồi personal token trong Bitbucket để không phụ thuộc duy nhất vào group removal.

### 3.4. Bitbucket Data Center project/repository HTTP access token

Project/repository token là credential dùng chung ở phạm vi resource. Project Admin hoặc Repository Admin có thể quản lý token trong Project settings hoặc Repository settings.

Khi một thành viên biết secret:

- Xác định toàn bộ consumer đang dùng token.
- Nếu token vẫn cần thiết, tạo token thay thế với permission tối thiểu và cập nhật consumer.
- Kiểm thử Git/API trên sandbox.
- Revoke token cũ trong settings sau khi chuyển xong.
- Nếu token bị lộ, revoke ngay rồi cấp token mới theo incident procedure.

Trên Data Center 11.0, project/repository HTTP access token sử dụng Bearer authentication cho Git/API. Kiểm tra tài liệu của version đang chạy trước khi cập nhật client hoặc runner.

## 4. Luân chuyển resource token trên Bitbucket Cloud

### 4.1. Chuẩn bị rotation

Giả sử Jenkins job orders-build đang dùng repository access token tên orders-ci-readwrite.

Trước khi rotate:

1. Xác nhận repository owner và CI owner.
2. Tìm mọi job/pipeline/runner sử dụng secret reference.
3. Xác nhận repository, scope và expiry hiện tại.
4. Kiểm tra Jenkins có backup/fallback credential đã được quản lý hay không.
5. Xác định thời gian test và người trực nếu build thất bại.
6. Tạo change record có owner, người phê duyệt và rollback plan.
7. Không copy secret cũ ra khỏi secret manager để “so sánh”.

### 4.2. Rotate repository access token

Trong Bitbucket Cloud:

1. Mở repository chứa access token.
2. Chọn **More actions (…) → Settings**.
3. Trong mục **Security**, mở **Access tokens**.
4. Tìm token cần rotate.
5. Chọn menu Actions của token và chọn **Rotate**.
6. Chọn expiry date phù hợp policy.
7. Xác nhận **Rotate**.
8. Copy secret mới ngay khi giao diện hiển thị.
9. Lưu secret mới vào secret manager theo reference đã thống nhất.
10. Ghi thời điểm rotation, token ID/name và owner vào change record.

Tên menu có thể thay đổi theo giao diện. Dùng trang Access tokens của đúng repository/project/workspace để xác nhận resource.

### 4.3. Cập nhật consumer

Ví dụ Jenkins:

1. Mở Jenkins Credentials trong folder/job scope phù hợp.
2. Cập nhật secret value của credential reference đã dùng.
3. Không tạo credential có scope rộng hơn chỉ để build chạy.
4. Kiểm tra pipeline/job đang tham chiếu đúng credential ID.
5. Chạy build thử với repository lab.
6. Kiểm tra checkout, fetch, publish build status và các bước cần thiết.
7. Kiểm tra log không in secret.

Ví dụ Bitbucket Pipelines:

- Cập nhật repository/workspace/deployment variable tương ứng.
- Bảo đảm biến được đánh dấu secured nếu chứa secret.
- Kiểm tra scope biến đúng với pipeline step và environment.
- Không echo giá trị biến trong YAML.
- Chạy pipeline trên branch thử nghiệm.

### 4.4. Xác minh khoảng chuyển tiếp của token cũ

Sau khi rotate:

- Token mới phải truy cập được đúng resource và đúng thao tác.
- Consumer chính phải chạy thành công.
- Consumer phụ phải được cập nhật trong khoảng chuyển tiếp.
- Token cũ có thể còn hoạt động trong tối đa khoảng 30 phút tùy thời gian expiry còn lại tại thời điểm rotate.
- Sau khi hết khoảng chuyển tiếp, request bằng token cũ phải bị từ chối.

Không dùng token cũ để chạy test ghi dữ liệu. Chỉ kiểm tra trạng thái bằng một consumer sandbox đã được phê duyệt hoặc bằng kết quả revoke/expiry được ghi nhận trong trang quản lý.

### 4.5. Revoke token khi có sự cố

Nếu phát hiện token trong log, source code, terminal history hoặc đã gửi nhầm cho người không được phép:

1. Báo Security/on-call theo incident process.
2. Revoke token ngay tại resource.
3. Tạm dừng consumer nếu nó đang tiếp tục dùng credential bị lộ.
4. Kiểm tra audit/activity log trong khoảng thời gian nghi ngờ.
5. Tạo token mới có scope tối thiểu và owner rõ ràng.
6. Cập nhật secret manager/consumer.
7. Kiểm thử lại và ghi nhận incident.
8. Kiểm tra lịch sử repository, CI logs và artifact để xử lý bản sao secret đã lộ.

Không chờ hết thời hạn 30 phút nếu token đang bị compromise.

## 5. Luân chuyển token trên Bitbucket Data Center

### 5.1. Personal HTTP access token

Quy trình lab:

1. Xác định user sở hữu token.
2. Kiểm tra token đang dùng cho Git HTTPS, REST API hoặc automation nào.
3. Yêu cầu owner tạo personal HTTP access token mới nếu account vẫn được phép tiếp tục hoạt động.
4. Chọn permission tối thiểu và expiry theo policy.
5. Lưu secret mới trong secret manager/credential manager.
6. Cập nhật consumer.
7. Test Git/API.
8. Administrator mở **Administration → Users → user → HTTP access tokens**.
9. Revoke token cũ sau khi xác nhận consumer đã chuyển.
10. Nếu offboard user, tiếp tục gỡ global/project/repository access và disable identity theo IAM.

Admin có thể edit hoặc delete personal token nhưng không tạo personal token thay cho user. Nếu user đã nghỉ hoặc không thể phối hợp, tạo credential thay thế dưới một service account được phê duyệt hoặc resource token; không đăng nhập giả danh user.

### 5.2. Project/repository HTTP access token

1. Mở Project settings hoặc Repository settings.
2. Chọn **HTTP access tokens**.
3. Xác định token theo tên, scope, expiry và owner.
4. Kiểm tra consumer đang sử dụng.
5. Nếu cần tiếp tục automation, tạo token mới theo phạm vi project/repository và permission tối thiểu.
6. Cập nhật CI/runner/secret store.
7. Kiểm tra Git/API bằng authentication scheme đúng với Data Center version.
8. Revoke token cũ.
9. Ghi nhận token mới, owner và ngày rotate.

Không đổi project/repository token đang dùng bởi nhiều hệ thống mà chưa có inventory. Một token bị xóa có thể làm nhiều pipeline hoặc integration cùng thất bại.

### 5.3. Xác minh sau rotation

| Kiểm tra | Kết quả mong đợi |
| --- | --- |
| Git clone/fetch bằng credential mới | Thành công trong phạm vi được phép |
| Git push nếu token có Write | Chỉ thành công trên branch được phép |
| REST API read/write | Đúng scope và resource |
| Jenkins checkout | Build không lỗi authentication |
| Pipelines | Job chạy và secret không xuất hiện trong log |
| Runner | Online, nhận đúng credential reference |
| Token cũ | Bị revoke hoặc hết hiệu lực theo policy |
| Audit/change record | Có người thực hiện, thời điểm và kết quả |

## 6. Thu hồi quyền thành viên trên Bitbucket Cloud

### 6.1. Phân biệt ba cấp hành động trên Atlassian Cloud

| Hành động | Tác dụng | Khi phù hợp |
| --- | --- | --- |
| Remove product access | Gỡ quyền dùng Bitbucket workspace/app tương ứng | Thành viên chỉ cần rời Bitbucket nhưng vẫn dùng Atlassian apps khác |
| Suspend access | Tạm khóa quyền truy cập organization/site theo phạm vi được chọn; có thể restore | Tạm ngừng hoặc xử lý incident trong khi điều tra |
| Deactivate managed account | Vô hiệu hóa managed Atlassian account; user không thể truy cập các app trong organizations liên quan | Nhân viên rời tổ chức và IAM đã phê duyệt deactivation |

Remove product access, suspend access và deactivate account không phải cùng một thao tác. Chọn đúng phạm vi cần thu hồi. Không xóa Atlassian account cá nhân hoặc managed account nếu quy trình retention/legal của tổ chức chưa cho phép.

### 6.2. Workspace dùng unified user management

Với workspace được quản lý qua Atlassian Administration:

1. Mở workspace Bitbucket.
2. Chọn **User management** để chuyển đến Atlassian Administration.
3. Xác nhận bạn có role **User access admin** hoặc quyền Organization admin phù hợp.
4. Tìm thành viên trong Directory → Users.
5. Mở profile của user.
6. Trong phần Product access/Apps, tìm Bitbucket workspace liên quan.
7. Chọn **Remove product access** hoặc thao tác Remove access tương ứng.
8. Xác nhận workspace/app cần thu hồi.
9. Kiểm tra user không còn Bitbucket product access ở workspace đó.

Nếu không thấy User management hoặc thao tác Remove access, bạn có thể thiếu User access admin role. Chuyển yêu cầu cho organization/workspace admin được ủy quyền.

### 6.3. Workspace dùng user management cũ trên Bitbucket.org

Một số workspace cũ có User groups/User directory trong Workspace settings:

1. Mở Workspace settings.
2. Vào **User directory** trong Access Management.
3. Tìm đúng thành viên.
4. Mở menu Actions của user.
5. Chọn **Remove** và xác nhận.
6. Kiểm tra user không còn trong workspace directory và mất quyền repository thuộc workspace.

Tài liệu Atlassian phân biệt workspace cũ quản lý user trên bitbucket.org với workspace mới quản lý qua Atlassian Admin. Không áp dụng menu của mô hình này cho workspace dùng unified user management.

### 6.4. Kiểm tra quyền trực tiếp và quyền qua group

Ngay cả khi đã remove product access hoặc workspace membership, hãy đối chiếu quyền cụ thể:

- Workspace membership.
- Group membership.
- Project permissions.
- Repository permissions.
- Direct user grants.
- Branch restrictions và exemptions.
- SSH keys, repository access keys và deployment keys.
- Personal API tokens và resource access tokens mà thành viên biết.

**Lưu ý:** Xóa project permission không tự xóa workspace membership và cũng không xóa quyền được cấp riêng ở repository. View access có thể hiển thị group membership và direct repository access; kiểm tra group permissions riêng vì quyền từ group có thể không hiện trong danh sách direct access.

### 6.5. Thu hồi quyền qua group

1. Mở Workspace settings → User groups.
2. Tìm từng group mà thành viên tham gia.
3. Mở group và kiểm tra members.
4. Remove thành viên khỏi group.
5. Xác nhận group không còn chứa user.
6. Kiểm tra group không được đồng bộ trở lại từ IdP/SCIM.
7. Nếu group do IdP quản lý, thay đổi tại nguồn danh tính và xác minh đồng bộ.

Không xóa cả group nếu chỉ một thành viên cần rời nhóm. Xóa group sẽ ảnh hưởng tất cả thành viên và các repository đang cấp quyền cho group.

### 6.6. Thu hồi quyền trực tiếp ở project/repository

**Project permissions:**

1. Mở đúng project.
2. Chọn **More actions (…) → Settings**.
3. Mở **Project permissions**.
4. Tìm user và chọn **Remove**.
5. Xác nhận thao tác.

**Repository permissions:**

1. Mở từng repository mà user có quyền trực tiếp.
2. Chọn **More actions (…) → Settings**.
3. Mở **Repository permissions**.
4. Tìm user và remove direct access.
5. Kiểm tra quyền không còn được cấp từ group hoặc workspace.

Tạo danh sách tất cả repository có direct grant. Không chỉ kiểm tra repository mà user làm việc thường xuyên.

### 6.7. Thu hồi API tokens của managed account

Với Atlassian managed account, organization admin có thể xem Security tab của user profile trong Atlassian Administration và revoke các API token liên quan nếu tính năng/quyền quản trị hỗ trợ.

Một số tổ chức có Atlassian Guard Standard có thể dùng **Insights → API token activity** để tìm và revoke một hoặc nhiều token của managed accounts. Việc revoke token là không thể undo; token bị revoke phải được tạo mới nếu còn nhu cầu.

Nếu không có quyền quản trị token, yêu cầu user revoke token trước thời điểm offboard hoặc chuyển request cho organization admin có quyền phù hợp. Với incident, dùng quy trình Security để thu hồi token ngay.

### 6.8. Remove product access không thay thế việc kiểm tra account

Nếu thành viên rời toàn bộ tổ chức, IAM cần quyết định thêm:

- Suspend access tạm thời trong thời gian điều tra.
- Remove user khỏi organization.
- Deactivate managed account.
- Disable identity tại IdP/SSO.
- Thu hồi session và các credential của ứng dụng khác theo chính sách tổ chức.

Không giả định việc remove khỏi một Bitbucket project sẽ khóa Atlassian account trên các ứng dụng khác.

## 7. Thu hồi quyền thành viên trên Bitbucket Data Center

### 7.1. Xác định user directory

Data Center có thể dùng internal directory hoặc external directory như LDAP/Active Directory. Trước khi thu hồi:

1. Xác định user nằm trong directory nào.
2. Xác định group membership được quản lý tại Bitbucket hay đồng bộ từ IdP.
3. Kiểm tra user có global permissions không.
4. Kiểm tra project/repository permissions.
5. Kiểm tra branch restriction exemptions.
6. Xác định ai có quyền disable user trong nguồn danh tính.

Nếu dùng external directory, disable hoặc remove user tại hệ thống nguồn theo quy trình IAM. Việc chỉ xóa user khỏi một group trên Bitbucket có thể không bền vững nếu directory sync thêm membership trở lại.

### 7.2. Thu hồi global permissions

Trong khu vực Administration:

1. Mở **Global permissions**.
2. Tìm user hoặc group chứa user.
3. Gỡ quyền global không còn cần thiết.
4. Kiểm tra các quyền quản trị như Bitbucket System Administrator, Bitbucket Administrator và quyền tạo project/repository.
5. Giữ lại tài khoản break-glass/admin theo quy trình tổ chức.

Không để một user đã offboard còn global admin chỉ vì đã bị gỡ khỏi project.

### 7.3. Gỡ group membership

1. Mở Administration → Groups.
2. Tìm từng group của user.
3. Remove user khỏi group.
4. Nếu group đồng bộ từ LDAP/AD, thay đổi membership tại directory nguồn.
5. Kiểm tra group membership sau lần sync kế tiếp.
6. Xác minh group không còn cấp project/repository permission cho user.

### 7.4. Gỡ project/repository permissions

Kiểm tra từng project và repository:

- Project permissions: Admin, Write, Read.
- Repository permissions: Admin, Write, Read.
- Branch permissions/restrictions.
- User/group exemptions.
- Access keys và SSH keys.
- Project/repository HTTP access tokens.

Gỡ direct user permission và group membership. Một user có thể bị mất quyền Write ở project nhưng vẫn còn quyền Admin trực tiếp ở repository.

### 7.5. Revoke personal HTTP access token

Bitbucket administrator có thể:

1. Mở Administration → Users.
2. Tìm user.
3. Mở tab **HTTP access tokens**.
4. Kiểm tra token name, expiry và metadata.
5. Chọn Delete/Revoke cho token không còn được phép sử dụng.
6. Ghi lại token đã thu hồi và thời điểm.

Nếu external directory user đã bị disable, vẫn xác minh trạng thái personal token trong Bitbucket theo khả năng quản trị của phiên bản đang chạy.

### 7.6. Revoke project/repository HTTP access token

1. Mở Project settings hoặc Repository settings.
2. Chọn HTTP access tokens.
3. Kiểm tra token do user tạo hoặc user biết secret.
4. Xác định consumer.
5. Tạo token thay thế dưới owner/service identity được phê duyệt nếu cần.
6. Cập nhật consumer.
7. Revoke token cũ.
8. Test Git/API.

Project/repository token không phải personal token của user. Chỉ gỡ user khỏi group không tự làm resource token mất hiệu lực.

### 7.7. SSH keys và access keys

- Remove personal SSH public key khỏi account của thành viên.
- Xác định deploy/access key được gắn ở repository hoặc project.
- Nếu key dùng chung cho CI, tạo key mới dưới owner/service account và cập nhật consumer.
- Xác minh runner/automation không còn dùng key cũ.
- Kiểm tra known_hosts/fingerprint nếu endpoint hoặc key host thay đổi.

Không xóa SSH key dùng chung khi chưa xác định consumer. Nếu private key đã bị lộ, revoke key ngay và điều tra nơi key được lưu.

## 8. Quy trình offboarding theo lịch

### 8.1. Trước ngày kết thúc quyền truy cập

- [ ] Có yêu cầu offboarding/ticket được manager phê duyệt.
- [ ] Có ngày giờ cutoff và timezone.
- [ ] Đã xác định workspace, project, repository và nhóm liên quan.
- [ ] Đã inventory user, groups, direct grants và branch exemptions.
- [ ] Đã inventory API tokens, HTTP tokens, resource tokens và SSH keys.
- [ ] Đã tìm tất cả CI/CD consumers của credential.
- [ ] Đã chỉ định owner mới cho repository, pipeline, webhook và release process.
- [ ] Đã chuẩn bị credential thay thế nếu automation còn cần.
- [ ] Đã có test plan và rollback/service recovery plan.

### 8.2. Bàn giao automation

Nếu Jenkins/Pipelines đang dùng personal credential của thành viên:

1. Xác định tác vụ thật sự cần quyền nào.
2. Chọn service account hoặc resource access token phù hợp.
3. Tạo credential mới theo least privilege.
4. Lưu vào secret manager.
5. Cập nhật Jenkins/Pipelines/runner/webhook consumer.
6. Chạy test build/deploy ở sandbox.
7. Xác nhận người nhận bàn giao sở hữu job và secret reference.
8. Sau khi consumer hoạt động bằng credential mới, revoke credential cá nhân.

Không chuyển quyền sở hữu cá nhân bằng cách chia sẻ mật khẩu/tokens của người sắp nghỉ. Tạo danh tính automation riêng và có owner nhóm.

### 8.3. Tại thời điểm cutoff

Theo change window đã duyệt:

1. Xác nhận tất cả owner đã sẵn sàng.
2. Disable/suspend identity hoặc remove Bitbucket product access theo quyết định IAM.
3. Remove user khỏi workspace membership hoặc user directory tương ứng.
4. Remove user khỏi mọi groups.
5. Remove direct project/repository permissions.
6. Remove branch exemptions và administrative roles.
7. Revoke personal API tokens/HTTP access tokens.
8. Remove personal SSH keys.
9. Rotate/revoke resource tokens mà thành viên biết hoặc có thể đã truy cập.
10. Kiểm tra user không còn access path hợp lệ.
11. Ghi thời điểm và người thực hiện từng thao tác.

### 8.4. Sau cutoff

- Kiểm tra user không mở được repository private.
- Kiểm tra Git HTTPS/SSH bằng identity cũ bị từ chối.
- Kiểm tra service credential mới vẫn chạy.
- Kiểm tra token/key cũ không còn hiệu lực.
- Kiểm tra group sync không thêm lại thành viên.
- Kiểm tra pipeline, webhook, runner và deployment.
- Kiểm tra owner mới có quyền cần thiết.
- Lưu audit/change evidence và đóng ticket khi tất cả điều kiện đạt.

## 9. Quy trình phản ứng khẩn cấp khi token bị lộ

### 9.1. Tình huống

Một developer vô tình commit token vào repository public hoặc gửi token vào log của pipeline. Không xác định được ai đã đọc secret.

Trong trường hợp này:

1. Báo Security/on-call và mở incident.
2. Xác định token type, owner, resource scope và consumer.
3. Revoke token bị lộ ngay.
4. Nếu cần, suspend/disable user identity theo incident commander.
5. Remove hoặc rotate SSH key có liên quan nếu private key bị lộ.
6. Xác định các project/repositories/branches có thể bị truy cập.
7. Kiểm tra audit/access logs, Git activity, pipeline logs và deployment events.
8. Tạo credential mới sau khi kiểm soát phạm vi và owner.
9. Cập nhật consumer và test.
10. Xử lý secret trong Git history/log/artifacts theo incident procedure.
11. Đánh giá các thao tác xảy ra trong khoảng token có thể bị lạm dụng.
12. Ghi root cause, phạm vi ảnh hưởng và biện pháp ngăn tái diễn.

### 9.2. Điều không nên làm

- Không chờ hết expiry nếu token đã lộ.
- Không chỉ xóa token khỏi commit mà giữ token cũ hoạt động.
- Không tạo token mới có Admin scope để sửa pipeline nhanh.
- Không xóa user account hoặc repository trước khi bảo toàn evidence.
- Không đăng token mới vào chat/ticket để nhờ đồng nghiệp cập nhật.
- Không giả định remove user khỏi một group sẽ revoke resource token.
- Không coi việc đổi Git credential trên máy local là đã thu hồi token ở server.

### 9.3. Sơ đồ quyết định

~~~mermaid
flowchart TD
    A["Nhận yêu cầu offboard hoặc cảnh báo token leak"] --> B{"Có dấu hiệu compromise?"}
    B -->|Có| C["Mở incident và suspend/disable identity theo thẩm quyền"]
    C --> D["Revoke token/key bị ảnh hưởng ngay"]
    D --> E["Bảo toàn log và điều tra phạm vi"]
    E --> F["Tạo credential thay thế có owner và scope tối thiểu"]
    B -->|Không, offboard theo lịch| G["Inventory quyền, tokens và consumers"]
    G --> H["Tạo credential thay thế cho automation"]
    H --> I["Cập nhật và test consumers"]
    I --> J["Remove membership và direct access"]
    J --> K["Revoke personal token/key và rotate resource token"]
    F --> L["Xác minh quyền cũ bị từ chối"]
    K --> L
    L --> M["Kiểm tra CI/CD, runner, webhook và audit evidence"]
    M --> N["Owner và Security sign-off"]
~~~

## 10. Xác minh việc thu hồi quyền

### 10.1. Ma trận positive/negative test

Phải kiểm tra cả người đã bị thu hồi và danh tính thay thế.

| Test | Identity | Thao tác | Kết quả mong đợi |
| --- | --- | --- | --- |
| OFF-01 | Thành viên đã offboard | Mở workspace user directory | Không còn membership/product access theo scope đã thu hồi |
| OFF-02 | Thành viên đã offboard | Mở private repository | Bị từ chối |
| OFF-03 | Thành viên đã offboard | Git clone/fetch với credential cũ | Bị từ chối |
| OFF-04 | Thành viên đã offboard | Git push với credential cũ | Bị từ chối |
| OFF-05 | Thành viên đã offboard | Truy cập bằng SSH key cũ | Bị từ chối |
| OFF-06 | Thành viên đã offboard | Kiểm tra group membership | Không còn trong các group đã thu hồi |
| OFF-07 | Thành viên đã offboard | Kiểm tra direct permissions | Không còn project/repository grants |
| OFF-08 | Thành viên đã offboard | Kiểm tra branch exemptions | Không còn exemption trái phép |
| TOK-01 | Credential mới | Clone/fetch resource được cấp | Thành công |
| TOK-02 | Credential mới | Push nếu được cấp Write | Thành công ở branch/test scope được phép |
| TOK-03 | Credential mới | Truy cập resource ngoài scope | Bị từ chối |
| CI-01 | Jenkins/Pipelines | Chạy checkout/build | Thành công |
| CI-02 | Runner/webhook | Thực hiện trigger test | Thành công |
| AUD-01 | Admin/Security | Xem change/incident evidence | Có timestamp, actor và disposition |

Một thao tác bị từ chối có thể trả 401, 403 hoặc 404 tùy endpoint, quyền và cách Bitbucket ẩn repository private. Đánh giá kết quả cùng với user directory, group membership và permission report; không dựa duy nhất vào một mã HTTP.

### 10.2. Kiểm tra Git bằng credential cũ và mới

Trong sandbox, sau khi credential cũ bị revoke:

~~~bash
git remote -v
git ls-remote origin
~~~

Nếu helper còn lưu token cũ, xóa entry phù hợp trước khi thử credential mới. Xác minh token cũ bị server từ chối; việc xóa credential khỏi máy chỉ loại secret khỏi local cache, không thay thế server-side revocation.

Với credential mới, kiểm tra:

~~~bash
git ls-remote origin
git fetch origin
~~~

Nếu cần test push, chỉ dùng repository/branch sandbox được phê duyệt. Không thử push lên default branch production để chứng minh quyền.

### 10.3. Kiểm tra effective access

Dùng bảng đối chiếu:

| Identity | Nguồn quyền trước offboard | Kết quả sau offboard | Evidence |
| --- | --- | --- | --- |
| an.nguyen-lab | workspace member | Removed | User directory/User management |
| an.nguyen-lab | core-developers | Removed | Group membership |
| an.nguyen-lab | CORE project Write | Removed | Project permissions |
| an.nguyen-lab | orders-api direct Write | Removed | Repository permissions |
| an.nguyen-lab | branch exemption | Removed | Branch restrictions |
| an.nguyen-lab | personal API/HTTP token | Revoked | Token management |
| an.nguyen-lab | personal SSH key | Removed | SSH key list |
| orders-ci-readwrite | Jenkins checkout | Rotated | Secret reference + build result |

Nếu user vẫn có thể truy cập, tìm các đường cấp quyền còn sót: group khác, direct repository permission, workspace membership, project access, service account, SSH key hoặc resource token đã được chia sẻ.

## 11. Bài thực hành A — Luân chuyển repository token đang dùng bởi Jenkins

**Chỉ dùng repository lab và Jenkins job thử nghiệm.**

### Bối cảnh

~~~text
Platform: Bitbucket Cloud
Workspace: learning-platform-lab
Project: CORE
Repository: orders-api

Token:
  Name: orders-ci-readwrite
  Type: Repository access token
  Permission: Repository Read + Write
  Consumer: Jenkins job orders-build
  Secret reference: vault/bitbucket/orders-ci-readwrite

Yêu cầu:
  Token sắp hết hạn
  Jenkins phải tiếp tục checkout và publish build status
~~~

### Nhiệm vụ

1. Inventory toàn bộ consumer của token.
2. Xác nhận owner, scope, resource và expiry.
3. Tạo change record và xác định người trực.
4. Rotate token trong repository settings.
5. Lưu token mới vào secret manager.
6. Cập nhật Jenkins credential reference.
7. Chạy checkout/build thử.
8. Kiểm tra build status và log.
9. Cập nhật consumer phụ trong khoảng chuyển tiếp.
10. Xác minh token cũ hết hiệu lực.
11. Cập nhật inventory và đóng change record.

### Tiêu chí đạt

- Token mới chỉ có scope cần thiết.
- Jenkins chạy bằng secret mới.
- Không có token xuất hiện trong log.
- Token cũ không còn được dùng sau thời gian chuyển tiếp.
- Owner và expiry mới được ghi nhận.

## 12. Bài thực hành B — Thu hồi thành viên trên Bitbucket Cloud

### Bối cảnh

~~~text
Workspace: learning-platform-lab
Member: an.nguyen-lab

Groups:
  core-developers
  payments-reviewers

Permissions:
  CORE project: Write
  orders-api: direct Write
  payments-api: direct Read

Credentials:
  Atlassian API token: an-local-git
  SSH key: an-workstation

Yêu cầu:
  Thành viên chuyển khỏi dự án vào cuối ngày
  Jenkins đã được chuyển sang repository access token của CI team
~~~

### Nhiệm vụ

1. Lập danh sách workspace membership, groups và direct permissions.
2. Xác định workspace dùng unified user management hay user directory cũ.
3. Xác định người có quyền remove product access.
4. Kiểm tra token API cá nhân và SSH key.
5. Xác nhận Jenkins không còn phụ thuộc token cá nhân.
6. Remove product access hoặc remove user khỏi workspace theo mô hình quản lý.
7. Remove user khỏi các groups.
8. Remove direct project/repository permissions.
9. Revoke API token và remove SSH key theo thẩm quyền.
10. Chạy negative access tests và positive CI tests.
11. Ghi evidence, timestamp và sign-off.

### Tiêu chí đạt

- Không còn group membership hoặc direct grants.
- Không còn Bitbucket product/workspace access theo phạm vi offboard.
- Token cá nhân và SSH key đã được xử lý.
- CI vẫn hoạt động bằng token thuộc owner nhóm.
- Không xóa Atlassian account hoặc workspace khi chưa có quyết định IAM/retention.

## 13. Bài thực hành C — Thu hồi token và quyền trên Bitbucket Data Center

### Bối cảnh

~~~text
Instance: bitbucket.example.internal
Project: CORE
Repositories:
  orders-api
  payments-api

User:
  alice
  Directory: LDAP-LAB

Credentials:
  Personal HTTP token: alice-personal
  Project HTTP token: core-release-token
  SSH key: alice-workstation

Groups:
  core-developers
  release-managers
~~~

### Nhiệm vụ

1. Kiểm tra directory nguồn và group sync.
2. Inventory global/project/repository permissions.
3. Inventory branch restrictions và exemptions.
4. Kiểm tra personal HTTP access token của alice.
5. Kiểm tra project token và consumer của core-release-token.
6. Tạo token thay thế dưới service owner được phê duyệt nếu automation cần.
7. Cập nhật CI/runner và test Git/API.
8. Disable user trong LDAP-LAB theo quy trình IAM lab.
9. Remove group membership/global/project/repository access theo thiết kế directory.
10. Revoke personal HTTP token và SSH key.
11. Revoke token cũ hoặc token bị chia sẻ không còn cần.
12. Test user cũ bị từ chối và automation mới vẫn hoạt động.

### Tiêu chí đạt

- Phân biệt personal token với project/repository token.
- Không cho rằng disable user trong LDAP tự động xử lý mọi shared token.
- Không để branch exemption hoặc global admin còn sót.
- Token thay thế có owner và scope rõ ràng.

## 14. Bài thực hành D — Phản ứng khi token bị lộ

### Bối cảnh

Một developer commit token vào repository lab. Pipeline đã chạy với token đó và log có thể đã được chia sẻ trong nhóm.

### Nhiệm vụ

1. Xác định loại token và resource scope.
2. Ghi nhận thời điểm phát hiện và mở incident.
3. Revoke token ngay.
4. Kiểm tra CI/webhook/runner có tiếp tục dùng token cũ không.
5. Kiểm tra access log và Git activity.
6. Xác định repositories, projects và deployment có thể bị ảnh hưởng.
7. Tạo token mới dưới service owner được phê duyệt.
8. Cập nhật consumer và chạy test.
9. Xử lý secret trong Git history/log/artifact.
10. Ghi timeline, impact, root cause và preventive actions.

### Tiêu chí đạt

- Revoke token bị lộ ngay, không chờ rotation window.
- Bảo toàn evidence.
- Credential mới có scope tối thiểu.
- Không xóa lịch sử hoặc dữ liệu liên quan incident khi chưa có phê duyệt.
- CI/CD được phục hồi và token cũ bị từ chối.

## 15. Troubleshooting

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| User vẫn thấy repository sau khi remove project permission | Còn workspace membership, group hoặc direct repo grant | Kiểm tra toàn bộ access path |
| User xuất hiện lại trong group | Group do IdP/SCIM đồng bộ | Gỡ membership ở nguồn danh tính và kiểm tra sync |
| User vẫn còn trong Users on plan | Vẫn là workspace member hoặc thuộc group khác | Remove workspace membership/product access theo mô hình quản lý |
| Remove product access bị từ chối | Thiếu User access admin/Organization admin role hoặc còn admin role | Yêu cầu admin phù hợp xử lý |
| Token mới không hoạt động | Consumer dùng secret reference cũ hoặc sai scope | Kiểm tra secret store, resource, permission và auth scheme |
| Token cũ còn hoạt động ngay sau rotate | Cloud rotation có khoảng chuyển tiếp tối đa khoảng 30 phút tùy expiry còn lại | Hoàn tất cập nhật consumer và kiểm tra sau buffer |
| Token cũ vẫn hoạt động sau thời gian dự kiến | Đã rotate nhầm token hoặc consumer đang dùng token khác | Đối chiếu token ID/resource/consumer và revoke đúng token |
| Jenkins build thất bại sau rotation | Credential ID sai, secret chưa cập nhật hoặc token thiếu scope | Kiểm tra job binding và test checkout |
| Pipeline không nhận secret mới | Variable sai scope hoặc secured variable không được inject | Kiểm tra workspace/repo/deployment variables |
| Data Center personal token vẫn tồn tại | Chưa revoke trong HTTP access tokens | Admin kiểm tra user token tab |
| Data Center project token vẫn chạy sau khi remove user | Token là resource credential độc lập | Rotate/revoke project/repository token |
| User cũ vẫn push bằng SSH | Personal SSH key hoặc deploy key còn hiệu lực | Remove key và kiểm tra access keys |
| Build fail sau khi disable account | Automation vẫn dùng personal credential của user | Tạo service/resource credential mới và cập nhật consumer |
| Không thể revoke API token của managed user | Thiếu role/Guard feature hoặc account không phải managed account | Xác định đúng quyền Atlassian Admin và yêu cầu user/organization admin |
| Audit evidence không đầy đủ | Không ghi timestamp, actor, resource hoặc approval | Bổ sung change/incident record theo quy trình |

## 16. Bài nộp và tiêu chí đánh giá

### 16.1. Bằng chứng cần nộp

| Evidence | Nội dung |
| --- | --- |
| E1 — Identity inventory | User, groups, workspace/project/repository access |
| E2 — Token inventory | Token type, owner, resource, scope, consumer và expiry; không có secret |
| E3 — Consumer map | Jenkins, Pipelines, runners, webhook và secret reference |
| E4 — Rotation record | Token mới, expiry, owner, thời gian và approver |
| E5 — CI test | Build/checkout sau khi cập nhật credential |
| E6 — Membership removal | Bằng chứng user không còn workspace/product access |
| E7 — Permission diff | Group, project, repository và branch access trước/sau |
| E8 — Credential revocation | Token/key đã revoke hoặc remove |
| E9 — Negative access test | Identity cũ bị từ chối truy cập |
| E10 — Sign-off | Manager, IAM, Bitbucket admin, CI owner và Security theo tình huống |

Che email cá nhân và metadata nhạy cảm khi chia sẻ evidence rộng. Tuyệt đối không nộp token value, password, private key hoặc Authorization header.

### 16.2. Rubric

| Tiêu chí | Điểm |
| --- | ---: |
| Inventory đầy đủ user, groups, direct access và branch exemptions | 15 |
| Phân loại đúng token cá nhân và resource token | 10 |
| Xác định đúng consumer/owner của automation | 10 |
| Luân chuyển token và cập nhật secret store đúng cách | 15 |
| Kiểm thử CI/Pipelines/runner bằng token mới | 10 |
| Thu hồi workspace/product access và group membership | 10 |
| Thu hồi direct project/repository permissions | 10 |
| Revoke personal token/SSH key và xử lý resource token | 10 |
| Negative access test và audit evidence | 5 |
| Tuân thủ secret handling và có sign-off | 5 |
| **Tổng** | **100** |

Mức đạt đề xuất: **80/100**, đồng thời không có lỗi nghiêm trọng như để user còn quyền Admin, giữ token đã lộ hoặc ghi secret vào evidence.

### 16.3. Câu hỏi phản tư

1. Vì sao phải inventory consumer trước khi rotate token?
2. User API token khác repository access token như thế nào?
3. Vì sao remove user khỏi workspace không tự động revoke mọi resource token?
4. Project permission removal có thể bỏ sót quyền nào?
5. Khi nào nên rotate và khi nào phải revoke ngay?
6. Khoảng chuyển tiếp sau Cloud resource token rotation có ý nghĩa gì?
7. Vì sao service account/resource token phù hợp hơn personal credential cho CI/CD?
8. Remove product access khác suspend access và deactivate account thế nào?
9. Vì sao cần kiểm tra group sync từ IdP?
10. Vì sao Data Center personal token và project/repository token phải được xử lý riêng?
11. Vì sao cần negative access test?
12. Làm thế nào chứng minh CI vẫn chạy mà không tiết lộ secret?

## 17. Checklist hoàn tất offboarding và token rotation

### Trước thay đổi

- [ ] Có ticket/approval và thời gian cutoff.
- [ ] Đã xác định workspace/project/repository.
- [ ] Đã inventory user, groups, direct permissions và branch exemptions.
- [ ] Đã inventory token, SSH key và access key.
- [ ] Đã tìm tất cả consumer của credential.
- [ ] Đã xác định owner mới cho automation.
- [ ] Đã chuẩn bị secret replacement và test plan.

### Luân chuyển token

- [ ] Token type và resource scope đã được xác nhận.
- [ ] Token mới có permission tối thiểu.
- [ ] Secret mới đã được lưu trong secret manager.
- [ ] Jenkins/Pipelines/runner/webhook đã được cập nhật.
- [ ] Build/checkout/deployment test thành công.
- [ ] Log không chứa secret.
- [ ] Token cũ đã được revoke hoặc hết hiệu lực theo policy.
- [ ] Token owner/expiry đã được cập nhật inventory.

### Thu hồi thành viên

- [ ] Đã xác định đúng Cloud user management model hoặc DC directory.
- [ ] Đã remove product access/workspace membership theo thẩm quyền.
- [ ] Đã remove group memberships.
- [ ] Đã remove direct project/repository permissions.
- [ ] Đã remove global admin/branch exemptions.
- [ ] Đã revoke personal API/HTTP tokens theo quyền.
- [ ] Đã remove personal SSH keys.
- [ ] Đã rotate/revoke resource token mà user biết hoặc có thể sử dụng.
- [ ] Đã kiểm tra IdP/SCIM sync không cấp lại quyền.

### Sau thay đổi

- [ ] User cũ bị từ chối truy cập private repository.
- [ ] Git HTTPS/SSH credential cũ bị từ chối.
- [ ] Token mới hoạt động đúng resource và scope.
- [ ] CI/Pipelines/runners/webhooks hoạt động.
- [ ] Owner mới xác nhận nhận bàn giao.
- [ ] Audit/change evidence có timestamp và actor.
- [ ] Manager/IAM/Bitbucket/CI/Security sign-off đã hoàn tất.

## Tài liệu Atlassian chính thức

- [Rotate an access token for a repository](https://support.atlassian.com/bitbucket-cloud/docs/rotate-an-access-token-for-a-repository/): các bước rotate và thời gian token cũ ngừng hiệu lực.
- [Rotate an access token for a project](https://support.atlassian.com/bitbucket-cloud/docs/rotate-an-access-token-for-a-project/): rotate token cấp project và cập nhật consumer.
- [Rotate an access token for a workspace](https://support.atlassian.com/bitbucket-cloud/docs/rotate-an-access-token-for-a-workspace/): rotate workspace token.
- [Revoke an access token for a repository](https://support.atlassian.com/bitbucket-cloud/docs/revoke-a-repository-access-token/): revoke token và tác động lên ứng dụng đang dùng.
- [Revoke an access token for a project](https://support.atlassian.com/bitbucket-cloud/docs/revoke-a-project-access-token/): thu hồi project token.
- [Revoke an access token for a workspace](https://support.atlassian.com/bitbucket-cloud/docs/revoke-a-workspace-access-token/): thu hồi workspace token.
- [Access tokens — Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/access-tokens/): resource scope và giới hạn của access token.
- [How to remove users from a Bitbucket Cloud workspace](https://support.atlassian.com/bitbucket-cloud/kb/how-to-remove-bitbucket-cloud-users-from-the-plan/): phân biệt user management cũ và unified user management qua Atlassian Admin.
- [Grant access to a workspace](https://support.atlassian.com/bitbucket-cloud/docs/grant-access-to-a-workspace/): workspace user directory, View access và direct repository access.
- [Configure project permissions for users and groups](https://support.atlassian.com/bitbucket-cloud/docs/configure-project-permissions-for-users-and-groups/): xóa project permission và các quyền độc lập vẫn có thể tồn tại.
- [Organize workspace members into groups](https://support.atlassian.com/bitbucket-cloud/docs/organize-workspace-members-into-groups/): quản lý group membership và quyền repository.
- [Remove or suspend a user](https://support.atlassian.com/user-management/docs/remove-or-suspend-a-user/): remove/suspend/restore user access trong Atlassian Administration.
- [Remove app access for users](https://support.atlassian.com/user-management/docs/remove-product-access-for-users/): remove product access và group access liên quan.
- [Manage API tokens for your Atlassian account](https://support.atlassian.com/atlassian-account/docs/manage-api-tokens-for-your-atlassian-account/): revoke API token của account.
- [Revoke user API tokens](https://support.atlassian.com/organization-administration/docs/revoke-user-api-tokens/): quản trị viên revoke token của managed account với tính năng phù hợp.
- [Managing HTTP access tokens — Bitbucket Data Center 11.0](https://confluence.atlassian.com/bitbucketserver/managing-personal-access-tokens-1005339986.html): quản lý personal, project và repository HTTP access tokens.
- [Users and groups — Bitbucket Data Center 10.4](https://confluence.atlassian.com/bitbucketserver104/users-and-groups-1822591309.html): user directories, groups, global/project/repository permissions và quản trị user.

> **Kết quả cần đạt:** Automation đã chuyển sang credential có owner và scope phù hợp; token/key cũ đã được rotate hoặc revoke; thành viên đã mất mọi đường truy cập Bitbucket được chỉ định; các kiểm tra negative access và positive CI đều có bằng chứng. Thu hồi một thành viên chỉ hoàn tất khi cả quyền theo user, group, resource và credential đều đã được đối chiếu.

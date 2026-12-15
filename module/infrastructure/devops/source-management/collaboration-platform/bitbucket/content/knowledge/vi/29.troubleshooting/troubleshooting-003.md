# Phân biệt repository không tồn tại, sai URL và thiếu quyền

## 1. Mục tiêu và bối cảnh

Khi chạy Git clone, fetch, pull hoặc push, developer có thể nhận các thông báo như **repository not found**, **repository does not exist or you do not have access**, **permission denied**, **HTTP 403**, **HTTP 404** hoặc **could not read from remote repository**. Những thông báo này thường giống nhau dù nguyên nhân khác nhau.

Một repository có thể thực sự chưa được tạo, đã bị xóa, chuyển project/workspace hoặc đổi slug. URL có thể sai host, context path, workspace ID, project key hay repository slug. User cũng có thể dùng nhầm account, SSH key hoặc token, hoặc có quyền đăng nhập nhưng chưa có quyền đọc repository.

Điểm quan trọng: **một lỗi 403/404 hoặc thông báo “repository không tồn tại hoặc bạn không có quyền” không đủ để kết luận repository đã bị xóa**. Bitbucket Cloud có thể dùng cùng thông báo cho trường hợp repository không tồn tại và trường hợp user không được truy cập. Proxy, reverse proxy, SSO, IP allowlist và cơ chế bảo mật cũng có thể thay đổi HTTP response mà client nhìn thấy.

Bài thuộc chương **Xử lý sự cố** của module **COLLABORATION_BITBUCKET**. Module hướng dẫn tổ chức cộng tác phát triển trên Bitbucket qua workspace, repository Git, phân quyền, branch, pull request và code review; người học áp dụng merge checks, Pipelines, webhook, runner và bảo mật để quản lý thay đổi mã. Bài này xây dựng một quy trình chẩn đoán có thể dùng cho cả Bitbucket Cloud và Bitbucket Data Center.

Sau bài học, bạn có thể:

1. Phân biệt ba nhóm nguyên nhân: repository không tồn tại, URL sai và user thiếu quyền.
2. Đọc đúng các thông báo lỗi HTTPS/SSH mà không suy luận quá mức từ HTTP status.
3. Xác minh workspace/project/repository bằng giao diện và Clone URL chính thức.
4. Kiểm tra remote URL, URL rewrite rules và credential cache của Git.
5. Chẩn đoán SSH key, SSH agent, host/port và HTTPS authentication.
6. Kiểm tra quyền đọc/ghi ở workspace, project và repository.
7. Phân biệt lỗi clone/fetch với lỗi push do branch permissions hoặc token scope.
8. Thu thập bằng chứng tối thiểu để admin xác minh repository và quyền truy cập.
9. Khắc phục theo thứ tự an toàn, không vô tình mở quyền hoặc làm lộ secrets.

> **Phạm vi:** Các ví dụ bao gồm Bitbucket Cloud và Bitbucket Data Center. URL, menu và loại token có thể khác theo sản phẩm/version. Luôn lấy URL từ nút **Clone** của repository và dùng tài liệu đúng phiên bản. Hostname, workspace, project key và repository slug trong bài là dữ liệu minh họa.

## 2. Ba nhóm nguyên nhân cần tách biệt

### 2.1. Repository không tồn tại hoặc không còn ở vị trí được hỏi

Các khả năng:

- Repository chưa từng được tạo hoặc chưa hoàn tất provisioning.
- Repository đã bị xóa hoặc archive theo chính sách của tổ chức.
- Repository được chuyển sang workspace/project khác.
- Repository đã đổi tên hoặc slug.
- User đang kiểm tra nhầm workspace, project hoặc Bitbucket instance.
- Migration/restore tạo repository đích với slug mới.

Chỉ kết luận repository không tồn tại sau khi **workspace/project/repository owner hoặc admin** xác minh đúng phạm vi và trạng thái trên Bitbucket. Việc một user không nhìn thấy repository không chứng minh repository đã bị xóa.

### 2.2. URL sai hoặc đã lỗi thời

Các lỗi thường gặp:

- Sai hostname, domain, port hoặc context path.
- Nhầm Bitbucket Cloud workspace ID với username hoặc workspace display name.
- Nhầm project name với project key trong Data Center.
- Dùng repository display name thay cho repository slug.
- Sai chữ hoa/thường, dấu gạch nối hoặc phần .git.
- Dùng URL HTTPS nhưng cấu hình SSH, hoặc ngược lại.
- Dùng URL trước khi repository được rename/move.
- Thiếu /scm/ trong HTTPS URL Data Center hoặc thêm /scm/ vào SSH URL.
- Git insteadOf rewrite URL thành một host/protocol khác.

### 2.3. User hoặc credential không có quyền

Các khả năng:

- Đang đăng nhập sai Atlassian account hoặc Bitbucket account.
- SSH agent không gửi đúng private key; key chưa được thêm vào account.
- HTTPS Credential Manager đang dùng credential cũ.
- Token hết hạn, bị revoke hoặc thiếu scope.
- User chưa được thêm vào workspace/project/repository.
- Group membership hoặc quyền kế thừa chưa được đồng bộ.
- User có quyền Read nhưng đang thử push.
- Branch permissions/restrictions chặn push vào branch cụ thể.
- Cloud workspace có IP allowlist hoặc yêu cầu two-step verification.

### 2.4. Vì sao thông báo lỗi có thể gây nhầm lẫn?

Bitbucket Cloud có thể trả về thông báo:

~~~text
The requested repository either does not exist or you do not have access.
If you believe this repository exists and you have access, make sure you're authenticated.
fatal: Could not read from remote repository.
~~~

Thông báo này có chủ ý gộp hai khả năng: sai repository path và thiếu quyền/xác thực. Không dùng một dòng lỗi này làm bằng chứng xóa repository. Trước tiên xác minh URL, account và credential.

## 3. Quy trình chẩn đoán tổng thể

### 3.1. Thứ tự kiểm tra

Thực hiện theo thứ tự dưới đây để tránh thay đổi quyền hoặc credential khi chưa xác định đúng nguyên nhân:

1. **Xác định đúng sản phẩm:** Cloud hay Data Center; ghi hostname và version nếu là Data Center.
2. **Lấy lại URL chuẩn:** mở repository trong giao diện Bitbucket, chọn **Clone**, sao chép URL đúng protocol.
3. **Xác minh vị trí:** kiểm tra workspace/project/repository trong giao diện bằng đúng account.
4. **Kiểm tra local remote:** chạy lệnh Git remote và xem URL rewrite rules.
5. **Kiểm tra danh tính:** xác minh account đang dùng cho HTTPS hoặc SSH key đang được offer.
6. **Thử thao tác chỉ đọc:** chạy Git ls-remote với clone URL.
7. **Kiểm tra quyền Read:** nhờ project/repository admin đối chiếu quyền của user/group/token.
8. **Nếu clone thành công nhưng push thất bại:** kiểm tra Write permission, branch restrictions và token scope.
9. **Nếu vẫn chưa rõ:** gửi admin bằng chứng đã redact secrets; không gửi private key, token hoặc credential.

### 3.2. Sơ đồ quyết định

~~~mermaid
flowchart TD
    A["Git clone/fetch/push lỗi"] --> B["Lấy URL từ Clone dialog"]
    B --> C{"URL và host/path có khớp?"}
    C -->|No| D["Sửa remote URL / kiểm tra rename, move, workspace, project key"]
    D --> E["Thử git ls-remote"]
    C -->|Yes| F["Mở repository bằng đúng account"]
    F --> G{"Repository hiển thị?"}
    G -->|No| H["Kiểm tra account, workspace/project, owner/admin xác minh tồn tại"]
    G -->|Yes| I["Kiểm tra HTTPS credential hoặc SSH key"]
    I --> J{"git ls-remote thành công?"}
    J -->|No| K["Kiểm tra Read permission, token scope, IP/2SV, SSH key và proxy"]
    J -->|Yes| L{"Chỉ push bị lỗi?"}
    L -->|Yes| M["Kiểm tra Write permission, branch permissions và push token scope"]
    L -->|No| N["Kiểm tra thao tác khác / log có kiểm soát"]
    H --> O["Admin xác minh trạng thái repository và quyền"]
    K --> O
~~~

Sơ đồ chỉ ra thứ tự điều tra, không phải quy tắc diễn giải HTTP status. Một bước có thể phát hiện nhiều nguyên nhân; ghi lại kết quả trước khi chuyển sang bước tiếp theo.

## 4. Xác minh đúng repository và Clone URL

### 4.1. Dùng giao diện Bitbucket làm nguồn URL chuẩn

1. Đăng nhập vào đúng Bitbucket account.
2. Mở đúng workspace/project.
3. Chọn repository từ danh sách.
4. Vào **Clone** hoặc **Clone this repository**.
5. Chọn HTTPS hoặc SSH.
6. Sao chép nguyên URL được hiển thị.
7. So sánh với URL đang lưu trong local repository.

Không tự ghép URL từ tên hiển thị. Repository display name có thể khác slug; project name có thể khác project key; workspace display name có thể khác workspace ID.

### 4.2. URL thường gặp trên Bitbucket Cloud

Ví dụ minh họa:

~~~text
HTTPS:
https://bitbucket.org/acme-platform/payments-api.git

SSH:
git@bitbucket.org:acme-platform/payments-api.git
~~~

Một số Clone dialogs hoặc cấu hình có thể hiển thị username trong HTTPS URL hoặc host SSH chuyên biệt như ssh.bitbucket.org. Hãy dùng chính xác URL từ giao diện của workspace, không thay hostname chỉ vì ví dụ trong tài liệu khác.

Trong Cloud:

- acme-platform là workspace ID/slug.
- payments-api là repository slug.
- Workspace ID không nhất thiết bằng tên hiển thị hoặc email của user.
- Nếu workspace ID đổi, mọi remote, CI configuration, submodule URL và script dùng ID cũ cần được cập nhật.

### 4.3. URL thường gặp trên Bitbucket Data Center

Ví dụ minh họa với context path mặc định:

~~~text
HTTPS:
https://bitbucket.example.com/scm/PAY/payments-api.git

SSH (port mặc định):
ssh://git@bitbucket.example.com:7999/PAY/payments-api.git
~~~

Trong Data Center:

- bitbucket.example.com là hostname/base URL được cấu hình.
- /scm/ thường có trong HTTPS Git clone URL.
- PAY là **project key**, không phải project display name.
- payments-api là repository slug.
- SSH thường nghe trên port 7999, nhưng administrator có thể cấu hình port forwarding hoặc SSH base URL khác.
- Nếu Data Center chạy sau reverse proxy với context path, clone URL phải phản ánh cấu hình public URL đó.

Nếu SSH dùng port không chuẩn, URL cần có dạng ssh:// để Git hiểu đúng port và path. Cấu hình host:port/path có thể bị Git phân tích như cú pháp SCP thay vì URL có port.

### 4.4. Các dấu hiệu URL sai

| Dấu hiệu | Kiểm tra |
| --- | --- |
| Browser mở được trang login nhưng không mở repository | Đăng nhập đúng account; xác minh workspace/project/repository path. |
| Cloud URL chứa username/workspace không đúng | So sánh workspace ID từ Clone dialog. |
| Data Center HTTPS URL thiếu /scm/ | Sao chép lại HTTPS URL từ Clone dialog. |
| Data Center URL dùng project display name | Thay bằng project key lấy từ URL chuẩn. |
| SSH báo kết nối tới port 22 trong khi DC dùng 7999 | Kiểm tra port và SSH base URL. |
| Remote vẫn trỏ host cũ sau migration/rename | Cập nhật origin và các submodules/CI references. |
| Repository vừa được move/rename | Lấy URL mới từ repository đích; cập nhật mọi consumer. |
| URL có khoảng trắng/ký tự đặc biệt | Không tự encode hoặc decode tùy tiện; copy Clone URL chính thức. |

## 5. Kiểm tra remote URL và Git URL rewriting

### 5.1. Xem remote hiện tại

Trong thư mục repository:

~~~bash
git remote -v
git remote get-url origin
git remote get-url --push origin
~~~

Kết quả cho biết URL dùng khi fetch và push. Hai URL có thể khác nhau do cấu hình pushurl; đừng giả định push dùng cùng endpoint với fetch.

Nếu repository chưa có remote origin, kiểm tra lệnh git remote để xem remote thực tế có tên khác không.

### 5.2. Kiểm tra URL rewrite insteadOf

Git cho phép rewrite URL theo cấu hình url.*.insteadOf. Một rule sai có thể biến SSH URL thành HTTPS URL hoặc thay hostname/workspace ngoài ý muốn.

~~~bash
git config --show-origin --get-regexp '^url\..*\.insteadof$'
~~~

Nếu lệnh không trả kết quả, có thể không có rule insteadOf được cấu hình. Nếu có, xem file nguồn (system, global, local) và xác minh rule có phù hợp không. Chỉ sửa đúng rule sai; không xóa toàn bộ Git config.

Atlassian có ghi nhận trường hợp developer dùng SSH clone nhưng Git rewrite SSH URL thành HTTPS URL sai, dẫn đến lỗi “repository not found or no access” dù quyền thực tế không có vấn đề.

### 5.3. Kiểm tra nhiều file config

~~~bash
git config --list --show-origin
~~~

Tập trung vào:

- remote.origin.url
- remote.origin.pushurl
- url.*.insteadOf
- core.sshCommand
- credential.helper
- http.*.extraheader nếu tổ chức dùng cấu hình xác thực tập trung

Khi chia sẻ output, redact usernames nhạy cảm, embedded credentials, token, Authorization headers và URL nội bộ. Không paste nguyên credential config lên ticket công khai.

### 5.4. Cập nhật remote sau khi xác minh URL

~~~bash
# Thay URL fetch/pull
git remote set-url origin <correct-clone-url>

# Nếu push phải dùng URL khác, cấu hình riêng sau khi được xác nhận
git remote set-url --push origin <correct-push-url>

# Xác minh lại
git remote -v
~~~

Lệnh trên chỉ sửa cấu hình remote trong repository local; không thay đổi repository trên Bitbucket. Dùng URL do Clone dialog cung cấp và xác nhận quyền trước khi push.

## 6. Xác minh user và authentication

### 6.1. HTTPS: đúng account và credential

Nếu dùng HTTPS:

1. Mở Bitbucket trong browser và xác nhận account/email đang đăng nhập.
2. Kiểm tra Git Credential Manager hoặc credential helper đang chọn đúng account.
3. Nếu gần đây đổi password/token, credential cache cũ có thể vẫn được dùng.
4. Cập nhật credential cho đúng host trong Credential Manager/Keychain theo quy trình của tổ chức.
5. Dùng token hiện được hỗ trợ với scope tối thiểu cần thiết.

**Không dùng password đăng nhập web làm Git password nếu Bitbucket yêu cầu token hoặc Git Credential Manager.** Bitbucket Cloud đã kết thúc App passwords; không tạo cấu hình mới dựa trên App passwords. Dùng API/access tokens hoặc SSH keys theo tài liệu Cloud hiện hành. Với Data Center, dùng personal/repository/project HTTP access token nếu version và chính sách instance hỗ trợ.

Không đưa token vào URL, shell history, source code hoặc log. Không chia sẻ token cho admin để test hộ; admin có thể kiểm tra quyền bằng account riêng.

### 6.2. SSH: xác minh key đang được sử dụng

Kiểm tra key có trong SSH agent:

~~~bash
ssh-add -l
~~~

Nếu danh sách rỗng, key có thể chưa được nạp vào agent. Trên Windows, macOS và Linux, cách bật SSH agent phụ thuộc hệ điều hành; dùng hướng dẫn phù hợp và chỉ nạp private key do chính user sở hữu.

Bitbucket Cloud:

~~~bash
ssh -T -vvv git@ssh.bitbucket.org
~~~

Bitbucket Data Center, nếu dùng SSH port mặc định:

~~~bash
ssh -T -vvv -p 7999 git@bitbucket.example.com
~~~

Kết quả SSH test chỉ xác minh kết nối/authentication tới SSH endpoint. Bitbucket Cloud không cung cấp shell tương tác; thông báo shell access bị disable có thể xuất hiện ngay cả khi SSH authentication thành công.

### 6.3. Đọc lỗi SSH

| Thông báo | Ý nghĩa cần kiểm tra |
| --- | --- |
| Permission denied (publickey) | Server không chấp nhận key được offer; kiểm tra key trong agent, public key trên account, key expiry và SSH config. Chưa thể kết luận repository không tồn tại. |
| Could not resolve hostname | DNS/hostname sai hoặc không phân giải được. |
| Connection timed out | Firewall, route, VPN, proxy hoặc host không phản hồi. |
| Connection refused | Host reachable nhưng port không có service lắng nghe hoặc firewall reject. |
| REMOTE HOST IDENTIFICATION HAS CHANGED | Host key đã đổi; xác minh với admin trước khi cập nhật known_hosts. Không xóa cảnh báo một cách mù quáng. |
| The requested repository either does not exist or you do not have access | SSH có thể đã tới Bitbucket nhưng repo path hoặc quyền còn sai; xác minh cả hai. |
| Could not read from remote repository | Thông báo tổng quát; xem các dòng trước đó để tìm lỗi SSH/auth/path thực sự. |

### 6.4. Kiểm tra SSH config và nhiều key

Khi một máy có nhiều SSH keys:

- SSH agent có thể offer key cho account khác.
- ~/.ssh/config có thể map alias/host tới key sai.
- IdentitiesOnly hoặc IdentityFile có thể giới hạn key được offer.
- Key có thể đã bị xóa, hết hạn hoặc không còn gắn với account.

Kiểm tra:

~~~bash
ssh -G git@ssh.bitbucket.org
ssh -G -p 7999 git@bitbucket.example.com
~~~

Các lệnh ssh -G hiển thị cấu hình hiệu lực, gồm identity files/host/port. Không chia sẻ toàn bộ output nếu có hostname nội bộ hoặc thông tin nhạy cảm. Dùng ssh -vvv để xác định fingerprint key được offer; chỉ gửi cho admin phần log đã redact.

## 7. Thử thao tác chỉ đọc trước

### 7.1. Dùng git ls-remote

git ls-remote kiểm tra khả năng truy cập Git refs mà không clone toàn bộ repository và không ghi thay đổi:

~~~bash
git ls-remote <clone-url>
~~~

Hoặc chỉ liệt kê branch refs:

~~~bash
git ls-remote --heads <clone-url>
~~~

Diễn giải:

- **Có refs:** URL, authentication và quyền đọc Git đủ cho thao tác này.
- **Không có refs nhưng exit code 0:** repository có thể rỗng hoặc chưa có refs; không kết luận repo bị xóa.
- **Authentication error:** kiểm tra HTTPS credential/SSH key.
- **Repository not found/no access:** tiếp tục kiểm tra URL và Read permission; thông báo vẫn có thể gộp hai nguyên nhân.
- **Timeout/DNS/TLS:** xử lý network trước; chưa phải bằng chứng về repository hay permission.

### 7.2. So sánh browser và Git

| Kết quả | Hướng điều tra ưu tiên |
| --- | --- |
| Browser không thấy repo, Git cũng lỗi | Đúng account/workspace/project? Admin xác minh repo tồn tại và trạng thái. |
| Browser thấy repo, Git HTTPS lỗi | Credential helper, token, URL, proxy hoặc credential cache. |
| Browser thấy repo, Git SSH lỗi | SSH key/agent/config/host/port. |
| git ls-remote thành công, git push lỗi | Write permission, branch restrictions, token write scope hoặc pre-receive hook. |
| User A clone được, User B không | Account/key/token của B, membership/group/permission hoặc policy theo IP/2SV. |
| Mọi user đều lỗi, admin cũng không thấy | Sai URL, repository moved/deleted, host/proxy/service issue; admin kiểm tra audit/state. |

### 7.3. Không dùng push để thử quyền đọc

Không chạy git push, git push --force, xóa branch hoặc tạo tag chỉ để kiểm tra clone access. Push có thể thay đổi dữ liệu thật. Nếu cần xác minh Write permission, tạo branch thử nghiệm theo quy trình được repository owner duyệt và push một commit vô hại; sau đó dọn branch theo policy.

## 8. Phân biệt HTTP 401, 403 và 404

HTTP status là tín hiệu chẩn đoán, không phải phán quyết cuối cùng. Status có thể đến từ Bitbucket, reverse proxy, WAF, SSO gateway hoặc IP allowlist.

| Status | Ý nghĩa phổ biến | Cần kiểm tra |
| --- | --- | --- |
| **401 Unauthorized** | Request thiếu hoặc có credential không hợp lệ. | Token/credential, account, token expiry, auth scheme, SSO/proxy. |
| **403 Forbidden** | Server hiểu request nhưng policy từ chối. | Permission, token scope, IP allowlist, two-step verification, workspace policy, branch restriction khi push. |
| **404 Not Found** | Resource không tồn tại hoặc server không tiết lộ resource cho user hiện tại. | URL, workspace/project/repo slug, visibility, account và Read permission. |
| **301/302 Redirect** | URL chuyển hướng sang host/path khác. | Base URL, HTTP→HTTPS, context path, login/SSO redirect và Git client handling. |
| **5xx** | Server, proxy hoặc dependency gặp lỗi. | Service health, reverse proxy, logs, database/storage và incident status. |

### 8.1. Bitbucket Cloud: trường hợp 403

Atlassian ghi nhận một số trường hợp Git operation trả 403 vì:

- IP address chưa được admin đưa vào allowlist.
- Workspace yêu cầu bật two-step verification.
- User không có quyền hoặc đang dùng sai account/credential.
- Token thiếu permission phù hợp.

Nếu cùng một URL hoạt động với user A nhưng trả 403 với user B, so sánh account, token, IP egress và policy áp dụng cho từng user. Không yêu cầu admin tắt allowlist hoặc two-step verification chỉ để thử; xác minh policy trước.

### 8.2. Bitbucket Data Center: kiểm tra proxy và base URL

Trong Data Center, response có thể đi qua reverse proxy/load balancer. Một URL sai context path có thể trả 404 từ proxy trước khi request đến Bitbucket. Một request chưa đăng nhập có thể bị redirect tới SSO hoặc trả 401/403 theo cấu hình.

Admin nên đối chiếu:

- Public base URL và context path.
- Reverse proxy rewrite rules.
- HTTPS/SSH clone URL được Bitbucket sinh ra.
- Authentication provider/SSO.
- Application logs và proxy access logs cùng timestamp.

Không chỉ nhìn status từ Git client để kết luận database không có repository.

## 9. Kiểm tra quyền trên Bitbucket Cloud

### 9.1. Quyền Read, Write và Admin

Đối với private repository Cloud, user hoặc group cần được cấp quyền:

| Quyền | Khả năng chính |
| --- | --- |
| **Read** | Xem, clone và fork repository; không push. |
| **Write** | Đọc và đóng góp bằng cách push thay đổi theo policy. |
| **Admin** | Quản trị repository, settings và quyền truy cập. |

Repository public có thể cho phép đọc mà không cần được cấp membership, nhưng thao tác ghi vẫn cần quyền phù hợp.

### 9.2. Project permissions

Cloud project permissions có các mức Admin, Create, Write và Read. Quyền project được áp dụng cho repositories trong project:

- **Read** cho phép xem project và đọc repositories thuộc project.
- **Write** cho phép truy cập/chỉnh sửa nội dung repositories.
- **Create** bao gồm quyền Write và tạo repositories.
- **Admin** quản lý project và repositories trong phạm vi project.

Repository-level permission cũng có thể được cấp riêng. Khi điều tra, kiểm tra cả project permission lẫn repository permission; đừng chỉ nhìn danh sách access riêng của repository.

### 9.3. Kiểm tra đúng user/group

Repository/project admin cần xác minh:

1. Email/Atlassian account mà developer đang dùng.
2. User có thuộc workspace không.
3. User có trong group được cấp quyền không.
4. Group có membership đúng không.
5. Group có bị disable hoặc provision sai qua SCIM/IdP không.
6. Repository có private hay public.
7. Project permission có cấp Read kế thừa không.
8. Repository permission có bị thay đổi hoặc giới hạn không.

Không cấp Admin để “thử cho nhanh”. Nếu chỉ cần clone/fetch, cấp Read tối thiểu.

### 9.4. Token scopes không giống quyền user

Token có thể có scope riêng. Một token có thể xác thực thành công nhưng không được phép đọc repository hoặc gọi Pull Request API.

Ví dụ:

- API token/repository access token cần repository Read scope cho source code.
- Pull request API cần scope Pull requests tương ứng; repository Read không tự động cấp quyền đọc PR API.
- Push cần repository Write scope cùng quyền user/token trên repository.
- Project/workspace/repository access tokens có phạm vi và tính năng khác nhau; kiểm tra loại token và plan.

Nếu browser và Git clone bằng user account hoạt động nhưng REST API bằng token trả 403, điều tra token scope trước khi thay repository permissions.

## 10. Kiểm tra quyền trên Bitbucket Data Center

### 10.1. Project permission và repository permission

Data Center dùng permission theo nhiều lớp:

- **Project permissions** áp dụng cho repositories trong project và thường được kế thừa xuống repository.
- **Repository permissions** bổ sung hoặc điều chỉnh quyền trên một repository cụ thể.
- Cấu hình của project admin có thể hạn chế repository admin thay đổi repository settings/permissions.

Với Git clone/fetch, user cần **Read** trên repository, trực tiếp hoặc thông qua project/group permission.

### 10.2. Mức quyền repository

| Quyền | Ý nghĩa cho Git |
| --- | --- |
| **Read** | Browse, clone và pull repository. |
| **Write** | Có quyền ghi/push, subject to branch permissions và server-side hooks. |
| **Admin** | Quản lý repository settings và permissions; bao gồm quyền cao hơn. |

Project permission có thể cấp quyền đọc/ghi cho tất cả repositories trong project. Vì vậy, kiểm tra cả Project settings → Permissions và Repository settings → Permissions.

### 10.3. Personal SSH key và access key

- **Personal SSH key** gắn với Bitbucket user; thao tác dùng danh tính và permissions của user đó.
- **Repository/project access key** thường dùng cho truy cập tự động theo phạm vi cấu hình; không đồng nhất với personal user key.
- SSH access phải được admin bật trên instance.
- SSH key có thể có expiry policy; kiểm tra key còn hiệu lực.

Nếu SSH auth thành công nhưng user không có Read permission, Git operation vẫn có thể bị từ chối.

### 10.4. HTTP access tokens

Data Center có thể hỗ trợ personal, project hoặc repository HTTP access tokens tùy version. Kiểm tra:

- Token có còn hiệu lực và chưa bị revoke.
- Token thuộc đúng user/project/repository.
- Token có scope Read cho clone/fetch.
- Token có scope Write nếu push.
- Token có scope Pull request nếu gọi API PR.
- User/token owner vẫn còn quyền trên project/repository.

Token scope không nên rộng hơn yêu cầu. Không chia sẻ token trong ticket hoặc chat; nếu nghi ngờ token lộ, revoke/rotate theo quy trình.

## 11. Clone thành công nhưng push thất bại

Đây thường là trường hợp **thiếu Write permission** hoặc branch policy, không phải repository không tồn tại.

### 11.1. Phân biệt Read với Write

- Clone/fetch cần quyền đọc.
- Push cần quyền ghi.
- Push tới protected branch còn chịu branch permissions, merge policy và server-side hooks.
- Push bằng token cần cả token scope Write lẫn quyền của token owner.

Nếu git ls-remote và git fetch thành công nhưng git push bị từ chối, không thay URL ngay. Kiểm tra quyền ghi và branch restriction trước.

### 11.2. Lỗi branch permission

Các dấu hiệu:

- Push vào branch feature được nhưng push vào main bị từ chối.
- User được phép tạo branch nhưng không được cập nhật branch release.
- Push bị từ chối bởi pre-receive hook/branch restriction.
- User có repository Write nhưng branch policy chỉ cho phép merge qua PR.

Khắc phục theo policy:

1. Xác minh branch đích.
2. Xem branch permissions/branch restrictions.
3. Tạo branch làm việc riêng nếu policy yêu cầu.
4. Mở Pull Request để merge.
5. Chỉ thay đổi branch rule khi owner/admin phê duyệt.

### 11.3. Không nhầm API scope với Git permission

Một token có thể clone được nhưng không tạo/approve/merge PR qua REST API nếu thiếu Pull Request scope. Ngược lại, token có PR scope không có nghĩa nó có quyền đọc source code. Cấp scope riêng cho từng chức năng cần dùng.

## 12. Các lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Bước xác minh tiếp theo |
| --- | --- | --- |
| repository not found trên HTTPS | Sai URL, repo không tồn tại hoặc user thiếu Read | Copy Clone URL, mở bằng đúng account, kiểm tra Read permission. |
| repository does not exist or you do not have access | Cloud cố ý gộp missing và access denied | Kiểm tra workspace/repo slug, HTTPS credential/SSH key và quyền. |
| Permission denied (publickey) | SSH key không được chấp nhận | ssh-add -l, ssh -vvvT, kiểm tra public key trên đúng account. |
| Could not read from remote repository | SSH/auth/path/network; thông báo tổng quát | Đọc các dòng lỗi phía trên, test SSH endpoint và git ls-remote. |
| HTTP 401 | Credential thiếu/sai/hết hạn | Cập nhật credential/token cho đúng host và account. |
| HTTP 403 | Permission, token scope, IP allowlist, 2SV hoặc branch policy | Đọc response body, kiểm tra policy và thao tác đang chạy. |
| HTTP 404 | URL sai, resource thiếu hoặc bị ẩn do thiếu quyền | Xác minh từ Clone dialog và nhờ admin kiểm tra trạng thái. |
| Browser thấy repo nhưng Git không clone | Credential cache, SSH key, protocol, URL rewrite | Kiểm tra git remote -v, credential helper và SSH config. |
| User A clone được, User B không | User B sai account/key hoặc thiếu membership | So sánh identity, group, Read permission và IP policy. |
| Clone được nhưng push không được | Chỉ có Read, thiếu Write hoặc branch restriction | Kiểm tra Write permission, token scope và branch rule. |
| Clone URL Cloud trỏ workspace cũ | Workspace ID đổi hoặc repo đã chuyển | Lấy Clone URL mới, cập nhật remote và CI config. |
| DC HTTPS trả 404 nhưng UI hoạt động | Thiếu /scm/, sai context path hoặc proxy rewrite | Copy HTTPS Clone URL, kiểm tra base URL/proxy. |
| DC SSH timeout | Sai host/port hoặc firewall/VPN | Kiểm tra SSH base URL, port 7999/port forwarding và route. |
| SSH tới DC trả Connection refused | SSH access chưa bật hoặc port không lắng nghe | Admin kiểm tra SSH service/listener và firewall. |
| Cloud 403 nói IP phải được whitelist | IP egress không nằm trong allowlist | Xác minh public egress IP và policy với workspace admin. |
| Cloud 403 yêu cầu two-step verification | Workspace/org policy yêu cầu 2SV | Hoàn tất 2SV bằng account đúng theo policy. |
| SSH clone lại gọi HTTPS | Git insteadOf rewrite URL | Kiểm tra url.*.insteadOf và file nguồn. |
| API repo call thành công nhưng PR API trả 403 | Token có repo Read nhưng thiếu PR scope | Cấp đúng Pull Request scope nếu workflow cần. |

## 13. Quy trình sửa lỗi theo tình huống

### 13.1. Admin xác nhận repository tồn tại

Admin/repository owner nên:

1. Mở đúng Bitbucket instance hoặc Cloud workspace.
2. Tìm project theo project key/name.
3. Tìm repository theo slug/name.
4. Kiểm tra repository có bị move, rename, archive hoặc delete không.
5. Kiểm tra Clone dialog sinh URL nào.
6. Kiểm tra audit/event logs nếu repository đã bị xóa/chuyển.
7. Xác nhận trạng thái bằng một admin account có quyền quản trị.

Không gửi URL private repo lên diễn đàn công khai. Nếu cần chia sẻ với support, dùng ticket riêng và chỉ cung cấp phần tối thiểu.

### 13.2. User xác nhận URL

1. Mở repository bằng browser.
2. Copy URL từ Clone dialog.
3. So sánh host, workspace/project, repo slug, protocol, port và context path.
4. Kiểm tra git remote -v.
5. Kiểm tra URL rewrite.
6. Cập nhật remote sau khi xác nhận đúng destination.
7. Chạy git ls-remote trước khi clone/fetch lại.

### 13.3. Admin xác nhận quyền

1. Xác nhận account/email mà user đang dùng.
2. Xác nhận user active và đúng workspace/instance.
3. Kiểm tra group membership.
4. Kiểm tra project-level Read.
5. Kiểm tra repository-level Read.
6. Kiểm tra token scope hoặc SSH key identity.
7. Chỉ cấp quyền tối thiểu cần thiết.
8. Yêu cầu user thử lại git ls-remote.

### 13.4. Xử lý credential cache

Nếu user dùng sai HTTPS credential:

- Xác định host chính xác (bitbucket.org hoặc hostname Data Center).
- Mở Git Credential Manager/Windows Credential Manager/Keychain tương ứng.
- Cập nhật hoặc xóa entry riêng của host/account liên quan theo chính sách.
- Chạy lại Git command để đăng nhập bằng credential hiện hành.
- Kiểm tra git remote -v không chứa token.

Không xóa toàn bộ credential store nếu máy còn dùng nhiều Git hosts khác.

## 14. Thu thập bằng chứng để chuyển admin

Khi đã kiểm tra URL, account và credential mà vẫn lỗi, gửi một báo cáo ngắn gồm:

| Trường | Ví dụ nội dung |
| --- | --- |
| Product | Bitbucket Cloud hoặc Data Center |
| Source host | bitbucket.org hoặc bitbucket.example.com |
| Project/workspace | Project key hoặc workspace ID |
| Repository | Repository slug |
| Protocol | HTTPS hoặc SSH |
| Operation | Clone, fetch, pull, push hoặc REST API |
| Timestamp | Thời điểm lỗi kèm timezone |
| User identity | Username/email đã redact theo chính sách |
| Exact command | Lệnh đã chạy, bỏ credential/token |
| Exact error | Toàn bộ thông báo lỗi đã redact |
| Browser check | User có mở repository bằng account này được không |
| Read test | git ls-remote PASS/FAIL |
| SSH test | Key fingerprint/SSH auth result nếu dùng SSH |
| Network | VPN/IP egress, proxy, DNS/port result |
| Other users | User khác có gặp lỗi tương tự không |

Không gửi:

- Private SSH key.
- Access token/API token/HTTP access token.
- Password, cookie hoặc session token.
- Authorization header.
- URL có embedded secret.
- Repository source code hoặc file nhạy cảm nếu chưa được phê duyệt.

### 14.1. Mẫu báo cáo

~~~text
Product: Bitbucket Cloud / Data Center
Host: ...
Workspace / Project key: ...
Repository slug: ...
Clone URL protocol: HTTPS / SSH
Operation: clone / fetch / push / API
Timestamp + timezone: ...
Account identity (redacted): ...
Browser access with same account: PASS / FAIL
Clone URL copied from Bitbucket UI: YES / NO
git remote -v checked: YES / NO
URL rewrite checked: YES / NO
git ls-remote: PASS / FAIL
HTTPS credential / SSH key test: ...
Read permission verified by admin: PASS / FAIL / PENDING
Write permission/branch rule (if push): ...
HTTP status / SSH error: ...
Network/VPN/IP allowlist: ...
Other users affected: ...
Evidence/logs (redacted): ...
Requested admin action: verify repository / verify URL / verify permissions / inspect proxy
~~~

## 15. Case study: repository báo không tồn tại nhưng thực tế vẫn có

### 15.1. Tình huống

Developer A và Developer B cùng làm project PAY. Repository payments-api vẫn mở được trên browser của A. B chạy:

~~~bash
git clone git@bitbucket.org:acme-platform/payments-api.git
~~~

Git trả về:

~~~text
The requested repository either does not exist or you do not have access.
fatal: Could not read from remote repository.
~~~

### 15.2. Điều tra

1. Admin xác nhận repository vẫn tồn tại và URL Clone dialog đúng.
2. A clone thành công từ cùng workspace.
3. B mở browser bằng một Atlassian account khác với account đã được cấp quyền.
4. ssh-add -l cho thấy SSH agent có nhiều keys.
5. ssh -vvvT git@ssh.bitbucket.org cho thấy key được offer không phải key gắn với account có quyền.
6. Sau khi cấu hình đúng SSH identity và kiểm tra lại fingerprint, git ls-remote thành công.

### 15.3. Kết luận

Repository không bị xóa và URL không sai. Nguyên nhân là SSH client dùng sai key/account. Không cần cấp thêm quyền repository hoặc thay đổi workspace policy.

## 16. Bài thực hành: phân loại lỗi Git

### 16.1. Mục tiêu lab

Dùng repository giả lập để phân loại ba nhóm lỗi. Không thay đổi quyền trên production và không dùng token thật trong ví dụ.

~~~text
Bitbucket product: Cloud or Data Center lab
Workspace / Project: DEVTOOLS
Repository: sample-api
User A: read + write
User B: no repository access
User C: read only
Protocols: HTTPS and SSH
~~~

### 16.2. Phần A — URL validation

1. Copy HTTPS và SSH Clone URL từ giao diện.
2. Ghi host, workspace/project key, repo slug, port và context path.
3. Tạo một URL giả sai workspace/repo slug.
4. Chạy git ls-remote với URL đúng và URL sai.
5. Ghi lại lỗi và xác nhận admin có nhìn thấy repository thật.

### 16.3. Phần B — Authentication

1. Nạp đúng SSH key của User A.
2. Chạy SSH test tới Bitbucket.
3. Dùng key khác không được gắn với User A trong lab.
4. So sánh fingerprint key được offer và kết quả auth.
5. Thử HTTPS với credential hợp lệ và credential giả.
6. Ghi rõ lỗi nào xảy ra ở lớp authentication.

### 16.4. Phần C — Permission

1. User A chạy git ls-remote: kỳ vọng PASS.
2. User B chạy git ls-remote: kỳ vọng bị từ chối.
3. User C chạy git ls-remote: kỳ vọng PASS vì có Read.
4. User C thử push vào branch lab: kỳ vọng bị từ chối nếu chỉ có Read.
5. Cấp Write cho User C trong lab theo policy.
6. Thử push branch lab và kiểm tra branch restriction riêng.

### 16.5. Phần D — Git URL rewrite

1. Ghi git remote -v.
2. Thêm một insteadOf rule trong Git config local lab để rewrite host.
3. Quan sát URL hiệu lực và lỗi.
4. Xác định file config chứa rule.
5. Xóa đúng rule lab.
6. Chạy lại git ls-remote và xác nhận URL chuẩn.

### 16.6. Mẫu kết quả

~~~text
Test case: ...
Product: Cloud / Data Center
User: A / B / C
Clone URL source: Clone dialog / manually typed
URL host/path verified: PASS / FAIL
Authentication: PASS / FAIL
Read permission: PASS / FAIL
Write permission: PASS / FAIL / NOT TESTED
Branch policy: PASS / FAIL / NOT TESTED
git ls-remote: PASS / FAIL
Observed status/error: ...
Root cause category: MISSING_REPO / WRONG_URL / AUTH / READ_PERMISSION / WRITE_PERMISSION / BRANCH_POLICY / NETWORK
Evidence: ...
Remediation: ...
~~~

### 16.7. Tiêu chí hoàn thành

| Tiêu chí | Đạt khi |
| --- | --- |
| **URL** | Xác định đúng workspace/project/repository slug và protocol. |
| **Identity** | Xác minh đúng HTTPS account hoặc SSH key. |
| **Read** | Phân biệt được repository Read với authentication. |
| **Write** | Phân biệt Write permission và branch restriction. |
| **HTTP** | Không kết luận repo missing chỉ từ 403/404. |
| **Evidence** | Có output git ls-remote, timestamp và error đã redact. |
| **Remediation** | Chọn đúng owner để sửa URL, credential hoặc permission. |

## 17. Checklist xử lý sự cố

- [ ] Xác định đang dùng Bitbucket Cloud hay Data Center.
- [ ] Mở đúng workspace/project/repository bằng account cần chẩn đoán.
- [ ] Lấy URL từ Clone dialog, không tự ghép từ display name.
- [ ] Kiểm tra workspace ID, project key, repository slug, hostname, port và context path.
- [ ] Kiểm tra repository có bị rename/move/delete hoặc nằm ở workspace khác không.
- [ ] Chạy git remote -v và xác minh fetch URL/push URL.
- [ ] Kiểm tra Git url.*.insteadOf và file config nguồn.
- [ ] Xác minh HTTPS credential helper đang dùng đúng account/token.
- [ ] Xác minh SSH agent offer đúng key và key gắn với đúng Bitbucket account.
- [ ] Phân biệt Permission denied (publickey) với repository-not-found.
- [ ] Chạy git ls-remote trước khi clone lại hoặc thử push.
- [ ] Kiểm tra HTTP 401/403/404 trong ngữ cảnh proxy, SSO, IP allowlist và policy.
- [ ] Kiểm tra project-level và repository-level Read permission.
- [ ] Kiểm tra token scope phù hợp với Git/API operation.
- [ ] Nếu clone được nhưng push lỗi, kiểm tra Write permission và branch restrictions.
- [ ] Không cấp Admin chỉ để thử.
- [ ] Không push/force-push hoặc xóa branch để kiểm tra Read access.
- [ ] Redact secrets trước khi gửi log/ticket.
- [ ] Gửi admin timestamp, exact command, exact error và kết quả browser/ls-remote.

## 18. Ghi nhớ

- Ba nhóm nguyên nhân chính là **repository không tồn tại**, **URL sai** và **user/credential thiếu quyền**.
- Bitbucket Cloud có thể dùng chung thông báo “repository không tồn tại hoặc bạn không có quyền”; 403/404 không đủ để chứng minh repository đã bị xóa.
- Luôn lấy Clone URL từ giao diện; Cloud dùng workspace ID/repository slug, Data Center dùng project key/repository slug và thường có /scm/ trong HTTPS URL.
- git remote -v cho biết URL fetch/push; kiểm tra cả url.*.insteadOf vì Git có thể rewrite URL.
- Permission denied (publickey) là lỗi SSH key/authentication; không phải bằng chứng repository không tồn tại.
- git ls-remote là phép thử read-only hữu ích để xác minh Git access.
- Cloud 403 có thể do permission, token scope, IP allowlist hoặc yêu cầu two-step verification.
- Data Center project permissions có thể được kế thừa xuống repository; kiểm tra cả project và repository permissions.
- Read cho phép clone/fetch; Write cho phép push theo policy. Branch permissions có thể chặn push dù clone thành công.
- API token scopes cho repository và pull requests là riêng biệt; clone thành công không chứng minh token có quyền đọc PR API.
- Không cấp quyền rộng, tắt policy hoặc chia sẻ token/private key để khắc phục lỗi tạm thời.

## Tài liệu tham khảo chính thức

- [Atlassian — Clone a Git repository (Bitbucket Cloud)](https://support.atlassian.com/bitbucket-cloud/docs/clone-a-git-repository/)
- [Atlassian — Change the remote URL to your repository (Bitbucket Cloud)](https://support.atlassian.com/bitbucket-cloud/docs/change-the-remote-url-to-your-repository/)
- [Atlassian — Troubleshooting Bitbucket Git issues (Cloud)](https://support.atlassian.com/bitbucket-cloud/kb/troubleshooting-bitbucket-git-issues/)
- [Atlassian — The requested repository either does not exist or you do not have access error in SSH Git operations](https://support.atlassian.com/bitbucket-cloud/kb/the-requested-repository-either-does-not-exist-or-you-do-not-have-access-error-in-ssh-git-operations/)
- [Atlassian — Error 403 when performing Git operations (Cloud)](https://support.atlassian.com/bitbucket-cloud/kb/error-403-when-performing-git-operations/)
- [Atlassian — Configure SSH and two-step verification (Cloud)](https://support.atlassian.com/bitbucket-cloud/docs/configure-ssh-and-two-step-verification/)
- [Atlassian — Grant repository access to users and groups (Cloud)](https://support.atlassian.com/bitbucket-cloud/docs/grant-repository-access-to-users-and-groups/)
- [Atlassian — Configure project permissions for users and groups (Cloud)](https://support.atlassian.com/bitbucket-cloud/docs/configure-project-permissions-for-users-and-groups/)
- [Atlassian — API token permissions (Cloud)](https://support.atlassian.com/bitbucket-cloud/docs/api-token-permissions/)
- [Atlassian — Repository-level access token permissions (Cloud)](https://support.atlassian.com/bitbucket-cloud/docs/repository-access-token-permissions/)
- [Atlassian — Using repository permissions (Bitbucket Data Center 11.0)](https://confluence.atlassian.com/bitbucketserver/using-repository-permissions-776639771.html)
- [Atlassian — Using project permissions (Bitbucket Data Center 11.0)](https://confluence.atlassian.com/bitbucketserver/using-project-permissions-776639801.html)
- [Atlassian — SSH user keys for personal use (Bitbucket Data Center 11.0)](https://confluence.atlassian.com/bitbucketserver/ssh-user-keys-for-personal-use-776639793.html)
- [Atlassian — Setting up SSH port forwarding (Bitbucket Data Center 10.2)](https://confluence.atlassian.com/bitbucketserver102/setting-up-ssh-port-forwarding-1791788502.html)
- [Atlassian — Troubleshooting Git (Bitbucket Data Center)](https://confluence.atlassian.com/bitbucketserverkb/troubleshooting-git-779171737.html)

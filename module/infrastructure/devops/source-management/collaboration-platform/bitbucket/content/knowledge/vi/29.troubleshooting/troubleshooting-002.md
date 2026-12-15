# Xử lý lỗi HTTPS do token hết hạn, sai phạm vi hoặc credential cache

## Mục tiêu bài học

Trong mô-đun **COLLABORATION_BITBUCKET**, nhóm phát triển dùng Git qua HTTPS để clone, fetch, pull và push repository trên Bitbucket. Git CLI, Sourcetree, IDE, Jenkins và Bitbucket Pipelines có thể lưu thông tin đăng nhập để tự xác thực ở những lần chạy sau.

Khi token hết hạn, bị thu hồi, thiếu scope hoặc Git tiếp tục gửi credential cũ từ cache, thao tác HTTPS thường thất bại với thông báo như **Authentication failed**, **Invalid credentials**, **401 Unauthorized** hoặc **403 Forbidden**. Những lỗi này có thể trông giống nhau, nhưng nguyên nhân và cách xử lý khác nhau.

Bài học tập trung vào ba nhóm nguyên nhân:

1. **Token hết hạn hoặc bị thu hồi:** credential không còn hợp lệ tại Bitbucket.
2. **Sai phạm vi hoặc sai danh tính:** token hợp lệ nhưng không có quyền cho thao tác/repository, hoặc client dùng sai username/authentication scheme.
3. **Credential cache:** Git Credential Manager, Windows Credential Manager, macOS Keychain, Linux Secret Service hoặc helper khác tiếp tục trả credential cũ.

Sau bài học, bạn có thể:

- Phân biệt API token, access token và HTTP access token theo Bitbucket Cloud/Data Center.
- Xác định username và authentication scheme đúng cho từng loại token.
- Kiểm tra expiry, revocation, token scope và quyền thực tế của user/service account.
- Phân biệt lỗi xác thực với lỗi TLS, DNS, proxy, repository URL, branch permission và merge checks.
- Xóa đúng credential cũ khỏi Git helper/cache và yêu cầu Git xác thực lại.
- Cấp token mới với quyền tối thiểu, cập nhật consumer, kiểm thử và thu hồi token cũ theo trình tự an toàn.
- Xây dựng runbook để xử lý sự cố trên máy developer, CI/CD và môi trường production.

> **Phạm vi và phiên bản:** Bài áp dụng cho Bitbucket Cloud và Bitbucket Data Center. Ví dụ Data Center tham chiếu tài liệu 11.0; đường dẫn menu và chính sách token có thể khác ở phiên bản cũ. Tại ngày **15/12/2026**, Bitbucket Cloud đã ngừng App passwords: không thể tạo mới từ 09/09/2025 và các App passwords còn lại đã bị vô hiệu hóa từ 09/06/2026. Dùng API tokens hoặc resource access tokens theo hướng dẫn hiện hành. Tên host, project, repository, username và token trong ví dụ đều là giả lập. Không đưa token thật vào URL, shell history, log, screenshot, chat hoặc repository.

## 1. Hiểu luồng xác thực Git qua HTTPS

### 1.1. Git gửi credential như thế nào?

Khi remote dùng HTTPS, Git cần thông tin xác thực để gửi HTTP request đến Bitbucket. Git thường lấy thông tin từ:

- Credential helper được cấu hình trong Git.
- Git Credential Manager (GCM).
- Windows Credential Manager.
- macOS Keychain.
- Linux Secret Service/libsecret hoặc helper khác.
- Prompt trong terminal hoặc hộp thoại của IDE.

Luồng cơ bản:

~~~mermaid
sequenceDiagram
    participant U as Developer / CI
    participant G as Git client
    participant H as Credential helper
    participant B as Bitbucket HTTPS
    U->>G: git fetch / pull / push
    G->>H: get credential cho host/path
    H-->>G: username + token đã lưu (nếu có)
    alt Không có credential phù hợp
        G->>U: Prompt username và password/token
        U-->>G: Nhập credential
    end
    G->>B: HTTPS request + Authorization
    B-->>G: Cho phép hoặc từ chối
    alt Xác thực thành công
        G->>H: approve/store credential
    else Credential bị từ chối
        G->>H: reject/erase credential
    end
    G-->>U: Kết quả Git operation
~~~

Một credential cũ có thể được trả về tự động. Vì vậy, tạo token mới trên Bitbucket chưa đủ nếu Git vẫn gửi token cũ từ helper.

### 1.2. Phân biệt xác thực và phân quyền

Một Git operation có thể qua nhiều lớp kiểm tra:

1. **Authentication:** Bitbucket nhận diện user hoặc access token.
2. **Token scope/permission:** token có được phép thực hiện loại thao tác đó không?
3. **User/repository access:** danh tính có quyền Read/Write trên project hoặc repository không?
4. **Branch restrictions:** user có được cập nhật branch đích không?
5. **Server-side policy:** hook, merge checks hoặc policy khác có chấp nhận thay đổi không?

Ví dụ:

~~~text
git push origin feature/fix-timeout

Authentication:
  Token được chấp nhận

Token scope:
  Có quyền write repository

Repository permission:
  User có Write

Branch policy:
  feature/fix-timeout được phép push

Kết quả:
  Push thành công
~~~

Nếu token hợp lệ nhưng user chỉ có Read, thao tác push vẫn bị từ chối. Nếu user có Write nhưng branch được bảo vệ khỏi direct push, lỗi không được giải quyết bằng cách tạo token rộng hơn.

### 1.3. HTTPS token không áp dụng cho SSH remote

Kiểm tra remote trước khi sửa token:

~~~bash
git remote -v
~~~

Ví dụ HTTPS:

~~~text
https://bitbucket.org/workspace/orders-api.git
https://bitbucket.example.internal/scm/CORE/orders-api.git
~~~

Ví dụ SSH:

~~~text
git@bitbucket.org:workspace/orders-api.git
ssh://git@bitbucket.example.internal:7999/CORE/orders-api.git
~~~

Nếu remote bắt đầu bằng **git@** hoặc **ssh://**, Git đang dùng SSH key/agent. Thay HTTP token sẽ không sửa lỗi SSH. Hãy chuyển sang hướng dẫn SSH key, known_hosts và SSH agent tương ứng.

Lưu ý: lệnh **git remote -v** có thể hiển thị token nếu ai đó đã nhúng token vào URL. Không gửi nguyên output ra ticket/chat. Nếu thấy credential trong URL, hãy thay URL bằng dạng không chứa secret và đánh giá việc revoke token đã lộ.

## 2. Phân biệt các loại token của Bitbucket

Tên gọi và cách gửi credential khác nhau giữa Cloud và Data Center. Không dùng một mẫu username/authentication cho mọi token.

### 2.1. Bitbucket Cloud: API token gắn với Atlassian account

API token là token theo user account, có scope được chọn khi tạo. Token có thể dùng cho Git HTTPS và REST API.

**Với Git CLI:**

- Username là Bitbucket username của tài khoản, không phải email đăng nhập Atlassian.
- Username có phân biệt chữ hoa/chữ thường và phải khớp chính xác với giá trị trong Bitbucket account settings.
- API token được nhập ở prompt Password.
- Có thể dùng username tĩnh **x-bitbucket-api-token-auth** hoặc **x-token-auth** theo hướng dẫn Git của Atlassian.

Scope cơ bản:

| Thao tác Git | Scope cần có |
| --- | --- |
| Clone/fetch/pull | **read:repository:bitbucket** |
| Clone và push | **read:repository:bitbucket** + **write:repository:bitbucket** |

Một scope Pull Request không tự cấp quyền đọc repository. Một scope **write:pullrequest:bitbucket** không thay thế **write:repository:bitbucket**.

**Với REST API:** Atlassian API token dùng email Atlassian account cùng token cho Basic authentication, hoặc Bearer authentication theo tài liệu API. Đừng nhầm username Git với email dùng cho API Basic authentication.

### 2.2. Bitbucket Cloud: repository/project/workspace access token

Đây là token gắn với một resource thay vì user account:

| Loại token | Phạm vi truy cập |
| --- | --- |
| Repository access token | Một repository |
| Project access token | Một project và các repository trong project |
| Workspace access token | Workspace và các project/repository thuộc phạm vi token |

Các token này có scope riêng, có thể có expiry và được thiết kế cho một integration hoặc automation cụ thể. Project và workspace access tokens yêu cầu Bitbucket Cloud Premium; repository access token được quản lý tại repository.

Với Git CLI:

- Username là **x-token-auth**.
- Password là access token.
- Git cần Repository Read (**repository**) để đọc và Repository Write (**repository:write**) để push.
- Token không thể truy cập repository/project/workspace nằm ngoài phạm vi đã tạo.

Ví dụ clone với prompt:

~~~bash
git clone https://x-token-auth@bitbucket.org/<workspace>/<repository>.git
~~~

Khi Git hỏi Password, nhập resource access token. Không đưa token trực tiếp vào remote URL trong file .git/config nếu không có cơ chế secret injection phù hợp.

Một số resource access tokens cung cấp bot email để gắn Git operation với token. Khi Atlassian yêu cầu, dùng bot email hiển thị trên trang token:

~~~bash
git config user.email "<bot_email>"
~~~

Đây là bot email gắn với token, được cấu hình làm Git user.email để Git operations được gắn với token; nó không phải username Basic authentication hay email Atlassian account của developer.

### 2.3. Bitbucket Data Center: personal HTTP access token

Trong Bitbucket Data Center, user có thể tạo **personal HTTP access token** và dùng token thay cho password khi Git kết nối qua HTTPS.

Ví dụ:

~~~bash
git clone https://<username>@bitbucket.example.internal/scm/CORE/orders-api.git
~~~

Khi Git hỏi:

- Username: username Data Center.
- Password: personal HTTP access token.

Token không dùng để đăng nhập giao diện web. Quyền token được giới hạn theo quyền user và permission đã cấp cho token. Chọn mức quyền tối thiểu cần cho tác vụ.

Expiry:

- User có thể đặt expiry khi tạo token.
- System administrator có thể bắt buộc token phải có expiry và giới hạn số ngày tối đa.
- Khi expiry đã được đặt, ngày hết hạn không thể chỉnh sửa sau khi tạo.
- Admin có thể chỉnh permission hoặc revoke token của user theo quy trình quản trị.

### 2.4. Bitbucket Data Center: project/repository HTTP access token

Project/repository HTTP access token được tạo cho team hoặc automation ở phạm vi project/repository, thay vì một user cá nhân.

Theo tài liệu Bitbucket Data Center 11.0, project/repository tokens dùng **Bearer authentication** cho Git và REST API; không gửi chúng như **username:token** Basic authentication.

Ví dụ Git:

~~~bash
git -c http.extraHeader="Authorization: Bearer <TOKEN>" ls-remote https://bitbucket.example.internal/scm/CORE/orders-api.git
~~~

Ví dụ REST API:

~~~bash
curl -H "Authorization: Bearer <TOKEN>" https://bitbucket.example.internal/rest/api/latest/projects/CORE/repos/orders-api
~~~

Không thay <TOKEN> bằng giá trị thật trong lệnh lưu vào shell history hoặc ticket. Ví dụ trên chỉ minh họa header cần gửi; trong automation hãy inject token từ secret manager vào cấu hình tạm thời của tiến trình, không ghi http.extraHeader vào repository/global Git config và không để secret xuất hiện trong process arguments hoặc log của runner.

**Lưu ý Git LFS:** Tài liệu Data Center 11.0 ghi nhận vấn đề đã biết khi dùng Bearer authentication với Git LFS và khuyến nghị Basic authentication cho workflow LFS. Nếu repository dùng LFS, kiểm tra đúng loại token/authentication được phiên bản hỗ trợ; personal HTTP access token có thể là lựa chọn phù hợp hơn.

### 2.5. Ma trận nhận diện token

| Môi trường | Loại token | Username trong Git HTTPS | Password/Authorization |
| --- | --- | --- | --- |
| Cloud | User API token | Bitbucket username chính xác hoặc static username được Atlassian hỗ trợ | API token ở Password prompt |
| Cloud | Repo/project/workspace access token | **x-token-auth** | Resource access token ở Password prompt |
| Data Center | Personal HTTP access token | Username Data Center | Personal token ở Password prompt |
| Data Center | Project/repository HTTP token | Không dùng username Basic | Authorization: Bearer token |

Nếu dùng sai kiểu token, ví dụ gửi Data Center project token như Basic user token, server có thể trả lỗi xác thực dù token chưa hết hạn.

## 3. Các thay đổi token Cloud cần biết trong năm 2026

### 3.1. App passwords đã bị ngừng

Atlassian đã thay App passwords bằng API tokens:

- Từ **09/09/2025**, không thể tạo App passwords mới.
- Từ **09/06/2026**, các App passwords hiện có đã bị vô hiệu hóa.

Tại ngày 15/12/2026, nếu script/IDE vẫn dùng App password, hãy thay bằng API token hoặc resource access token phù hợp. Không cố tạo App password mới hoặc tiếp tục dùng App password cũ.

### 3.2. API token có expiry

Theo tài liệu quản lý Atlassian API tokens:

- Token mới mặc định hết hạn sau một năm.
- Khi tạo, có thể chọn expiry từ 1 đến 365 ngày.
- API tokens được tạo trước 15/12/2024 đã được áp dụng thời hạn một năm trong giai đoạn 2025; nhóm token đó hết hạn trong khoảng 14/03 đến 12/05/2026.

Nếu tích hợp đột ngột ngừng hoạt động trong năm 2026, kiểm tra các token cũ trước khi sửa pipeline hoặc quyền repository.

### 3.3. Token không thể lấy lại sau khi tạo

API token và resource access token chỉ hiển thị secret khi tạo/rotate. Nếu secret bị mất, không có thao tác xem lại giá trị cũ. Tạo/rotate token mới, cập nhật consumer và thu hồi token cũ sau khi xác nhận chuyển đổi.

Không tạo một token dùng chung cho nhiều hệ thống. Tách token theo ứng dụng, môi trường và phạm vi để có thể revoke một integration mà không làm gián đoạn các integration khác.

## 4. Nhận diện lỗi từ thông báo

Thông báo từ Git, IDE hoặc reverse proxy có thể không hiển thị đầy đủ HTTP response. Bảng dưới đây là hướng chẩn đoán, không phải quy tắc tuyệt đối cho mọi phiên bản.

| Triệu chứng | Nhóm nguyên nhân thường gặp | Bước kiểm tra đầu tiên |
| --- | --- | --- |
| **Authentication failed** | Token hết hạn, bị revoke, sai username/token hoặc credential cache cũ | Xác minh token và xóa credential cũ |
| **401 Unauthorized** | Server không chấp nhận credential hoặc token không hợp lệ | Kiểm tra expiry, revocation, username và auth scheme |
| **403 Forbidden** | Token/user được nhận diện nhưng không đủ quyền/scope hoặc bị policy chặn | Kiểm tra scope, repository permission, IP/security policy |
| **404 Not Found** | Sai workspace/project/repository slug hoặc repository private bị ẩn với user không có quyền | Xác minh remote URL và quyền đọc |
| **Repository not found** | URL sai hoặc danh tính hiện tại không được phép đọc repository | Mở repo bằng cùng account trên web và so sánh URL |
| **pre-receive hook declined** | Server-side hook, branch restriction hoặc policy từ chối push | Kiểm tra branch policy/hook; không tạo token rộng hơn |
| **not authorized to push** | Thiếu repository Write, scope write hoặc branch permission | Kiểm tra user/token permission và branch rule |
| **SSL certificate problem** | CA/certificate chain hoặc proxy TLS | Kiểm tra trust store/certificate |
| **Could not resolve host** | DNS hoặc hostname sai | Kiểm tra URL/DNS |
| **Failed to connect / timeout** | Network, firewall, proxy, service availability | Kiểm tra kết nối HTTPS |
| **429 Too Many Requests** | Rate limit hoặc throttling | Kiểm tra Retry-After và tần suất gọi |

**Không suy luận token hết hạn chỉ từ 403.** Một token có thể hợp lệ nhưng thiếu quyền. Ngược lại, một số Git server/proxy có thể trả thông báo chung cho nhiều lỗi. Khi cần, kiểm tra server log, audit log, reverse proxy log hoặc response của REST endpoint bằng cùng credential.

## 5. Quy trình chẩn đoán có thứ tự

### 5.1. Bước 1 — Xác nhận remote và loại kết nối

Trong repository:

~~~bash
git remote -v
git config --show-origin --get-all credential.helper
git config --show-origin --get credential.useHttpPath
git --version
~~~

Kiểm tra:

- Remote là HTTPS hay SSH.
- Host đúng là Bitbucket Cloud hay Data Center.
- Workspace/project/repository slug có chính xác không.
- Data Center URL có đúng context path /scm/ và port không.
- Có token/password bị nhúng trong URL không.
- Git đang dùng helper nào và helper lấy credential theo host hay path.

Không gửi output **git remote -v** nếu URL có credential. Thay phần nhạy cảm bằng **<REDACTED>** trước khi chia sẻ.

### 5.2. Bước 2 — Tách lỗi mạng/TLS khỏi lỗi xác thực

Kiểm tra HTTPS endpoint bằng browser hoặc công cụ HTTP trong môi trường có quyền:

~~~bash
curl -I https://bitbucket.org
~~~

Với Data Center, thay bằng base URL thật của instance.

Nếu lỗi là DNS, TCP timeout, proxy hoặc certificate chain thì xử lý lớp network/TLS trước. Token mới không sửa được lỗi certificate.

Không dùng các cách tắt xác minh TLS như:

~~~bash
git config --global http.sslVerify false
~~~

Không bật **GIT_SSL_NO_VERIFY** để “sửa nhanh”. Việc bỏ kiểm tra chứng thư khiến Git có thể gửi credential đến endpoint giả mạo.

### 5.3. Bước 3 — Kiểm tra token tại nơi quản lý

Xác định token name/ID và owner, loại token, ngày tạo/ngày expiry, trạng thái revoked/active, resource scope, scope/permission, consumer đang sử dụng và việc credential có vừa được rotate không.

Nếu token đã hết hạn hoặc bị revoke, không cần thử lại liên tục. Tạo hoặc rotate token theo đúng loại và cập nhật consumer.

### 5.4. Bước 4 — Kiểm tra scope và quyền của identity

Đối chiếu bốn điều kiện:

1. Token có scope cho thao tác Git hay không?
2. Token có đúng phạm vi resource không?
3. User hoặc access token có quyền trên repository không?
4. Branch đích có policy ngăn thao tác không?

Ví dụ:

~~~text
Tình huống A:
  Cloud API token có read:repository:bitbucket
  git ls-remote thành công
  git push thất bại

Giải thích:
  Read scope đủ để đọc refs.
  Push cần thêm write:repository:bitbucket.
~~~

~~~text
Tình huống B:
  Cloud repository access token có Repository Read + Write
  Token được tạo cho orders-api
  Git push vào payments-api thất bại

Giải thích:
  Scope thao tác đúng nhưng token không có resource scope cho payments-api.
~~~

### 5.5. Bước 5 — Xóa credential cache cũ

Nếu token trên Bitbucket đã đúng mà Git vẫn báo authentication failure, xóa credential cũ theo host và username.

Đừng xóa tất cả credential trên máy nếu chỉ một repository gặp lỗi. Trước tiên xác định helper và phạm vi lưu.

### 5.6. Bước 6 — Kiểm thử lại bằng thao tác chỉ đọc

Dùng:

~~~bash
git ls-remote origin
~~~

Nếu lệnh trả về refs mà không có lỗi authentication, Git đã xác thực và có quyền đọc repository.

Tiếp theo chạy:

~~~bash
git fetch origin
~~~

Nếu read operation thành công nhưng push thất bại, chuyển sang kiểm tra Write scope, repository permission, branch restriction và server-side hook.

Không dùng production push để kiểm thử token mới. Dùng sandbox repository hoặc nhánh kiểm thử được phép.

## 6. Xử lý token hết hạn hoặc bị thu hồi

### 6.1. Cloud API token

Các bước:

1. Đăng nhập Atlassian account bằng trình duyệt.
2. Mở **Account settings → Security → Create and manage API tokens**.
3. Chọn API token có scopes.
4. Tạo token mới với tên mô tả ứng dụng và môi trường, ví dụ **orders-api-local-dev**.
5. Chọn expiry phù hợp với rotation policy; không chọn thời hạn dài hơn nhu cầu.
6. Chọn Bitbucket và scope cần thiết.
7. Copy secret một lần và lưu vào password manager/secret manager.
8. Cập nhật Git Credential Manager hoặc secret store của CI.
9. Kiểm thử clone/fetch/push trong sandbox.
10. Thu hồi token cũ sau khi mọi consumer đã chuyển.

Với Git, nhập đúng Bitbucket username (phân biệt hoa/thường) và token ở Password prompt. Với REST API, dùng email Atlassian account theo hướng dẫn API.

### 6.2. Cloud resource access token

Token gắn với repository/project/workspace có thể được rotate theo trang quản lý access token của resource.

Quy trình:

1. Mở trang Access tokens của resource.
2. Xác định token và consumer đang dùng.
3. Chọn Rotate theo quy trình của giao diện.
4. Lưu secret mới ngay khi hiển thị.
5. Cập nhật CI/CD, automation và credential helper.
6. Chạy kiểm thử đọc/ghi.
7. Xác nhận không còn consumer dùng giá trị cũ.

Resource access token không thể truy cập resource ngoài phạm vi đã tạo. Nếu automation cần nhiều repositories, cân nhắc project/workspace token với scope tối thiểu và đúng plan, hoặc dùng token riêng cho từng repository.

### 6.3. Data Center personal HTTP access token

Với Bitbucket Data Center:

1. Mở **Profile picture → Manage account → HTTP access tokens**.
2. Kiểm tra token expiry và permission.
3. Nếu token đã hết hạn, tạo token mới với permission tối thiểu.
4. Nếu expiry date đã đặt, không thể chỉnh ngày hết hạn của token cũ.
5. Cập nhật credential helper/CI secret.
6. Test Git HTTPS.
7. Thu hồi token cũ khi không còn consumer sử dụng.

Nếu người dùng không thấy mục token hoặc không thể tạo token, kiểm tra policy/version/license và quyền account với Bitbucket administrator.

### 6.4. Data Center project/repository token

Project Admin hoặc Repository Admin quản lý token ở:

- **Project settings → HTTP access tokens**, hoặc
- **Repository settings → HTTP access tokens**.

Kiểm tra token còn hiệu lực, expiry, permission và phạm vi resource. Tạo/rotate token mới theo quyền tối thiểu. Với Git/API, dùng Bearer authentication theo tài liệu phiên bản 11.0; không dùng username cá nhân với token project/repository theo Basic authentication.

### 6.5. Token bị lộ hoặc nghi bị lạm dụng

Nếu token bị lộ trong remote URL, shell history, CI log, screenshot hoặc repository:

1. Revoke token ngay theo incident procedure.
2. Xác định host, account, resource và phạm vi token.
3. Kiểm tra audit/access log trong khoảng thời gian liên quan.
4. Xác định repositories, pipelines, webhooks và deployment có thể bị ảnh hưởng.
5. Tạo token thay thế với scope tối thiểu.
6. Cập nhật secret store và consumer.
7. Kiểm tra Git history/logs để xác định nơi secret đã xuất hiện.
8. Thực hiện secret-removal và incident reporting theo quy trình tổ chức.

Xóa token khỏi remote URL không làm token cũ tự mất hiệu lực. Phải revoke token đã bị lộ.

## 7. Xử lý sai scope hoặc sai permission

### 7.1. Cloud API token: scope theo tác vụ

| Git operation | Scope tối thiểu liên quan |
| --- | --- |
| Clone | **read:repository:bitbucket** |
| Fetch/pull | **read:repository:bitbucket** |
| Push | **read:repository:bitbucket** + **write:repository:bitbucket** |

Một số scope độc lập:

| Scope | Tác dụng | Không thay thế |
| --- | --- | --- |
| **read:pullrequest:bitbucket** | Xem PR và comment theo scope | **read:repository:bitbucket** |
| **write:pullrequest:bitbucket** | Tạo/cập nhật/approve/decline/merge PR theo scope | **write:repository:bitbucket** |
| **read:pipeline:bitbucket** | Đọc pipeline data | **read:repository:bitbucket** |
| **write:pipeline:bitbucket** | Chạy pipeline và gửi test/Code Insights data | **write:repository:bitbucket** |

Không cấp toàn bộ scopes chỉ để xử lý một lỗi Git. Bổ sung đúng scope cần thiết rồi test lại.

### 7.2. Cloud resource access token: scope và resource cùng quan trọng

Để Git CLI đọc/ghi, access token cần:

- Repository Read (**repository**).
- Repository Write (**repository:write**) nếu cần push.

Sau đó kiểm tra token được tạo ở repository, project hay workspace. Token repository chỉ truy cập repository đó. Project token chỉ truy cập project và repositories trong project. Workspace token chỉ truy cập workspace trong phạm vi permission đã cấp.

### 7.3. Data Center personal token: không vượt quyền user

Personal HTTP access token bị giới hạn theo user và permission của token. Nếu user không có Repository Write, tạo token với Write cũng không biến user thành Repository Admin.

Kiểm tra user còn active không, có quyền Read/Write trên project/repository không, token được cấp đúng permission không, project/repository access có thay đổi gần đây không và external directory/LDAP/SSO có đồng bộ user/group đúng không.

### 7.4. Data Center project/repository token

Token team phải có permission phù hợp với phạm vi:

- Project token có thể kế thừa repository permissions theo project permission.
- Repository token chỉ có phạm vi repository được tạo.
- Token repository không được gán project-level permission.
- Permission repository của token không thể thấp hơn project permission trong các combination được tài liệu hỗ trợ.

Nếu token được tạo đúng scope nhưng thao tác vẫn bị từ chối, kiểm tra project permission và repository permission thay vì chỉ chỉnh token.

### 7.5. Push bị chặn bởi branch permission hoặc merge policy

Nếu **git ls-remote** và **git fetch** thành công nhưng **git push** bị từ chối:

1. Xác minh token có Write scope.
2. Xác minh user/token có Repository Write.
3. Kiểm tra branch đích có Prevent changes without a pull request hoặc restriction tương tự.
4. Kiểm tra server-side hooks và repository policy.
5. Dùng PR workflow nếu direct push bị cấm.

Không tăng token lên Admin để vượt branch policy. Branch permissions và merge checks là cơ chế bảo vệ quy trình thay đổi mã.

## 8. Xử lý credential cache trên Windows, macOS và Linux

### 8.1. Kiểm tra Git credential helper

Chạy trong repository:

~~~bash
git config --show-origin --get-all credential.helper
git config --show-origin --get credential.useHttpPath
~~~

Kết quả thường gặp:

| Helper | Nơi lưu |
| --- | --- |
| **manager** hoặc **manager-core** | Git Credential Manager và credential store hệ điều hành |
| **osxkeychain** | macOS Keychain |
| **libsecret** | Linux Secret Service/keyring |
| **cache** | Bộ nhớ của credential-cache daemon |
| **store** | File credential trên đĩa; có thể lưu plaintext |

Nếu có nhiều helper, Git có thể gọi lần lượt nhiều helper. **git credential reject** gửi yêu cầu xóa đến các helper đang cấu hình.

### 8.2. Xóa credential theo host bằng Git

**PowerShell trên Windows:**

Với Bitbucket Cloud access token dùng **x-token-auth**:

~~~powershell
@"
protocol=https
host=bitbucket.org
username=x-token-auth

"@ | git credential reject
~~~

Với API token gắn user, thay username bằng đúng Bitbucket username:

~~~powershell
@"
protocol=https
host=bitbucket.org
username=<bitbucket_username>

"@ | git credential reject
~~~

Với Data Center, thay host và username:

~~~powershell
@"
protocol=https
host=bitbucket.example.internal
username=<dc_username>

"@ | git credential reject
~~~

**macOS/Linux:**

~~~bash
printf 'protocol=https\nhost=bitbucket.org\nusername=x-token-auth\n\n' | git credential reject
~~~

Thay host và username theo remote thực tế.

Nếu **credential.useHttpPath=true**, credential được phân biệt theo path. Khi cần xóa đúng repository, thêm dòng path:

~~~text
path=scm/CORE/orders-api.git
~~~

Nếu **credential.useHttpPath** đang false, helper có thể lưu credential theo host thay vì từng repository. Khi có nhiều account trên cùng host, hãy xác định phạm vi trước khi xóa.

### 8.3. Xóa cache trong bộ nhớ

Nếu Git đang dùng **credential.helper cache**, chạy:

~~~bash
git credential-cache exit
~~~

Lệnh này kết thúc cache daemon và xóa các credential đang nằm trong cache của daemon đó. Nó không xóa token ở Bitbucket và không nhất thiết xóa credential được lưu trong GCM/Keychain/Windows Credential Manager.

### 8.4. Windows Credential Manager

1. Mở **Control Panel → User Accounts → Credential Manager**.
2. Chọn **Windows Credentials**.
3. Tìm credential liên quan đến **bitbucket.org** hoặc hostname Data Center.
4. Xác định đúng account/host.
5. Xóa entry cũ.
6. Chạy lại **git ls-remote origin** để Git yêu cầu credential mới.

Nếu dùng GCM, có thể dùng **git credential reject** để yêu cầu helper xóa credential phù hợp. Tránh xóa entry của account khác nếu máy dùng nhiều Bitbucket accounts.

### 8.5. macOS Keychain

1. Mở **Keychain Access**.
2. Tìm **bitbucket.org** hoặc hostname Data Center.
3. Kiểm tra Internet password và account tương ứng.
4. Xóa entry cũ cần thay.
5. Chạy lại Git operation để nhập token mới.

### 8.6. Linux Secret Service/libsecret hoặc GCM

Credential có thể nằm trong GNOME Keyring, KDE Wallet, Secret Service hoặc credential store của GCM.

- Xác định helper từ lệnh **git config --show-origin --get-all credential.helper**.
- Xóa đúng entry theo host/account trong password manager đang dùng.
- Hoặc dùng **git credential reject** với đúng protocol/host/username.
- Chạy lại **git ls-remote origin**.

Không xóa toàn bộ keyring để xử lý một token Bitbucket.

### 8.7. Nếu Git không hiện prompt sau khi xóa

Kiểm tra IDE, SourceTree hoặc terminal có đang dùng helper riêng không. Thử thao tác đọc trong terminal mới, hoặc tạm thời bỏ helper cho một lần kiểm tra:

~~~bash
git -c credential.helper= ls-remote origin
~~~

Lệnh trên yêu cầu Git không dùng helper được cấu hình trong lần chạy đó. Git có thể prompt lại tùy terminal và askpass configuration.

Không dùng **git credential fill** để kiểm tra bằng cách in credential ra màn hình; lệnh đó có thể xuất username/password/token.

### 8.8. Nhiều tài khoản trên cùng một host

Nếu cùng máy dùng nhiều Atlassian accounts trên **bitbucket.org**, Git có thể dùng credential host-level cũ cho repository khác.

Trong repository cần tách credential theo URL path:

~~~bash
git config credential.useHttpPath true
~~~

Thiết lập này áp dụng ở local repository. Sau đó xóa credential cũ theo host/path và xác thực lại. Đánh giá tác động trước khi thay đổi cấu hình global cho mọi repository trên máy.

## 9. Sửa remote URL an toàn

### 9.1. Loại bỏ token khỏi URL

Không lưu token dạng:

~~~text
https://username:secret-token@bitbucket.org/workspace/repository.git
~~~

Nếu remote đã chứa token, thay bằng URL không chứa secret:

~~~bash
# Cloud API token theo user:
git remote set-url origin https://<bitbucket_username>@bitbucket.org/<workspace>/<repository>.git

# Cloud resource access token:
git remote set-url origin https://x-token-auth@bitbucket.org/<workspace>/<repository>.git

# Data Center personal HTTP token:
git remote set-url origin https://<dc_username>@bitbucket.example.internal/scm/CORE/orders-api.git
~~~

Git sẽ hỏi token ở prompt hoặc lấy token mới từ credential helper.

### 9.2. Không lưu token bằng git config lâu dài

Không chạy:

~~~bash
git config --global credential.helper store
~~~

để “sửa nhanh” trên máy có dữ liệu nhạy cảm. Helper **store** lưu credential trên đĩa ở dạng có thể đọc được. Ưu tiên Git Credential Manager hoặc keychain/secret service của hệ điều hành.

Không ghi token vào **.git/config**, **.git-credentials**, **.bash_history**, PowerShell history hoặc script dùng chung.

## 10. Kiểm thử sau khi sửa

### 10.1. Test đọc

~~~bash
git ls-remote origin
git fetch origin
~~~

Kết quả mong đợi:

- Git không còn gửi credential cũ.
- Token được chấp nhận.
- Refs được đọc.
- Không xuất hiện lỗi authentication/TLS/network.

### 10.2. Test quyền ghi trên sandbox

Nếu cần xác nhận push permission, dùng sandbox repository hoặc branch kiểm thử đã được cho phép. Có thể kiểm tra trước bằng dry-run:

~~~bash
git push --dry-run origin HEAD:refs/heads/auth-check
~~~

Dry-run giúp kiểm tra request push mà không cập nhật ref. Tuy nhiên, server policy/hook và behavior của Git version có thể khác nhau; không xem dry-run là thay thế hoàn toàn cho một bài test được phê duyệt trên sandbox.

### 10.3. Test API độc lập với Git helper

Với Cloud user API token, dùng email Atlassian account cho API Basic authentication. Để tránh ghi token vào command history, để curl hỏi password:

~~~bash
curl --user "<atlassian_email>" \
  --header "Accept: application/json" \
  "https://api.bitbucket.org/2.0/repositories/<workspace>/<repository>"
~~~

Với Data Center personal HTTP access token:

~~~bash
curl --user "<dc_username>" \
  --header "Accept: application/json" \
  "https://bitbucket.example.internal/rest/api/latest/projects/CORE/repos/orders-api"
~~~

Với resource token/project/repository token dùng Bearer authentication theo loại token và phiên bản tương ứng. Khi API test thành công nhưng Git vẫn lỗi, tập trung kiểm tra Git credential helper, remote URL và auth scheme của Git client.

## 11. Bảng chẩn đoán theo tình huống

| Tình huống | Dấu hiệu | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- | --- |
| Token hết hạn | Từng hoạt động, đến một ngày thì 401 | Expiry policy hoặc token lifetime | Tạo/rotate token và cập nhật consumer |
| Token bị revoke | Một số máy/job đồng thời thất bại | Admin/user revoke hoặc incident response | Tạo token mới; cập nhật tất cả consumer |
| App password cũ | Cloud Git ngừng xác thực sau 09/06/2026 | App passwords đã bị vô hiệu hóa | Chuyển sang API token/access token |
| Sai Cloud username | Token còn hạn nhưng 401 | Dùng email thay Bitbucket username hoặc sai chữ hoa/thường | Dùng Bitbucket username chính xác hoặc static username được hỗ trợ |
| Sai auth scheme | Token resource-bound nhưng gửi như user token | Dùng sai username/Basic/Bearer | Dùng x-token-auth cho Cloud resource token; Bearer cho DC project/repo token |
| Thiếu read scope | Clone/fetch bị từ chối | Không có repository read | Bổ sung scope read tối thiểu |
| Thiếu write scope | Fetch thành công, push thất bại | Chỉ có read scope | Bổ sung write scope nếu workflow được phép |
| Token sai resource | Token repo A dùng cho repo B | Resource boundary không khớp | Tạo token đúng repository/project/workspace |
| User thiếu Write | Token hợp lệ nhưng push bị từ chối | Repository permission thiếu | Cấp quyền cho đúng user/group theo policy |
| Branch bị bảo vệ | Chỉ push vào main bị từ chối | Branch permissions/hook | Tạo PR theo workflow |
| Credential cache cũ | Vừa tạo token mới nhưng Git không prompt | GCM/Keychain/helper trả token cũ | git credential reject, xóa entry hoặc cache |
| Nhiều account cùng host | Repo A chạy, repo B dùng nhầm account | Host-level credential dùng chung | Dùng đúng username và cân nhắc credential.useHttpPath |
| Remote URL chứa secret cũ | Mọi lần thử vẫn gửi token cũ | Token nằm trong URL | Xóa secret khỏi URL, revoke nếu đã lộ |
| SSH remote | Token HTTPS không ảnh hưởng | Remote dùng SSH | Kiểm tra SSH key/agent/known_hosts |
| SSL certificate error | Git báo CA/certificate | Trust chain hoặc proxy TLS | Cài CA đúng, sửa proxy/certificate |
| Repository 404 | Web UI và Git hiển thị khác nhau | Sai slug hoặc user không có quyền | Xác minh URL và identity |
| DC Bearer + LFS lỗi | Git thường hoạt động nhưng LFS fail | Known issue Bearer/LFS | Xem xét Basic với personal token hoặc phương án hỗ trợ theo version |
| Proxy làm mất Authorization | Browser có thể truy cập nhưng Git HTTPS lỗi | Reverse proxy/WAF không forward header | Kiểm tra cấu hình proxy và log |
| CI chỉ lỗi trên runner | Máy local chạy, pipeline fail | Secret variable chưa cập nhật hoặc runner dùng cache khác | Cập nhật secret ở đúng scope và kiểm thử runner |

## 12. Quy trình vận hành token cho developer và CI/CD

### 12.1. Quy tắc cấp token

- Một token cho một integration hoặc service account.
- Scope tối thiểu cho đúng thao tác.
- Giới hạn repository/project/workspace khi có thể.
- Đặt expiry theo rotation policy.
- Ghi owner, purpose, consumer, expiry và nơi lưu secret.
- Không dùng personal token của nhân viên cho automation lâu dài nếu resource access token/service account phù hợp hơn.
- Không chia sẻ token giữa developer hoặc giữa môi trường dev/test/prod.

### 12.2. Quy trình rotate không gây gián đoạn

~~~mermaid
flowchart TD
    A["Xác định token sắp hết hạn"] --> B["Tạo hoặc rotate token mới"]
    B --> C["Lưu secret mới vào secret manager"]
    C --> D["Cập nhật CI / IDE / automation"]
    D --> E["Test read và write trong sandbox"]
    E --> F{"Tất cả consumer hoạt động?"}
    F -->|Không| G["Giữ token cũ nếu còn hợp lệ; điều tra consumer lỗi"]
    G --> D
    F -->|Có| H["Thu hồi token cũ"]
    H --> I["Cập nhật inventory và expiry reminder"]
~~~

Nếu token bị lộ, revoke ngay theo incident process; không chờ hoàn tất rotation thông thường.

### 12.3. CI/CD và Bitbucket Pipelines

Khi pipeline gặp lỗi token:

1. Xác định pipeline dùng workspace, repository hay project token.
2. Kiểm tra secret variable ở đúng scope.
3. Kiểm tra secured variable có bị đổi tên hoặc xóa không.
4. Kiểm tra token expiry và scope.
5. Kiểm tra runner có lấy đúng secret environment không.
6. Kiểm tra Git remote URL trong pipeline.
7. Kiểm tra credential helper/cache trong self-hosted runner.
8. Kiểm thử lại bằng một pipeline không thay đổi production.
9. Xóa token khỏi log nếu đã lộ; revoke token.
10. Ghi nhận owner và ngày rotate tiếp theo.

Không echo secret để debug:

~~~bash
# Không làm:
echo "$BITBUCKET_TOKEN"

# Kiểm tra có biến mà không in giá trị:
test -n "$BITBUCKET_TOKEN" && echo "Token variable is present"
~~~

### 12.4. Theo dõi expiry

Duy trì inventory:

| Trường | Ví dụ |
| --- | --- |
| Token ID/name | orders-ci-read |
| Token type | Cloud repository access token |
| Owner | CI Platform |
| Resource | CORE/orders-api |
| Scope | Repository Read |
| Consumer | Jenkins production |
| Secret reference | vault/bitbucket/orders-ci-read |
| Created date | 2026-10-01 |
| Expiry date | 2027-03-01 |
| Rotation owner | platform-oncall |
| Last verified | 2026-12-10 |
| Status | Active |

Không ghi token secret vào inventory. Dùng automation/alerting nhắc owner trước expiry theo thời gian đủ để test và cập nhật consumer.

## 13. Runbook xử lý sự cố

### 13.1. Runbook cho developer

1. Kiểm tra remote đang dùng HTTPS.
2. Xác nhận hostname và repository slug.
3. Xác định token type và username đúng.
4. Kiểm tra token còn hạn và chưa bị revoke.
5. Xác nhận scope read/write phù hợp.
6. Xóa credential cũ theo host/username.
7. Chạy git ls-remote origin.
8. Nếu đọc thành công nhưng push fail, kiểm tra Write permission/branch policy.
9. Nếu lỗi TLS/network, chuyển sang nhóm network/platform.
10. Nếu token lộ, revoke và báo Security/owner.

### 13.2. Runbook cho Bitbucket administrator

1. Thu thập host, version, project/repository, account và timestamp.
2. Kiểm tra token state/expiry/revocation trong trang quản lý.
3. Kiểm tra user/project/repository permission.
4. Kiểm tra token scope và resource boundary.
5. Kiểm tra branch permissions và server-side hooks.
6. Kiểm tra reverse proxy, SSO, WAF, IP allowlist và Authorization header forwarding.
7. Kiểm tra application/access logs theo request ID và thời điểm.
8. Xác định credential cache chỉ ở client hay còn ở runner/IDE.
9. Phối hợp cấp/rotate token với owner.
10. Xác nhận bằng read test và sandbox write test.
11. Ghi incident root cause, phạm vi ảnh hưởng và hành động phòng ngừa.

### 13.3. Thông tin cần gửi khi escalation

Gửi các thông tin đã redact:

- Bitbucket Cloud hay Data Center; version/build nếu Data Center.
- Hostname và remote path đã che thông tin nhạy cảm.
- Git version, OS và IDE/runner.
- Thao tác lỗi: clone, fetch, pull hay push.
- Timestamp và timezone.
- HTTP status hoặc Git error message.
- Token type, expiry status và scope names (không gửi token).
- Username/service account đã che một phần nếu cần.
- Credential helper đang dùng.
- Kết quả git ls-remote và API test.
- Kết quả xóa credential cache.
- Có dùng proxy, SSO, VPN hoặc self-hosted runner không.

Không gửi token, password, Authorization header, cookie, private SSH key hoặc output có secret.

## 14. Bài thực hành A — Sửa lỗi API token Cloud hết hạn

**Dùng sandbox repository hoặc account lab được cấp phép.**

### Bối cảnh

~~~text
Host: bitbucket.org
Workspace: learning-lab
Repository: orders-api

Developer:
  Bitbucket username: dev-lab

Token:
  Type: Atlassian API token
  Expiry: đã hết hạn
  Old credential: còn lưu trong Git Credential Manager

Triệu chứng:
  git fetch origin
  fatal: Authentication failed
~~~

### Nhiệm vụ

1. Xác định vì sao web login thành công không chứng minh Git token còn hạn.
2. Tạo API token mới với read scope.
3. Xác minh Bitbucket username chính xác, phân biệt hoa/thường.
4. Cấp thêm write scope nếu lab cần push.
5. Xóa credential cũ theo host/username.
6. Cập nhật remote URL không chứa secret.
7. Chạy git ls-remote origin và git fetch origin.
8. Test push trên branch sandbox.
9. Thu hồi token cũ.
10. Ghi expiry và owner vào inventory.

**Tiêu chí đạt:** Không dùng App password, không nhúng token vào URL và giải thích được vì sao read scope khác write scope.

## 15. Bài thực hành B — Sai scope và sai loại token

### Bối cảnh

~~~text
Bitbucket Cloud:
  Repository: platform/orders-api
  Token type: Repository access token
  Token permissions: Repository Read
  Git remote: HTTPS

Kết quả:
  git ls-remote origin -> success
  git push origin feature/test -> authentication/permission failure
~~~

### Nhiệm vụ

1. Giải thích vì sao read operation thành công.
2. Xác định scope còn thiếu cho push.
3. Xác minh token có đúng repository resource không.
4. Bổ sung Repository Write hoặc rotate token với scope cần thiết.
5. Xác nhận username trong Git URL là x-token-auth.
6. Kiểm tra repository permission và branch policy.
7. Test push ở sandbox.
8. Ghi lại scope và consumer.

**Tiêu chí đạt:** Không cấp workspace-wide token hoặc Admin chỉ để sửa một repository push failure.

## 16. Bài thực hành C — Credential cache trên Windows và Data Center

### Bối cảnh

~~~text
Bitbucket Data Center:
  Host: bitbucket.example.internal
  Repository: CORE/orders-api
  User: alice
  Token: personal HTTP access token mới đã tạo

Máy developer:
  Windows
  Git Credential Manager
  Credential Manager còn lưu token cũ
  Remote dùng HTTPS
~~~

### Nhiệm vụ

1. Kiểm tra remote URL và xác nhận HTTPS.
2. Kiểm tra credential.helper.
3. Xác minh token mới còn hạn và có Read/Write phù hợp.
4. Dùng git credential reject với host và username đúng.
5. Kiểm tra Windows Credential Manager.
6. Chạy lại git ls-remote origin.
7. Nhập token mới tại Password prompt.
8. Nếu fetch thành công nhưng push bị chặn, kiểm tra repository permission/branch restriction.
9. Nếu repository dùng LFS, xác minh authentication scheme phù hợp Data Center version.
10. Ghi kết quả và hướng dẫn user không chia sẻ token.

**Tiêu chí đạt:** Phân biệt được token mới hợp lệ với credential cũ đang được helper trả về.

## 17. Câu hỏi tự kiểm tra

1. Git credential helper làm nhiệm vụ gì?
2. Vì sao tạo token mới chưa đủ nếu Git vẫn dùng cache cũ?
3. HTTPS remote khác SSH remote ở điểm nào?
4. Token có thể dùng để đăng nhập Bitbucket web UI không?
5. Cloud API token dùng username nào khi Git CLI xác thực?
6. Vì sao Bitbucket username cần đúng chữ hoa/chữ thường?
7. Cloud API token cần scope nào để clone?
8. Cloud API token cần thêm scope nào để push?
9. read:pullrequest:bitbucket có thay thế repository read scope không?
10. Cloud resource access token khác user API token thế nào?
11. Repository access token bị giới hạn ở đâu?
12. Project/workspace access token có yêu cầu plan nào theo tài liệu hiện hành?
13. Cloud resource access token dùng username nào trong Git HTTPS?
14. Data Center personal HTTP access token dùng với Git HTTPS thế nào?
15. Data Center project/repository token dùng authentication scheme nào theo tài liệu 11.0?
16. Vì sao không dùng Basic username:token cho Data Center project/repository token?
17. Token Data Center có thể dùng để đăng nhập web UI không?
18. Khi expiry date đã đặt cho Data Center token, có thể chỉnh lại ngày hết hạn không?
19. Admin có thể làm gì để yêu cầu token expiry?
20. App passwords Cloud đã bị vô hiệu hóa từ ngày nào?
21. API token mới của Atlassian có thể được đặt expiry trong khoảng nào?
22. 401 Unauthorized thường gợi ý nhóm nguyên nhân nào?
23. 403 Forbidden thường gợi ý điều gì?
24. Vì sao 404 Not Found có thể liên quan đến quyền truy cập repository private?
25. pre-receive hook declined có nhất thiết là token sai không?
26. Lỗi SSL certificate có thể được sửa bằng cách tạo token mới không?
27. Lệnh nào liệt kê remote của repository?
28. Lệnh nào kiểm tra refs từ remote mà không thay đổi repository?
29. git credential reject làm gì?
30. git credential-cache exit xóa loại cache nào?
31. Credential Manager trên Windows lưu thông tin ở đâu?
32. macOS Keychain cần tìm hostname nào khi xóa credential?
33. Khi nào nên bật credential.useHttpPath?
34. Vì sao không nên dùng credential.helper store cho token nhạy cảm?
35. Vì sao không nên đưa token vào URL?
36. Sau khi token bị lộ, xóa token khỏi URL đã đủ chưa?
37. Vì sao nên dùng một token cho một integration?
38. Vì sao push fail nhưng fetch success cần kiểm tra write scope?
39. Data Center Bearer token có lưu ý gì với Git LFS?
40. Những thông tin nào được phép gửi khi escalation và thông tin nào tuyệt đối không gửi?

### Gợi ý đáp án trọng tâm

- **Câu 1:** Helper lấy/lưu/xóa credential để Git không phải hỏi lại mỗi lần.
- **Câu 2:** Helper có thể tiếp tục gửi secret cũ cho đến khi entry được xóa/rotate.
- **Câu 3:** HTTPS dùng HTTP authentication; SSH dùng key/agent.
- **Câu 4:** Không; token dùng cho Git/API theo loại token.
- **Câu 5:** Bitbucket username chính xác hoặc static username Atlassian hỗ trợ.
- **Câu 7:** read:repository:bitbucket.
- **Câu 8:** write:repository:bitbucket.
- **Câu 9:** Không.
- **Câu 10:** Resource access token gắn với repository/project/workspace thay vì user account.
- **Câu 11:** Một repository.
- **Câu 12:** Project và workspace access tokens yêu cầu Premium; repository token có phạm vi một repository.
- **Câu 13:** x-token-auth.
- **Câu 14:** Username Data Center làm username, personal HTTP token làm password.
- **Câu 15:** Bearer authentication.
- **Câu 16:** Vì tài liệu Data Center 11.0 yêu cầu Bearer cho project/repository tokens.
- **Câu 18:** Không.
- **Câu 20:** 09/06/2026.
- **Câu 21:** 1 đến 365 ngày.
- **Câu 22:** Credential không hợp lệ, hết hạn, bị revoke hoặc sai authentication scheme.
- **Câu 23:** Token/user được nhận diện nhưng thiếu scope/permission hoặc bị policy chặn.
- **Câu 25:** Không; có thể là branch restriction hoặc server-side hook.
- **Câu 26:** Không.
- **Câu 28:** git ls-remote origin.
- **Câu 29:** Gửi yêu cầu xóa credential phù hợp đến các helper.
- **Câu 30:** Cache daemon trong bộ nhớ.
- **Câu 33:** Khi nhiều account dùng cùng host và cần tách credential theo path.
- **Câu 35:** Token có thể bị ghi vào history/log/config.
- **Câu 36:** Không; token đã lộ phải được revoke.
- **Câu 38:** Read scope không đủ cho push; cần write scope và repository Write.
- **Câu 39:** Tài liệu Data Center 11.0 ghi nhận known issue Bearer với Git LFS và khuyến nghị Basic cho LFS.
- **Câu 40:** Chỉ gửi host/path đã redact, error/status, version, loại token, scope names và kết quả test; không gửi token, password hoặc Authorization header.

## 18. Checklist xử lý lỗi HTTPS

### Xác định lỗi

- [ ] Remote URL dùng HTTPS hay SSH đã được xác nhận.
- [ ] Host, workspace/project/repository slug đã được kiểm tra.
- [ ] Git version và credential helper đã được ghi nhận.
- [ ] Không có token/password trong remote URL.
- [ ] Đã phân biệt authentication với TLS, DNS, proxy và repository URL.

### Token và quyền

- [ ] Token type đã được xác định chính xác.
- [ ] Token còn hạn và chưa bị revoke.
- [ ] Username/authentication scheme đúng với loại token.
- [ ] Scope read/write phù hợp với Git operation.
- [ ] Token resource boundary đúng repository/project/workspace.
- [ ] User/service account có repository permission phù hợp.
- [ ] Branch restrictions/server-side hooks đã được kiểm tra.

### Credential cache

- [ ] Đã xác định helper từ Git config.
- [ ] Đã xóa credential cũ theo host/account/path phù hợp.
- [ ] Đã kiểm tra Windows Credential Manager/macOS Keychain/Linux keyring nếu cần.
- [ ] Đã xóa cache daemon nếu đang dùng credential-cache.
- [ ] Đã xác thực lại bằng token mới.
- [ ] Đã kiểm tra nhiều account trên cùng host.

### Khôi phục và phòng ngừa

- [ ] Token mới có owner, purpose và expiry.
- [ ] Token được lưu trong secret manager/credential manager.
- [ ] Không ghi token vào URL, shell history, log hoặc repository.
- [ ] Đã kiểm thử read và write trong sandbox.
- [ ] Token cũ đã được revoke sau khi chuyển đổi, hoặc ngay lập tức nếu bị lộ.
- [ ] CI/CD, IDE và automation đã được cập nhật.
- [ ] Inventory và rotation reminder đã được cập nhật.
- [ ] Kết quả và root cause đã được ghi vào incident/runbook.

## Tài liệu chính thức

- [Using API tokens — Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/using-api-tokens/): cách dùng API token cho Git CLI, username, scope và REST API.
- [API token permissions — Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/api-token-permissions/): repository, pull request, Pipelines, runner và các scope khác.
- [Create an API token — Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/create-an-api-token/): tạo API token có scope và expiry.
- [Manage API tokens for your Atlassian account](https://support.atlassian.com/atlassian-account/docs/manage-api-tokens-for-your-atlassian-account/): thời hạn token 1–365 ngày và chính sách expiry.
- [Revoke an App password — Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/revoke-an-app-password/): lịch ngừng tạo và vô hiệu hóa App passwords.
- [Access tokens — Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/access-tokens/): token theo repository/project/workspace, resource boundary và plan.
- [Using access tokens for a repository](https://support.atlassian.com/bitbucket-cloud/docs/using-access-tokens): username x-token-auth, scopes và Git CLI.
- [Using access tokens for a project](https://support.atlassian.com/bitbucket-cloud/docs/using-project-access-tokens/): project access token và Git CLI.
- [Using access tokens for a workspace](https://support.atlassian.com/bitbucket-cloud/docs/using-workspace-access-tokens/): workspace access token, Git CLI và bot email.
- [HTTP access tokens — Bitbucket Data Center 11.0](https://confluence.atlassian.com/bitbucketserver/http-access-tokens-939515499.html): personal/project/repository token, permissions, expiry và Bearer authentication.
- [Managing HTTP access tokens — Bitbucket Data Center 11.0](https://confluence.atlassian.com/bitbucketserver/managing-personal-access-tokens-1005339986.html): chỉnh permission, revoke/delete và yêu cầu expiry.
- [Git credential](https://git-scm.com/docs/git-credential): fill, approve, reject và định dạng credential input.
- [Git credentials](https://git-scm.com/docs/gitcredentials): credential helpers, helper order và credential context.
- [git-credential-cache](https://git-scm.com/docs/git-credential-cache): cache trong bộ nhớ và lệnh git credential-cache exit.
- [Git Credential Manager usage](https://github.com/git-ecosystem/git-credential-manager/blob/main/docs/usage.md): GCM commands và credential storage.

> **Ghi nhớ:** Trước khi tạo token mới, xác định đúng loại token, username, authentication scheme, scope và resource boundary. Nếu token hợp lệ mà Git vẫn gửi credential cũ, xóa đúng entry trong credential helper. Nếu fetch thành công nhưng push thất bại, kiểm tra write scope, repository permission và branch policy. Không đưa secret vào URL/log và luôn revoke token đã bị lộ.

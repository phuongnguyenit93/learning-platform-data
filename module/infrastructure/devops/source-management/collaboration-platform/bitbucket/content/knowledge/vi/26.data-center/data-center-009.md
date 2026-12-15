# Quản lý HTTP access token và SSH key của Data Center

Trong một tổ chức tự vận hành Bitbucket Data Center, developer clone/push mã từ máy cá nhân, còn CI server cần clone repository và có thể cập nhật một số nhánh theo quy trình phát hành. Nếu tất cả automation dùng mật khẩu tài khoản của một nhân viên, việc đổi mật khẩu, nghỉ việc hoặc lộ credential có thể làm gián đoạn nhiều luồng và khiến khó truy vết. **HTTP access token** và **SSH key** cung cấp những cách xác thực riêng cho Git qua HTTPS/SSH và Bitbucket REST API, với quyền có thể giới hạn theo user, project hoặc repository.

Hai loại credential có cách gắn danh tính khác nhau. Personal HTTP token và SSH user key hoạt động theo quyền của user. Project/repository HTTP token và SSH system access key đại diện cho phạm vi tài nguyên hoặc hệ thống tích hợp. Chọn sai loại có thể khiến một bot được quyền rộng hơn nhu cầu, hoặc tạo credential gắn với cá nhân mà không ai quản lý khi người đó rời tổ chức.

Bài thuộc chương **Data Center** của mô-đun **COLLABORATION_BITBUCKET**. Mô-đun học cách tổ chức cộng tác phát triển trên Bitbucket qua workspace, repository Git, phân quyền, branch, pull request, code review, merge checks, Bitbucket Pipelines, webhook, runner và biện pháp bảo mật để quản lý thay đổi mã/phát hành theo nhóm. Nội dung này tập trung vào **Bitbucket Data Center tự quản lý (self-managed)**, không áp dụng nguyên xi hướng dẫn Bitbucket Cloud. Tên máy chủ, project key, repository và token trong ví dụ đều là dữ liệu giả.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt HTTP access token cá nhân, project token, repository token, SSH user key và SSH system access key.
2. Chọn loại credential phù hợp cho developer, CI/build server, bot hoặc tích hợp REST API.
3. Tạo HTTP access token theo quyền tối thiểu, ngày hết hạn và mục đích riêng.
4. Hiểu các giới hạn của token: không đăng nhập web UI, không tạo token thay user và không merge pull request.
5. Dùng token cá nhân cho Git over HTTPS và REST API; hiểu khác biệt xác thực đối với token project/repository.
6. Tạo và quản lý SSH key pair; giữ private key an toàn và đăng ký public key đúng phạm vi.
7. Phân biệt quyền và phạm vi của SSH user key, repository access key và project access key.
8. Cấu hình Bitbucket Data Center cho SSH: bật dịch vụ, cổng, SSH base URL, reverse proxy và load balancer.
9. Áp dụng chính sách hết hạn token/key, loại key được phép, độ dài khóa và lịch rotation.
10. Thu hồi credential mà không bỏ sót những nơi key/token được dùng.
11. Nhận diện các khác biệt theo phiên bản, license và giới hạn Git LFS/commit-signature.
12. Kiểm thử xác thực trong sandbox, điều tra lỗi và duy trì inventory credential.

## 2. Phân biệt HTTP token và SSH key

HTTP access token là chuỗi bí mật được Bitbucket cấp, dùng thay mật khẩu khi truy cập Git qua HTTPS hoặc gọi REST API. SSH key dùng cặp khóa bất đối xứng: client giữ private key, Bitbucket lưu public key và kiểm tra chữ ký trong quá trình bắt tay SSH. Không gửi private key lên Bitbucket.

| Thuộc tính | HTTP access token | SSH key |
| --- | --- | --- |
| Cách xác thực | HTTPS Authorization/credential theo loại token. | SSH challenge-response bằng private key. |
| Tài nguyên chính | Git over HTTPS và Bitbucket REST API. | Git clone/fetch/push qua SSH; SSH key có thể dùng ký commit/tag ở phiên bản hỗ trợ. |
| Phạm vi | Personal, project hoặc repository. | Personal user key, project access key hoặc repository access key. |
| Bí mật cần giữ | Token nguyên vẹn. | Private key và passphrase nếu có. |
| Dữ liệu đăng ký ở Bitbucket | Token được tạo và quản lý trong UI. | Public key được đăng ký trong user/project/repository. |
| Thu hồi | Delete/revoke token. | Xóa key khỏi user/project/repository hoặc để hết hạn. |
| Hợp với | REST API, script HTTPS, integration cần token. | Developer Git, build server/automation Git. |

**Không dùng lẫn khái niệm:**

- SSH key không phải HTTP token; không gửi chuỗi public key vào ô password HTTPS.
- HTTP token không phải mật khẩu để đăng nhập trang Bitbucket.
- SSH user key xác thực bằng danh tính user và quyền user; SSH system access key là credential của một hệ thống được gắn vào project/repository.
- Token project/repository là token theo phạm vi tài nguyên; không biến nó thành user account.

## 3. Ba cấp HTTP access token

Bitbucket Data Center hỗ trợ token cho user và token dành cho nhóm làm việc ở project/repository. Token project/repository cần **Data Center license** và người tạo cần quyền admin tương ứng.

| Loại token | Được tạo ở đâu? | Phạm vi quyền | Chủ sở hữu/quản lý |
| --- | --- | --- | --- |
| **Personal HTTP access token** | Profile picture → Manage account → HTTP access tokens. | Theo quyền user, có thể giới hạn permissions thấp hơn quyền user. | User tạo; system admin có thể quản lý, edit/delete. |
| **Project HTTP access token** | Project settings → HTTP access tokens. | Áp dụng cho project và các repository trong project theo permission combination. | Project admin tạo/quản lý. |
| **Repository HTTP access token** | Repository settings → HTTP access tokens. | Chỉ repository được gắn token; không có project-level permissions. | Repository admin tạo/quản lý, trừ khi project admin đã giới hạn quyền quản lý này. |

### 3.1. Khi nào dùng từng loại?

- Developer gọi API cá nhân hoặc clone repository bằng quyền của mình: personal token.
- Build/release automation chỉ cần đọc hoặc thao tác trong một repository: repository token.
- Một hệ thống cần làm việc với nhiều repository thuộc cùng một project: project token, nếu license và permission model cho phép.
- Không dùng personal token của một nhân viên làm credential dùng chung cho cả team.
- Không tạo project token cho một tác vụ chỉ cần một repository; phạm vi rộng hơn sẽ tăng tác động khi lộ token.

### 3.2. Khả năng quản trị theo phiên bản

Từ Bitbucket Data Center **8.8**, project admin có thể hạn chế repository admin thay đổi repository settings bằng tùy chọn **Restrict changes to repository settings**. Tùy chọn này có thể ngăn repository admin quản lý repository-level tokens. Khi project admin bật hạn chế, các token hiện có do repository admin tạo **không tự động bị xóa**; phải kiểm kê và thu hồi riêng nếu không còn được phép.

Tính năng token project/repository phụ thuộc license Data Center. Trước khi thiết kế automation, xác minh license, version và quyền admin trên chính instance đang chạy.

## 4. HTTP access token làm được gì và không làm gì?

Token có thể dùng thay mật khẩu cho Git over HTTPS hoặc xác thực Bitbucket REST API. Token **không**:

- Đăng nhập vào giao diện web Bitbucket.
- Tạo token mới hoặc thay đổi thông tin tài khoản user thay mặt user.
- Merge pull request. Tài liệu Atlassian nêu thao tác merge tạo commit và chỉ user có email hợp lệ mới có thể tạo commit theo cơ chế này.
- Vượt qua quyền project/repository của user hoặc phạm vi mà token được cấp.

Đối với một integration chỉ cần clone/pull, cấp Read. Nếu integration cần push branch, mới xem xét Write. Không mặc định cấp Admin chỉ để tránh lỗi quyền.

## 5. Tạo personal HTTP access token

### 5.1. Thao tác trong Bitbucket

1. Đăng nhập Bitbucket Data Center bằng user của mình.
2. Chọn ảnh đại diện → **Manage account**.
3. Mở **HTTP access tokens**.
4. Chọn **Create token**.
5. Đặt tên mô tả rõ ứng dụng/mục đích, ví dụ `local-git-read-2026`.
6. Chọn permissions tối thiểu cho công việc.
7. Đặt expiry nếu được yêu cầu hoặc nếu chính sách nội bộ quy định.
8. Tạo token và lưu giá trị bí mật vào password manager/secret manager đã được phê duyệt.
9. Ghi owner, mục đích, ngày tạo, ngày hết hạn và cách revoke vào inventory.

Tên token không phải bí mật; token value mới là bí mật. Không gửi token trong ticket, chat, email hoặc commit.

### 5.2. Quy tắc permission

Khi tạo token cá nhân, permission mặc định có thể tương ứng với mức quyền hiện tại của user. Atlassian khuyến nghị hạ xuống đúng mức cần dùng. Token không nên có nhiều quyền hơn use-case.

Ví dụ:

| Nhu cầu | Permission tối thiểu cần đánh giá |
| --- | --- |
| Clone/fetch repository. | Repository Read. |
| Đẩy branch vào repository. | Repository Write. |
| Cập nhật repository settings hoặc permissions. | Repository Admin, chỉ khi tác vụ thật sự cần. |
| Đọc thông tin project. | Project Read nếu REST operation yêu cầu quyền project. |
| Quản lý project settings. | Project Admin, chỉ cho người quản trị có thẩm quyền. |

REST endpoint cụ thể có thể cần quyền cao hơn một lệnh Git đơn giản. Đối chiếu permission matrix và tài liệu endpoint; không suy luận từ tên API.

## 6. Tạo project hoặc repository HTTP token

### 6.1. Repository token

Người có quyền Repository Admin:

1. Mở repository.
2. Chọn **Repository settings → HTTP access tokens**.
3. Chọn **Create token**.
4. Đặt tên theo hệ thống tích hợp, ví dụ `ci-checkout-read`.
5. Chọn Repository Read nếu chỉ clone/fetch; chọn Write/Admin chỉ khi có thao tác được duyệt.
6. Đặt expiry.
7. Lưu token vào secret store của hệ thống tiêu thụ và ghi lại owner/expiry.

Repository token không được cấp project-level permissions. Đây là lựa chọn hẹp khi một service chỉ cần một repository.

### 6.2. Project token

Project admin mở **Project settings → HTTP access tokens → Create token**. Token có thể được cấp project và repository permissions theo các tổ hợp được Bitbucket cho phép. Project token hữu ích cho service cần làm việc với nhiều repository trong cùng project, nhưng phạm vi của nó rộng hơn một repository token.

### 6.3. Quy tắc kế thừa và tổ hợp quyền

Bitbucket Data Center áp dụng các ràng buộc:

- Repository permissions được kế thừa từ project permissions.
- Repository permission của token phải bằng hoặc cao hơn project permission.
- Nếu token có Project Write thì không thể đặt Repository Read; repository permission phải Write hoặc cao hơn.
- Repository token không được có project-level permissions.

Bảng dưới đây tóm tắt các khả năng chính; hãy xem UI permission matrix của version đang dùng trước khi tạo:

| Project permission | Repository permission | Khả năng chính |
| --- | --- | --- |
| Read | Read | Pull và clone repository. |
| Read | Write | Thực hiện PR actions; push/pull/clone (không merge PR). |
| Read | Admin | PR actions, cập nhật repository settings/permissions, push/pull/clone (không merge PR). |
| Write | Write | Project/repository actions theo quyền Write; push/pull/clone (không merge PR). |
| Write | Admin | PR actions, quản lý repository settings/permissions và Git operations (không merge PR). |
| Admin | Admin | Quản lý project/repository settings và permissions, Git operations và tạo repository theo phạm vi cho phép (không merge PR). |

Permission của token vẫn chịu giới hạn quyền thực tế của người tạo và quyền trên tài nguyên. Token không phải cách nâng quyền cho một account vốn không có quyền đó.

### 6.4. Một token cho một integration

Atlassian khuyến nghị **mỗi integration một token**. Ví dụ không dùng chung một token giữa:

- CI build checkout-api.
- Release automation.
- Script báo cáo repository.
- Scanner hoặc ứng dụng bên thứ ba.

Nếu một hệ thống bị xâm nhập, có thể revoke đúng token của nó mà không làm dừng các integration khác. Đặt tên token theo hệ thống, môi trường và mục đích, không đặt chung chung như `automation`.

## 7. Hết hạn, chỉnh sửa và thu hồi HTTP token

### 7.1. Hạn dùng

Khi tạo token, user có thể đặt ngày hết hạn. System admin có thể bắt buộc token phải có expiry:

1. Mở **Settings → Keys and tokens** trong khu vực System.
2. Bật **Automatic expiry** cho HTTP access token.
3. Nhập số ngày expiry theo chính sách.
4. Lưu cấu hình.

Khi token đã được tạo với expiry, ngày hết hạn **không thể chỉnh sửa**. Nếu cần thời hạn khác, tạo token mới theo quy trình, cập nhật integration, kiểm thử rồi thu hồi token cũ.

### 7.2. Admin chỉnh sửa hoặc xóa personal token

System admin không thể tạo personal token thay user. Sau khi user tạo, admin có thể:

1. Mở **Administration → Users**.
2. Tìm user và mở hồ sơ.
3. Chọn tab **HTTP access tokens**.
4. Chọn **Edit** hoặc **Delete**.

Edit cho phép đổi tên hoặc permissions. Nếu token đã có expiry, không thể đổi expiry date.

### 7.3. Admin chỉnh sửa project/repository token

Project admin hoặc repository admin có quyền phù hợp mở:

**Project/Repository settings → HTTP access tokens → Edit/Delete**.

Edit cho phép đổi tên hoặc permissions; expiry đã thiết lập không thể sửa. Delete/revoke token sẽ ngăn các request mới dùng token đó, nhưng không tự xóa commits, PR comments, pipeline runs hoặc các thay đổi đã thực hiện trước đó.

### 7.4. Quy trình rotation an toàn

1. Tạo token mới với permission tối thiểu và expiry phù hợp.
2. Cập nhật secret ở integration/CI vault.
3. Chạy kiểm thử read-only hoặc tác vụ an toàn xác nhận credential mới hoạt động.
4. Theo dõi lỗi xác thực và xác nhận hệ thống đã chuyển sang token mới.
5. Xóa/revoke token cũ.
6. Cập nhật inventory và lịch rotation.

Nếu token cũ bị lộ, ưu tiên revoke ngay theo incident procedure, sau đó mới khôi phục integration bằng token mới. Không trì hoãn thu hồi chỉ để tránh gián đoạn một tác vụ không thiết yếu.

## 8. Dùng HTTP token với Git over HTTPS

URL clone HTTPS của Bitbucket Data Center thường có dạng:

```text
https://bitbucket.example.com/scm/PROJ/repository.git
```

Thay host, context path, project key và repository bằng giá trị hiển thị trong nút **Clone** của instance. Không tự đoán URL nếu instance nằm sau reverse proxy hoặc có context path riêng.

### 8.1. Personal token: dùng thay password

Git dùng username của user và token làm password. Cách an toàn hơn là để Git hỏi credential thay vì đặt token trực tiếp trong command:

```bash
git clone https://bitbucket.example.com/scm/PROJ/repository.git

# Khi được hỏi:
# Username: tên user Bitbucket
# Password: personal HTTP access token
```

Đối với REST API có thể dùng Basic authentication với username và personal token:

```bash
curl --user "alice:PERSONAL_TOKEN" \
  "https://bitbucket.example.com/rest/api/latest/projects/PROJ/repos/repository"
```

Ví dụ chỉ minh họa cú pháp; không dùng token thật trong shell history, script được commit hoặc log. Trong môi trường thật, truyền credential từ secret manager/credential helper và bảo đảm log đã che bí mật.

### 8.2. Project/repository token: chú ý cơ chế Bearer

Tài liệu HTTP access token của Bitbucket Data Center 11.0 nêu rõ project/repository token dùng **Bearer authentication** cho Git và REST API, không dùng token này với username trong Basic authentication. Ví dụ REST:

```bash
curl --header "Authorization: Bearer REPOSITORY_OR_PROJECT_TOKEN" \
  "https://bitbucket.example.com/rest/api/latest/projects/PROJ/repos/repository"
```

Ví dụ Git HTTPS dùng header Authorization:

```bash
git -c http.extraHeader="Authorization: Bearer REPOSITORY_OR_PROJECT_TOKEN" \
  clone https://bitbucket.example.com/scm/PROJ/repository.git
```

**Lưu ý về tài liệu xác thực:** cùng trang Atlassian hiện có đoạn hướng dẫn phía dưới nhắc `x-token-auth`/Basic Auth và ví dụ Bearer, trong khi phần cảnh báo ở đầu trang nói project/repository token chỉ dùng Bearer. Vì tài liệu có nội dung không nhất quán, hãy ưu tiên cảnh báo rõ ràng về Bearer cho project/repository token, kiểm thử trên đúng phiên bản instance trước khi rollout, và xác minh lại với tài liệu Atlassian của bản đang triển khai. Với Git LFS, Atlassian ghi nhận vấn đề tương thích Bearer (BSERV-13613) và khuyến nghị Basic authentication cho Git LFS; nếu luồng LFS quan trọng, kiểm tra phương thức được hỗ trợ hoặc cân nhắc SSH access key.

### 8.3. Không nhúng token vào URL

Không dùng dạng:

```text
https://username:TOKEN@bitbucket.example.com/scm/PROJ/repository.git
```

Credential trong URL có thể bị ghi vào:

- Shell history và process arguments.
- `.git/config` trong working copy.
- CI logs, debug output và artifacts.
- Proxy logs hoặc telemetry của hệ thống trung gian.

Nếu token từng bị commit hoặc ghi vào log, hãy revoke/rotate token và xử lý lịch sử/artefact theo quy trình secret incident. Xóa token ở commit mới không làm biến mất bản sao trong commit cũ.

## 9. SSH key: hai mục đích và ba phạm vi

Bitbucket Data Center có hai nhóm SSH key:

1. **SSH user key:** gắn với tài khoản user, dùng danh tính và quyền của user.
2. **SSH system access key:** gắn vào project hoặc repository cho hệ thống như build/deploy server, không cần lưu credential của một user.

System access key có hai phạm vi:

- **Repository access key:** áp dụng cho một repository.
- **Project access key:** áp dụng cho tất cả repository trong project.

| Key | Identity/permission | Nơi quản lý | Use-case |
| --- | --- | --- | --- |
| Personal SSH key | User account và quyền user. | Profile → Manage account → SSH keys. | Developer clone/push từ máy cá nhân. |
| Repository access key | Hệ thống, Read hoặc Read/Write trên repo. | Repository settings → Access keys. | CI chỉ đọc một repo hoặc một service riêng. |
| Project access key | Hệ thống, Read hoặc Read/Write trên mọi repo của project. | Project settings → Access keys. | Build server cần truy cập nhiều repo cùng project. |

Key personal không thể tái sử dụng như system access key và ngược lại. System access key không yêu cầu thêm Bitbucket user license. Một system key có thể được dùng ở nhiều project/repository, nhưng việc tái sử dụng làm tăng phạm vi ảnh hưởng khi private key bị lộ.

## 10. Tạo SSH key pair an toàn

### 10.1. Chọn thuật toán

Bitbucket Data Center hỗ trợ các loại key như ED25519, RSA2, ECDSA, DSA và ở các phiên bản hiện hành có cả ED25519-SK/ECDSA-SK. DSA không được khuyến nghị. System admin có thể giới hạn loại key và đặt minimum key length.

Khuyến nghị vận hành:

- Dùng ED25519 nếu client và policy của instance cho phép.
- Dùng RSA2 với độ dài phù hợp (Atlassian hướng dẫn tối thiểu 2048 bit khi dùng RSA) nếu cần tương thích.
- Không tạo key loại yếu chỉ để vượt policy; yêu cầu admin cập nhật policy qua quy trình security nếu có nhu cầu hợp lệ.
- Dùng key riêng cho từng mục đích quan trọng; tránh chia sẻ một private key giữa developer và CI.

### 10.2. Tạo key trên macOS/Linux

```bash
ssh-keygen -t ed25519 \
  -C "checkout-ci-read" \
  -f ~/.ssh/id_ed25519_bitbucket_dc_checkout
```

Nếu dùng RSA theo chính sách:

```bash
ssh-keygen -t rsa -b 3072 \
  -C "checkout-ci-read" \
  -f ~/.ssh/id_rsa_bitbucket_dc_checkout
```

Lệnh tạo hai file: private key không có hậu tố `.pub`, và public key có hậu tố `.pub`. Đặt passphrase cho private key khi phù hợp với cách quản lý của agent/CI. Không gửi private key cho admin; chỉ chia sẻ public key.

### 10.3. Tạo key trên Windows

Windows OpenSSH có thể dùng cùng lệnh `ssh-keygen` trong PowerShell:

```powershell
ssh-keygen -t ed25519 -C "developer-workstation" -f "$env:USERPROFILE\.ssh\id_ed25519_bitbucket_dc"
```

Kiểm tra hai file trong thư mục `.ssh`. Private key chỉ lưu trên máy/agent được phép; public key có thể đăng ký vào Bitbucket.

### 10.4. Kiểm tra fingerprint

Bitbucket gán fingerprint SHA-256 cho SSH key để người quản trị nhận diện. Đối chiếu fingerprint giữa key đang đăng ký và inventory/owner. Không xác minh danh tính chỉ bằng label vì label có thể trùng hoặc bị sửa.

## 11. Đăng ký SSH user key

Trước tiên, system admin phải bật SSH access trên instance. Sau đó user:

1. Mở profile picture → **Manage account**.
2. Chọn **SSH keys → Add key**.
3. Dán nội dung public key (ví dụ file `.pub`).
4. Đặt label giúp nhận diện máy/thiết bị, ví dụ `workstation-win11`.
5. Đặt expiry nếu chính sách yêu cầu.
6. Lưu key và kiểm tra fingerprint.
7. Mở repository, chọn **Clone → SSH** và dùng đúng SSH URL.

SSH user key hoạt động với quyền của user. Nếu user có quyền Write trên nhiều repository, key cá nhân cũng có thể thực hiện Git write ở những nơi đó. Khi user bị gỡ khỏi group hoặc mất quyền repo, quyền truy cập bằng key cũng thay đổi theo.

### 11.1. Một user có thể có nhiều key

Có thể đăng ký nhiều key cá nhân cho các máy/thiết bị khác nhau. Dùng label theo thiết bị và owner, ví dụ:

- `laptop-dev-2026`
- `desktop-build-lab`
- `workstation-vdi`

Khi một thiết bị bị mất, xóa key của thiết bị đó thay vì xóa tất cả key của user. Không dùng cùng một private key trên máy cá nhân, máy CI và máy của đồng nghiệp.

## 12. Đăng ký SSH system access key

### 12.1. Điều kiện trước khi thêm

System admin cần:

- Bật SSH access cho Git trên Bitbucket Data Center.
- Bật tùy chọn **SSH access keys enabled**.
- Cho phép loại key và độ dài key theo policy.
- Đảm bảo hệ thống tiêu thụ có private key tương ứng.

System access key được thiết kế cho build/deploy system, giúp hệ thống clone/pull hoặc push mà không phải lưu username/password của một nhân viên.

### 12.2. Thêm repository access key

1. Tạo key pair riêng cho build/deploy service.
2. Lưu private key trong secret store/credential manager của hệ thống.
3. Copy public key.
4. Mở **Repository settings → Access keys → Add key**.
5. Đặt label nhận diện service và owner.
6. Chọn **Read** nếu chỉ clone/pull; chọn **Read/Write** chỉ khi pipeline được phép push.
7. Đặt expiry phù hợp.
8. Lưu và kiểm tra fingerprint.

### 12.3. Thêm project access key

Project admin mở **Project settings → Access keys → Add key**, dán public key và chọn quyền. Project access key áp dụng cho **mọi repository trong project**; kiểm tra danh sách repository hiện tại và những repository sẽ được thêm trong tương lai trước khi dùng.

Nếu chỉ cần một repository, dùng repository access key. Nếu project có nhiều repo nhưng service chỉ được phép đọc hai repo, project key có thể rộng quá mức; dùng hai repository keys riêng để giới hạn blast radius.

### 12.4. Quyền Read và Read/Write

| Quyền | Thao tác Git | Khi dùng |
| --- | --- | --- |
| **Read** | Clone, fetch, pull. | CI test/build, code scanner, deploy system chỉ tải source. |
| **Read/Write** | Read và push/merge Git operations được hỗ trợ. | Automation có nhiệm vụ ghi branch/tag theo quy trình được duyệt. |

Không cấp Read/Write chỉ để một hệ thống tạo artifact hoặc đọc source. Việc merge pull request, branch restrictions và hooks còn chịu các điều kiện riêng; access key không nên thay thế quy trình review/merge gate.

### 12.5. Lưu ý quan trọng về GPG commit signature

Atlassian nêu rõ **SSH system access keys có thể push commit chưa ký GPG ngay cả khi hook Verify Commit Signature đang bật**. Đây là ngoại lệ đáng chú ý:

- Không cấp Read/Write cho build server nếu không cần.
- Nếu buộc phải dùng key có Write, giới hạn repository/branch và quyền hệ thống.
- Theo dõi commit do automation tạo, ghi actor/owner ở metadata của pipeline.
- Không coi Verify Commit Signature hook là biện pháp cưỡng chế chữ ký đầy đủ đối với system access key.
- Nếu quy trình bắt buộc mọi commit đều ký, cần thiết kế signing/automation phù hợp và kiểm thử với đúng loại key/version; không giả định hook tự chặn mọi system key.

## 13. Bật SSH access trên Bitbucket Data Center

SSH key đã đăng ký vẫn không dùng được nếu SSH service của instance chưa bật hoặc URL/port không đúng.

### 13.1. Cấu hình ở cấp hệ thống

System admin:

1. Mở **Administration → Server settings**.
2. Bật **SSH enabled**.
3. Cấu hình **SSH port**.
4. Cấu hình **SSH base URL** theo hostname/port mà người dùng và build agents thực sự truy cập được.
5. Lưu cấu hình.

Các tùy chọn này cần ứng dụng **Bitbucket Server - SSH** được bật. Với Data Center installation, cần cấu hình load balancer cho SSH theo kiến trúc triển khai.

### 13.2. SSH port mặc định và clone URL

Bitbucket Data Center thường lắng nghe SSH trên cổng **7999** mặc định. Nếu không port-forward về cổng 22, clone URL có thể có dạng:

```bash
git clone ssh://git@bitbucket.example.com:7999/PROJ/repository.git
```

Nếu load balancer/proxy forward cổng 22 đến 7999, SSH base URL phải phản ánh hostname/port mà client sử dụng; URL clone có thể không cần ghi `:7999`.

Không copy nguyên ví dụ host/port trong tài liệu vào môi trường thật. Hãy dùng URL trong **Clone → SSH** của repository và đối chiếu với cấu hình Server settings.

### 13.3. Bitbucket SSH không phải SSH shell của máy chủ

Bitbucket Data Center dùng SSH server nhúng dựa trên Apache Mina SSHD. Nó không tích hợp với SSH daemon của hệ điều hành host và không cho người dùng mở shell tùy ý trên máy chủ. Server chỉ cho phép một số lệnh phục vụ Git hosting như `git upload-pack`, `git receive-pack`, `git archive-pack` và lệnh `whoami` riêng của Bitbucket.

Vì vậy, SSH key Bitbucket dùng để xác thực Git operations, không phải tài khoản shell Linux/Windows trên máy chạy Bitbucket.

## 14. Chính sách expiry và key type ở cấp instance

### 14.1. HTTP token expiry

Tại **Settings → Keys and tokens** trong System, admin có thể bật **Automatic expiry** cho HTTP access tokens và đặt số ngày expiry theo chính sách. Khi bật, personal token phải có expiry. Tổ chức nên đặt thời hạn phù hợp với mức rủi ro và lịch rotation của automation.

Token đã tạo có expiry thì ngày hết hạn không thể chỉnh sửa. Khi muốn đổi hạn, tạo token mới và chuyển integration theo quy trình rotation.

### 14.2. SSH key expiry

System admin có thể bật **Automatic expiry** cho SSH keys và nhập số ngày expiry. Chính sách global expiry áp dụng cho các SSH keys hiện có trong Bitbucket, không chỉ key tạo mới. Khi user/system tạo key sau đó, họ chỉ có thể chọn hạn ngắn hơn hạn global; nếu không, default đã cấu hình được áp dụng.

Trước khi bật global expiry:

1. Kiểm kê personal keys, project access keys và repository access keys.
2. Xem Created date, owner, nơi sử dụng và phụ thuộc CI/Bamboo/deploy.
3. Thông báo trước cho developer, project admin và repository admin.
4. Lập kế hoạch rotate, thử key mới và thời gian chuyển đổi.
5. Bật expiry trong khung bảo trì có giám sát.

**Lưu ý phiên bản:** Atlassian nêu các SSH keys tạo trước Bitbucket 8.7 không có Created date. Khi bật global expiry lần đầu, Bitbucket gán ngày tạo của những key này bằng ngày bật chính sách. Vì vậy, không nên bật expiry hàng loạt trước khi đánh giá tác động và thông báo các nhóm tích hợp.

### 14.3. Giới hạn loại key và độ dài

Trong **Settings → Keys and tokens**, admin có thể:

- Cấm loại SSH key không được tổ chức chấp nhận.
- Đặt minimum key length theo thuật toán.
- Áp dụng yêu cầu cho key cá nhân và system access keys.

Các thay đổi về allowed key types/minimum length áp dụng cả những key hiện có. Key không đáp ứng có thể bị vô hiệu và người dùng không thể tạo key mới không đạt yêu cầu. Kiểm tra client/agent compatibility trước khi siết policy trên production.

## 15. Quản lý key, đổi quyền và thu hồi

### 15.1. Chỉnh sửa hoặc xóa personal SSH key

System admin có thể:

1. Mở **Administration → Users**.
2. Tìm user.
3. Mở tab **SSH keys**.
4. Chọn Edit hoặc Delete.

User cũng có thể quản lý key của mình trong **Manage account → SSH keys**. Khi xóa key bị mất/không còn dùng, key đó không còn xác thực Git operations mới.

### 15.2. Chỉnh sửa system access key

Project/repository admin mở **Project/Repository settings → Access keys**. Có thể đổi label hoặc permission ở những nơi key đang được dùng. Không thể thay key value hoặc sửa expiry date sau khi tạo; nếu cần key mới hoặc thời hạn khác, tạo key pair mới, đăng ký và chuyển hệ thống trước khi xóa key cũ.

### 15.3. Xóa key dùng ở nhiều nơi

Một system SSH key có thể được tái sử dụng trên nhiều project/repository. Khi xóa, UI chỉ liệt kê những nơi người thao tác có quyền xem. Có thể còn nơi sử dụng không hiện trong danh sách. Để chắc chắn xóa key khỏi **mọi** nơi, Atlassian yêu cầu thao tác bởi người có global administrator hoặc sysadmin permission.

Do đó:

- Không chỉ xóa key khỏi repository đầu tiên rồi kết luận credential đã bị thu hồi toàn cục.
- Dùng inventory để biết các project/repository đã đăng ký public key.
- Yêu cầu global admin rà toàn bộ usage khi thu hồi key bị lộ hoặc service ngừng hoạt động.
- Sau khi xóa key trên Bitbucket, xóa private key khỏi secret manager/runner và rotate nơi khác nếu private key dùng ngoài Bitbucket.

### 15.4. Quy trình rotation SSH key

1. Tạo key pair mới cho cùng một service, dùng label có version/ngày.
2. Đăng ký public key mới ở đúng repository/project.
3. Đưa private key mới vào secret manager và cập nhật agent/CI.
4. Chạy clone/fetch thử, sau đó thử tác vụ ghi trong sandbox nếu được cấp Read/Write.
5. Chuyển tất cả integration sang key mới.
6. Xóa key cũ khỏi tất cả nơi đã đăng ký.
7. Xóa private key cũ khỏi runner/vault và cập nhật inventory.

Nếu private key cũ bị lộ, thu hồi ngay; không chờ hoàn tất giai đoạn chuyển đổi. Tạo key mới và khôi phục dịch vụ theo incident procedure.

## 16. Dùng token/key trong CI và automation

### 16.1. Chọn credential theo nhu cầu

| Tác vụ CI | Lựa chọn ưu tiên để đánh giá | Quyền |
| --- | --- | --- |
| Clone một repository qua SSH. | Repository SSH access key. | Read. |
| Clone nhiều repository trong cùng project qua SSH. | Project SSH access key. | Read. |
| Clone qua HTTPS hoặc gọi REST API. | Repository/project HTTP token. | Read hoặc permission endpoint cần. |
| Gọi REST API theo danh tính user. | Personal HTTP token. | Tối thiểu theo user use-case. |
| Push branch/tag tự động. | System SSH access key hoặc project/repo token được duyệt. | Write, phạm vi nhỏ. |
| Merge PR. | Quy trình merge của user/service identity phù hợp; không dùng HTTP token để giả định merge. | Theo merge checks và quyền sản phẩm. |

### 16.2. Lưu trữ credential

- Dùng secret manager hoặc credential vault của CI.
- Giới hạn ai có thể đọc/ghi biến bí mật.
- Tách credentials giữa development, staging và production.
- Không in environment variables, không bật shell tracing trong lệnh xử lý secret.
- Không đưa private key/token vào repository, Docker image, cache hoặc artifact.
- Tách quyền đọc source khỏi quyền ghi branch/deploy.
- Mỗi integration có owner, ngày review và expiry.

### 16.3. Ví dụ clone bằng SSH trong build server

```bash
# Private key được nạp bởi secret manager/SSH agent của CI.
# Public key tương ứng đã đăng ký làm repository/project access key.
git clone ssh://git@bitbucket.example.com:7999/PROJ/repository.git
```

Đảm bảo host key của Bitbucket đã được xác minh và ghi trong `known_hosts` của agent. Không tắt host key checking để né lỗi xác thực; điều đó khiến client có thể kết nối nhầm SSH server.

### 16.4. Ví dụ REST API bằng project/repository token

```bash
curl --fail --silent --show-error \
  --header "Authorization: Bearer REPOSITORY_TOKEN" \
  "https://bitbucket.example.com/rest/api/latest/projects/PROJ/repos/repository"
```

Không dùng `curl -v` hoặc bật debug HTTP khi có token thật nếu log có thể bị thu thập. Dùng URL endpoint thực tế của version instance; API path và response fields có thể thay đổi theo phiên bản.

## 17. Troubleshooting

| Triệu chứng | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| HTTPS trả 401. | Token sai/hết hạn/đã revoke, username không đúng loại token, URL/context path sai. | Xác minh token status, auth method theo token type và Clone URL. |
| HTTPS trả 403. | Token hợp lệ nhưng thiếu permission hoặc user không có quyền trên project/repo. | Kiểm tra quyền user, project permission, repository permission và token permission. |
| Personal token không đăng nhập được web UI. | Token không dùng để đăng nhập UI. | Dùng cơ chế đăng nhập user được tổ chức cấu hình. |
| Token không merge được PR. | HTTP access token không thể merge PR theo tài liệu. | Dùng workflow/identity phù hợp để thực hiện merge sau khi review. |
| Project/repository token Basic Auth thất bại. | Khác biệt/cấu hình auth; tài liệu 11.0 có hướng dẫn không nhất quán giữa cảnh báo Bearer và đoạn ví dụ Basic. | Thử Bearer theo cảnh báo chính thức, kiểm tra version/KB, tránh rollout trước khi xác minh. |
| Git LFS không dùng được Bearer. | Atlassian ghi nhận vấn đề Bearer Auth với Git LFS. | Kiểm tra issue BSERV-13613 và phương thức được hỗ trợ cho version; cân nhắc SSH hoặc Basic với personal token. |
| SSH báo `Permission denied (publickey)`. | Public key chưa đăng ký, private key không đúng, SSH access bị tắt hoặc sai URL/port. | Kiểm tra fingerprint, SSH enabled, access key scope và Clone URL. |
| SSH timeout/refused. | Firewall/load balancer không chuyển tiếp SSH port hoặc SSH service chưa bật. | Kiểm tra SSH port/base URL, LB, DNS và network path. |
| SSH URL trỏ nhầm host khi qua proxy. | SSH base URL không phản ánh backend/forwarded host. | Cập nhật Server settings theo hostname/port mà client thực sự truy cập. |
| SSH key bị từ chối sau thay đổi policy. | Loại key hoặc độ dài không còn được phép. | Tạo key đạt policy, kiểm thử và thay thế key cũ. |
| Key hết hạn bất ngờ. | Admin bật global expiry hoặc expiry đã đặt khi tạo. | Kiểm tra expiry policy, tạo key mới và cập nhật runner. |
| System access key push commit không ký. | System access key có ngoại lệ với Verify Commit Signature hook. | Hạn chế Read/Write, kiểm tra commit automation và signing controls. |
| Xóa access key nhưng integration khác vẫn chạy. | Key được đăng ký ở nhiều repo/project hoặc nơi không hiển thị cho admin hiện tại. | Global admin kiểm kê mọi usage và thu hồi toàn diện. |
| Một token dùng chung khiến nhiều job hỏng khi revoke. | Nhiều integration chia sẻ token. | Tạo token riêng từng integration, chuyển từng job và cập nhật inventory. |
| Token hết hạn, không sửa được expiry. | Expiry đã cố định khi tạo. | Tạo token mới, chuyển integration, revoke token cũ. |
| Admin không tạo personal token cho user được. | System admin không thể tạo token thay user. | User tự tạo; admin có thể edit/delete sau đó. |
| Repository admin không thấy HTTP access tokens settings. | Project admin giới hạn repository settings từ Bitbucket 8.8 trở đi. | Làm việc với project admin; kiểm tra token hiện có vì policy không tự xóa chúng. |

### 17.1. Trình tự điều tra xác thực

1. **Loại credential:** personal token, project/repository token, SSH user key hay system access key?
2. **Endpoint/protocol:** HTTPS Git, REST API hay SSH Git? URL có đúng base URL/context path/port không?
3. **Credential state:** token/key còn hiệu lực, chưa expiry/revoke và được nạp đúng secret không?
4. **Identity/scope:** principal/token có quyền project/repository cần thiết không?
5. **Instance policy:** SSH enabled, key type/minimum length, expiry và repository settings restrictions có thay đổi không?
6. **Client/runtime:** credential helper, SSH agent, known_hosts, proxy/load balancer, Git LFS và CI logs có vấn đề không?

Không khắc phục 401/403 bằng cách cấp Project Admin hoặc Read/Write toàn cục trước khi xác định nguyên nhân.

## 18. Bài thực hành tổng hợp

### 18.1. Bối cảnh

Tổ chức giả định có Bitbucket Data Center tại `https://bitbucket.example.com`, project `PAY` và repository `checkout-api`. Nhóm cần:

- Developer Alice clone/push bằng SSH cá nhân.
- CI job chỉ clone repository để chạy tests.
- Một job khác gọi REST API đọc metadata repository.
- System admin muốn bắt buộc credential có expiry và giới hạn loại SSH key.

Chỉ thực hành trên instance sandbox hoặc repository thử nghiệm do người học được phép quản lý. Không tạo token thật trong file bài tập.

### 18.2. Tạo personal SSH key

1. Alice tạo ED25519 key pair riêng cho máy làm việc.
2. Alice thêm public key vào Manage account → SSH keys.
3. Xác minh fingerprint và expiry.
4. Lấy SSH clone URL từ repository và clone.
5. Thử tạo branch/commit/push theo quyền của Alice.

Kết quả: thao tác dùng identity Alice; nếu Alice mất quyền repository, key cá nhân không thể vượt quyền đó.

### 18.3. Tạo repository system access key Read

1. CI owner tạo key pair riêng cho job build.
2. Repository admin mở checkout-api → Settings → Access keys.
3. Thêm public key với Read.
4. CI nạp private key qua SSH agent/secret manager.
5. CI clone repository và chạy test.
6. Xác nhận pipeline không push được branch.

Kết quả: CI có thể clone/fetch, không có quyền ghi.

### 18.4. Tạo repository HTTP token cho REST job

1. Repository admin tạo HTTP access token tên `ci-repository-metadata-read`.
2. Chọn permission tối thiểu và expiry.
3. Lưu token vào secret manager.
4. Dùng Bearer header để gọi endpoint REST theo hướng dẫn Data Center.
5. Thử request tới repository ngoài phạm vi trong sandbox; kỳ vọng bị từ chối.
6. Thu hồi token và kiểm tra request mới không còn được chấp nhận.

### 18.5. Thử rotation

1. Tạo token mới có expiry phù hợp.
2. Chuyển REST job sang token mới.
3. Xác nhận job hoạt động.
4. Xóa token cũ.
5. Ghi owner, token name, scope, expiry và ngày revoke vào inventory.

### 18.6. Ma trận kiểm thử

| ID | Thử nghiệm | Kết quả mong đợi |
| --- | --- | --- |
| T01 | Alice dùng SSH user key clone repository được phép. | Clone thành công. |
| T02 | Alice dùng key trên repository không có quyền. | Bị từ chối. |
| T03 | CI dùng repository access key Read clone source. | Clone thành công. |
| T04 | CI dùng cùng Read key để push. | Bị từ chối. |
| T05 | REST job dùng repository token Bearer. | Endpoint được phép trả kết quả. |
| T06 | Token hết hạn hoặc bị revoke. | Request mới bị từ chối. |
| T07 | HTTP token thử đăng nhập web UI. | Không được chấp nhận như user login. |
| T08 | HTTP token thử merge PR. | Không thực hiện được merge. |
| T09 | SSH key có thuật toán/độ dài bị policy cấm. | Bitbucket từ chối đăng ký/sử dụng theo policy. |
| T10 | Xóa system key khỏi một repo nhưng key còn dùng nơi khác. | Global admin có thể kiểm kê và thu hồi toàn bộ usage. |

## 19. Checklist vận hành

**HTTP access token**

- [ ] Đã phân biệt personal, project và repository token.
- [ ] Token có một integration owner và một mục đích cụ thể.
- [ ] Permission thấp nhất đã được chọn.
- [ ] Expiry được đặt theo policy và inventory.
- [ ] Không dùng token đăng nhập web UI hoặc merge PR.
- [ ] Project/repository token được xác thực theo cơ chế phù hợp version; Bearer được kiểm thử.
- [ ] Không có token trong Git URL, source code, logs, artifacts hoặc ticket.
- [ ] Rotation và revoke đã được thử trên sandbox.
- [ ] Repository token/project token chỉ được tạo khi license và quyền admin cho phép.
- [ ] Project-level restriction không để sót token cũ không còn được phép.

**SSH key**

- [ ] SSH access đã được admin bật và SSH base URL/port đúng.
- [ ] Private key được giữ trong máy/secret manager; chỉ public key được đăng ký.
- [ ] User key và system access key không bị dùng lẫn mục đích.
- [ ] CI dùng repository/project access key với phạm vi nhỏ nhất.
- [ ] Key type và minimum length đáp ứng policy.
- [ ] Expiry và lịch rotation có owner.
- [ ] Host key/known_hosts được xác minh.
- [ ] Read/Read-Write được chọn theo tác vụ thực tế.
- [ ] Ngoại lệ GPG signing của system access key đã được đánh giá.
- [ ] Global admin có inventory đầy đủ các nơi system key được dùng.

**Quản trị và incident**

- [ ] System admin đã xác định ngày bật expiry và tác động lên key/token hiện hữu.
- [ ] Key cũ trước 8.7 đã được xem xét trước khi bật global SSH expiry.
- [ ] Khi user nghỉ việc, personal tokens/SSH keys và integrations do họ sở hữu được rà soát.
- [ ] Khi credential lộ, revoke ngay và đánh giá Git/REST operations đã thực hiện.
- [ ] Token/key dùng chung nhiều integration đã được tách.
- [ ] Sau revoke, kiểm thử request mới thất bại và cập nhật inventory.

## 20. Câu hỏi tự kiểm tra

**Câu 1.** HTTP access token của Bitbucket Data Center dùng cho những giao thức nào?  
**Đáp án:** Git qua HTTPS và Bitbucket REST API.

**Câu 2.** Có thể dùng HTTP access token để đăng nhập web UI không?  
**Đáp án:** Không. Token không phải credential đăng nhập giao diện web.

**Câu 3.** Personal token khác project/repository token thế nào?  
**Đáp án:** Personal token gắn với user và quyền của user; project/repository token gắn với phạm vi tài nguyên tương ứng.

**Câu 4.** Ai có thể tạo personal HTTP token?  
**Đáp án:** User tự tạo trong Manage account; system admin không tạo token thay user.

**Câu 5.** Project/repository HTTP token cần điều kiện license nào?  
**Đáp án:** Cần Bitbucket Data Center license và quyền project/repository admin tương ứng.

**Câu 6.** Có thể sửa expiry của token sau khi tạo không?  
**Đáp án:** Không. Tạo token mới nếu cần hạn khác, chuyển integration rồi thu hồi token cũ.

**Câu 7.** Token có thể merge pull request không?  
**Đáp án:** Không theo giới hạn HTTP access token được Atlassian nêu; merge tạo commit cần user có email hợp lệ.

**Câu 8.** Repository token có project-level permissions không?  
**Đáp án:** Không. Repository token không thể có project-level permissions.

**Câu 9.** Vì sao không nên dùng một token cho nhiều integration?  
**Đáp án:** Khi một hệ thống bị lộ, có thể revoke đúng token mà không làm hỏng các integration khác.

**Câu 10.** SSH user key đại diện cho ai?  
**Đáp án:** User sở hữu key; mọi thao tác bị giới hạn theo quyền của account đó.

**Câu 11.** SSH system access key phù hợp với ai?  
**Đáp án:** Build/deploy server hoặc hệ thống automation không nên lưu credential của một user cụ thể.

**Câu 12.** Project access key áp dụng cho phạm vi nào?  
**Đáp án:** Tất cả repository trong project tương ứng.

**Câu 13.** Repository access key Read có thể làm gì?  
**Đáp án:** Clone, fetch và pull; không được push.

**Câu 14.** Có thể dùng cùng SSH key cá nhân làm system access key không?  
**Đáp án:** Không. Key personal user và key project/repository access không thể tái sử dụng chéo loại.

**Câu 15.** SSH system access key có thể bỏ qua hook Verify Commit Signature không?  
**Đáp án:** Có thể push commit chưa ký GPG ngay cả khi hook này bật; cần đánh giá ngoại lệ và giới hạn quyền.

**Câu 16.** Admin có thể ép SSH key hết hạn trên toàn instance không?  
**Đáp án:** Có. Admin đặt Automatic expiry trong Settings → Keys and tokens; chính sách ảnh hưởng key hiện có.

**Câu 17.** Vì sao cần kiểm tra key tạo trước Bitbucket 8.7 trước khi bật global expiry?  
**Đáp án:** Chúng không có Created date; khi bật expiry lần đầu, Bitbucket gán ngày tạo bằng ngày bật policy, có thể ảnh hưởng hàng loạt.

**Câu 18.** SSH server nhúng của Bitbucket cho phép mở shell trên host không?  
**Đáp án:** Không. Nó chỉ cho phép một số lệnh Git hosting và không phải SSH shell của hệ điều hành.

**Câu 19.** Token project/repository nên dùng Basic hay Bearer?  
**Đáp án:** Tài liệu Data Center 11.0 có nội dung không nhất quán; phần cảnh báo yêu cầu Bearer. Cần kiểm thử trên đúng version và xem xét giới hạn Git LFS.

**Câu 20.** Xóa SSH access key ở một repository có đảm bảo thu hồi key khỏi toàn bộ Bitbucket không?  
**Đáp án:** Không nếu key đã được đăng ký ở nơi khác. Global admin/sysadmin cần kiểm tra tất cả usage và thu hồi toàn diện.

## 21. Ghi nhớ

Quản lý credential trong Bitbucket Data Center cần tách rõ **token theo user/project/repository** và **SSH key cá nhân/system**. Personal token và SSH user key dùng quyền của user; project/repository token và system access key phục vụ automation theo phạm vi tài nguyên. Mỗi integration nên có credential riêng, quyền tối thiểu, owner, expiry và quy trình revoke. System admin có thể bắt buộc expiry token/key, giới hạn loại SSH key và độ dài; bật global SSH expiry cần đánh giá key hiện hữu, đặc biệt các key tạo trước 8.7. Với system access key, lưu ý ngoại lệ có thể push commit chưa ký GPG dù Verify Commit Signature hook bật. SSH Data Center cần được bật ở cấp instance và cấu hình đúng SSH base URL/port/load balancer. Token/key chỉ giải quyết xác thực; quyền project/repository, branch restrictions, merge checks và quy trình review vẫn quyết định thao tác nào được phép.

### Tài liệu tham khảo chính thức

- [Atlassian — HTTP access tokens, Bitbucket Data Center 11.0](https://confluence.atlassian.com/bitbucketserver/http-access-tokens-939515499.html): token cá nhân/project/repository, permission, expiry và cách xác thực Git/REST.
- [Atlassian — Managing HTTP access tokens, Bitbucket Data Center 11.0](https://confluence.atlassian.com/bitbucketserver/managing-personal-access-tokens-1005339986.html): admin edit/delete token và bắt buộc expiry.
- [Atlassian — Managing keys, Bitbucket Data Center 10.4](https://confluence.atlassian.com/bitbucketserver104/managing-keys-1822592086.html): admin expiry, allowed key types, minimum key lengths và quản lý personal/system keys.
- [Atlassian — SSH user keys for personal use, Bitbucket Data Center 11.0](https://confluence.atlassian.com/bitbucketserver/ssh-user-keys-for-personal-use-776639793.html): user key, identity, key types, expiry và đăng ký SSH key.
- [Atlassian — SSH access keys for system use, Bitbucket Data Center 10.5](https://confluence.atlassian.com/bitbucketserver/ssh-access-keys-for-system-use-776639781.html): project/repository system access keys, Read/Read-Write, expiry, GPG exception và xóa key.
- [Atlassian — Enable SSH access to Git repositories, Bitbucket Data Center 11.0](https://confluence.atlassian.com/bitbucketserver/ssh-access-776640358.html): bật SSH, SSH base URL, port, load balancer và embedded SSH server.
- [Atlassian — SSH key types and creation](https://confluence.atlassian.com/bitbucketserver085/creating-ssh-keys-1185452165.html): loại SSH key và tạo key pair.
- [Atlassian — SSH port forwarding, Bitbucket Data Center 10.2](https://confluence.atlassian.com/bitbucketserver102/setting-up-ssh-port-forwarding-1791788502.html): port forwarding và SSH URL khi chạy sau proxy/load balancer.
- [Atlassian — Using GPG keys, Bitbucket Data Center 10.5](https://confluence.atlassian.com/bitbucketserver/using-gpg-keys-913477014.html): ký và xác minh commit/tag, Verify Commit Signature hook.

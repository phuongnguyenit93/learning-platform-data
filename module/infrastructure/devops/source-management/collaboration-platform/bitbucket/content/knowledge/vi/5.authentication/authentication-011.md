# Di chuyển tích hợp cũ từ app passwords sang API tokens trong Bitbucket Cloud

Các tích hợp Bitbucket Cloud viết từ trước có thể đang dùng **app password** để xác thực Git qua HTTPS, gọi REST API, đồng bộ mã nguồn hoặc chạy các tác vụ CI/CD. Atlassian đã thay thế app passwords bằng **API tokens có phạm vi quyền (scopes)**. Vì vậy, khi hệ thống xuất hiện lỗi xác thực sau khi từng hoạt động bình thường, bạn cần kiểm kê nơi sử dụng credential cũ, tạo token mới với phạm vi phù hợp và cập nhật từng tích hợp.

Bài thuộc chương **Xác thực** của mô-đun **COLLABORATION_BITBUCKET**. Đây là kỹ năng cần thiết khi cộng tác qua workspace, repository Git, branch và pull request, đồng thời vận hành code review, merge checks, Bitbucket Pipelines, runner, webhook và các quy trình phát hành theo nhóm.

> **Bối cảnh thời gian (tháng 12/2026):** Atlassian ngừng cho tạo mới app passwords từ **09/09/2025**. Theo thông báo lịch chuyển đổi được cập nhật ngày 03/06/2026, các đợt gián đoạn có kế hoạch diễn ra **09/06–27/07/2026** và app passwords kết thúc vòng đời vào **28/07/2026**. Một số trang hỗ trợ cũ vẫn ghi mốc vô hiệu hóa 09/06/2026; khi đối chiếu lịch thực thi, dùng [thông báo brownout và kết thúc vòng đời được Atlassian cập nhật](https://community.atlassian.com/forums/discussion/3237429/deprecation-notice-bitbucket-cloud-app-password-brownout-schedule-and-next-steps). Tại thời điểm bài học, **không tiếp tục phụ thuộc vào app passwords**.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Phát hiện các vị trí tích hợp còn sử dụng app password mà không để lộ giá trị bí mật.
- Phân biệt **app password**, **API token cá nhân**, **repository/project/workspace access token**, SSH key và OAuth.
- Tạo API token có scopes và thời hạn phù hợp; hiểu rằng scopes **không tự cấp thêm quyền repository**.
- Di chuyển đúng cách các trường hợp **Git HTTPS**, **REST API**, **Sourcetree**, script và CI/CD.
- Thực hiện quy trình **kiểm thử → chuyển credential → xác minh → thu hồi credential cũ** với dấu vết và phương án khắc phục.
- Chẩn đoán lỗi `401`, `403`, lỗi Git và token hết hạn sau khi chuyển đổi.

## 2. Vì sao phải chuyển đổi?

**App password** từng là credential riêng cho một tài khoản Bitbucket Cloud, dùng trong nhiều ứng dụng và script. API token thay thế cũng gắn với người dùng nhưng được tạo qua tài khoản Atlassian, chọn **Bitbucket** làm ứng dụng, khai báo **scopes**, thời hạn hết hiệu lực và (khi được hỗ trợ) giới hạn tới workspace cụ thể.

| Thuộc tính | App password (cũ) | API token có scopes (thay thế) |
| --- | --- | --- |
| Tình trạng | Hết vòng đời; không dùng cho tích hợp mới. | Cơ chế dành cho Git HTTPS và Bitbucket Cloud REST API hiện hành. |
| Nơi tạo/quản lý | Bitbucket Personal settings → App passwords (di sản). | Atlassian Account → Security → Create and manage API tokens. |
| Mô hình quyền | Quyền app password cũ. | Scopes dạng `read:repository:bitbucket`, `write:pullrequest:bitbucket`… |
| Thời hạn | Theo cơ chế cũ. | Chọn ngày hết hạn khi tạo; phải có lịch gia hạn/thay thế. |
| Danh tính | Gắn với người dùng. | Gắn với tài khoản Atlassian của người tạo; quyền hiệu lực vẫn bị giới hạn bởi quyền tài khoản. |
| Có thể xem lại giá trị? | Không nên kỳ vọng lấy lại bí mật cũ. | Token mới **chỉ hiển thị một lần** lúc tạo; không đọc lại hay chỉnh scopes sau đó. |
| Dùng đăng nhập web? | Không. | **Không.** API token không thay thế mật khẩu/SSO khi vào giao diện Bitbucket. |

**Không phải thay một chuỗi bí mật là xong.** Với API token, có sự khác nhau giữa cách khai báo username khi gọi **Git HTTPS** và khi gọi **REST API**; scopes cũng tách riêng quyền đọc/ghi đối với repository, pull request, pipeline, webhook.

## 3. Xác định loại credential phù hợp trước khi di chuyển

| Nhu cầu | Phương án phù hợp | Lưu ý |
| --- | --- | --- |
| Git HTTPS trên máy lập trình viên | Git Credential Manager hoặc API token riêng | Có thể dùng SSH thay cho HTTPS nếu được cho phép; app password không còn là lựa chọn. |
| Script gọi Bitbucket REST API theo danh tính người dùng | API token có scopes, hoặc OAuth nếu ứng dụng phù hợp | API token bị giới hạn bởi quyền của tài khoản sở hữu. |
| Sourcetree / công cụ bên thứ ba hỗ trợ API token | Cập nhật phiên bản và nhập API token | Có thể cần đổi trường username sang **email Atlassian** trong ứng dụng. |
| CI/CD bên ngoài clone hoặc push Git | Credential được công cụ hỗ trợ, lưu trong kho secrets | Tách quyền Read và Write; không hard-code token trong mã nguồn. |
| Ứng dụng tự động chỉ thao tác với một repository/project/workspace | Cân nhắc **access token gắn tài nguyên** | Loại token này **khác** API token gắn người dùng; quyền, cú pháp, điều kiện gói dịch vụ khác nhau. |
| Ứng dụng tích hợp cần cấp quyền thay mặt nhiều người dùng | **OAuth** nếu giải pháp hỗ trợ | Atlassian khuyến nghị OAuth cho ứng dụng/tích hợp khi có thể; tránh chia sẻ API token cá nhân. |
| Git qua SSH đang hoạt động | Tiếp tục SSH key theo chính sách | Di chuyển app password không có nghĩa phải chuyển mọi SSH key sang API token. |

Không lấy API token cá nhân của một nhân viên đưa vào mọi runner hoặc webhook. Cần phân tích tác vụ và lựa chọn mô hình danh tính theo cách vận hành lâu dài, đặc biệt khi nhân viên đổi vai trò hoặc rời tổ chức.

## 4. Quy trình di chuyển an toàn từ đầu đến cuối

```mermaid
flowchart TD
    A["Kiểm kê nơi dùng app password"] --> B["Phân nhóm Git / REST / ứng dụng / CI"]
    B --> C["Xác định chủ sở hữu và quyền cần thiết"]
    C --> D["Tạo API token có scopes và hạn dùng"]
    D --> E["Lưu vào kho secrets / credential helper"]
    E --> F["Kiểm thử kết nối và thao tác thật"]
    F --> G{"Đạt tiêu chí kiểm thử?"}
    G -->|"Chưa"| H["Kiểm tra username, scopes, quyền và công cụ"]
    H --> F
    G -->|"Đạt"| I["Chuyển cấu hình sản xuất"]
    I --> J["Theo dõi hoạt động, xác minh log an toàn"]
    J --> K["Thu hồi credential cũ và cập nhật tài liệu"]
```

### Bước 1 — Kiểm kê mọi nơi từng dùng app password

Tạo bảng theo dõi **metadata**, không ghi token/app password thật:

| Tích hợp giả định | Hình thức cũ | Chức năng | Nơi lưu bí mật | Người chịu trách nhiệm |
| --- | --- | --- | --- | --- |
| Máy developer | HTTPS + app password | Fetch/push `portal-api` | Credential Manager | An |
| Script kiểm tra PR | REST + Basic Auth | Đọc PR, cập nhật bình luận | Secret store của job | Bình |
| Jenkins đồng bộ mã | HTTPS + app password | Clone repository private | Jenkins Credentials | Nhóm DevOps |
| Sourcetree | App password lưu trong account | Clone/push/pull | Credential store ứng dụng | Chi |
| Tool điều khiển pipeline | REST + Basic Auth | Kích hoạt và xem trạng thái build | Kho bí mật dịch vụ | Nhóm Release |

Kiểm tra **cấu hình**, không mở hay xuất nội dung secret nếu không cần. Nơi thường bị bỏ sót: credential helper của Git, Jenkins credentials, GitHub Actions/GitLab CI variables, Bitbucket Pipelines variables, runner tự quản, Docker/Kubernetes secrets, lịch chạy cron, công cụ review hoặc mirror, tài liệu hướng dẫn nội bộ và app tích hợp.

Phân loại từng nơi theo câu hỏi: gọi Git hay REST API? Cần đọc hay ghi? Quyền với repository, PR hay pipeline? Chạy bằng danh tính cá nhân hay dịch vụ? Có cần hỗ trợ OAuth/access token gắn tài nguyên không?

### Bước 2 — Lập bản đồ quyền cũ → scopes mới

Không chuyển quyền theo suy đoán rằng scope `write` tự bao gồm `read`. Với API token, nhiều scopes **độc lập**; ví dụ `write:repository:bitbucket` không ngầm thêm `read:repository:bitbucket`.

| Công việc cần thực hiện | Scopes API token thường cần | Điểm cần lưu ý |
| --- | --- | --- |
| Clone/fetch/pull repository private qua Git HTTPS | `read:repository:bitbucket` | Tài khoản vẫn phải có quyền đọc repository. |
| Push qua Git HTTPS | `read:repository:bitbucket`, `write:repository:bitbucket` | Branch restrictions có thể ngăn push vào nhánh bảo vệ. |
| Đọc metadata hoặc nội dung repository qua REST | `read:repository:bitbucket` | Endpoint cụ thể có thể yêu cầu scope bổ sung. |
| Đọc/danh sách pull request qua REST | `read:pullrequest:bitbucket` | Quyền PR khác quyền repository. |
| Tạo, cập nhật, phê duyệt hoặc merge pull request qua REST | `write:pullrequest:bitbucket` và scopes khác theo endpoint | `write:pullrequest` không ngầm cấp `read:repository`; vẫn tuân thủ quy tắc merge. |
| Xem thông tin Bitbucket Pipelines | `read:pipeline:bitbucket` | Không ngầm có quyền chạy pipeline. |
| Chạy/dừng pipeline qua REST | `write:pipeline:bitbucket` và quyền cần thiết | Kiểm tra thêm scope endpoint, repository và chính sách. |
| Quản lý pipeline variables | `admin:pipeline:bitbucket` nếu endpoint hỗ trợ | Quyền nhạy cảm; chỉ cấp khi thật sự cần. |
| Đọc webhook / tạo, cập nhật webhook | `read:webhook:bitbucket` / `write:webhook:bitbucket` | Một số webhook API cần thêm scopes liên quan. |

Ví dụ, script **chỉ đọc pull request** thường không cần `admin:repository:bitbucket` hay `write:pipeline:bitbucket`. Hãy mở **tài liệu từng endpoint REST** để xác định tập scopes đầy đủ; bảng trên là điểm bắt đầu, không thay thế đặc tả endpoint.

### Bước 3 — Tạo API token mới có scopes

Trong Bitbucket Cloud:

1. Mở avatar tài khoản → **Account settings** của Atlassian.
2. Chọn **Security → Create and manage API tokens**.
3. Chọn **Create API token with scopes** (không dùng loại token không có scopes cho Bitbucket Git/API).
4. Đặt tên theo mục đích, ví dụ `jenkins-portal-api-read` hoặc `pr-bot-review`, và chọn **ngày hết hạn** để phục vụ xoay vòng.
5. Chọn **Bitbucket** làm ứng dụng, rồi chọn scopes đã xác định. Nếu giao diện hỗ trợ giới hạn workspace thì cân nhắc giới hạn thích hợp.
6. Kiểm tra lại, bấm **Create token**, và **lưu giá trị token một lần** vào kho bí mật phù hợp. Sau khi đóng màn hình sẽ không thể xem lại token.

**API token không thể chỉnh scopes hay khôi phục giá trị sau khi tạo.** Nếu thiếu scope, tạo token thay thế theo quy trình kiểm thử/chuyển đổi rồi thu hồi token không còn dùng. Không giải quyết mọi lỗi bằng token phạm vi Admin rộng.

### Bước 4 — Chuẩn bị nơi lưu credential

- Git local: ưu tiên Git Credential Manager hoặc credential helper sử dụng kho lưu trữ an toàn.
- Jenkins/GitHub Actions/Bitbucket Pipelines: dùng tính năng **Secrets/Credentials/secured variables** của nền tảng; hạn chế ai được đọc hoặc sửa secret.
- Kubernetes/container/runner: áp dụng cơ chế secret store hiện có, kiểm soát quyền truy cập và không in secret trong log.
- Không commit token vào `bitbucket-pipelines.yml`, `config.js`, `.env` thực tế, Dockerfile hoặc tập lệnh. Không nhúng token vào Git remote cố định.
- Mỗi ứng dụng nên có credential riêng với phạm vi cần thiết để dễ thu hồi và xác định ảnh hưởng nếu lộ.

### Bước 5 — Kiểm thử trước khi chuyển sản xuất

Xác định tiêu chí phù hợp với từng tích hợp: Git phải clone/fetch được, push vào nhánh được phép; script REST phải trả dữ liệu cần thiết; job CI phải chạy phần build/check và không lộ credential. Ghi **kết quả**, **thời điểm**, **tích hợp**, **HTTP status** khi cần, không ghi bí mật.

### Bước 6 — Chuyển cấu hình và thu hồi

Trong từng tích hợp, thay credential cũ bằng token đã thử thành công. Giám sát lần chạy kế tiếp và các job được kích hoạt theo lịch. Khi chắc chắn không còn phụ thuộc vào app password, đánh dấu mục kiểm kê đã chuyển và thu hồi credential cũ nếu còn hiển thị trong phần quản lý.

Do app passwords đã kết thúc vòng đời, **không dùng lại app password làm phương án rollback**. Nếu token mới trục trặc, khôi phục bằng token mới hợp lệ đã kiểm thử, sửa scopes/quyền hoặc chuyển sang cơ chế xác thực được hỗ trợ. Nếu không thể di chuyển một sản phẩm bên thứ ba do bản quá cũ, cần cập nhật sản phẩm hoặc thay cơ chế tích hợp.

## 5. Trường hợp A — Di chuyển Git HTTPS trên máy lập trình viên

### Hiểu đúng username khi dùng API token

Git HTTPS với API token chấp nhận **Bitbucket username** (phân biệt chữ hoa/thường) hoặc username cố định như `x-bitbucket-api-token-auth`. Khi Git hỏi **Password**, nhập **API token**, không nhập mật khẩu Atlassian.

Ví dụ dưới đây dùng repository giả định; không có credential thật:

```bash
# Kiểm tra URL remote Git hiện tại
git remote -v

# Đặt remote HTTPS, không nhúng giá trị token
git remote set-url origin \
  https://x-bitbucket-api-token-auth@bitbucket.org/acme-engineering/portal-api.git

# Thử quyền đọc remote; Git có thể hỏi API token ở dấu nhắc password
git ls-remote origin
```

Khi cần push, hãy dùng nhánh thử nghiệm mà nhóm cho phép, bảo đảm token có **cả read + write repository scopes** và tài khoản có quyền Write.

**Không đặt** `https://username:TOKEN@bitbucket.org/...` vào lệnh, `.git/config` hay tài liệu. URL có token có thể bị lưu trong lịch sử shell, `git remote -v`, nhật ký runner hoặc bản sao cấu hình. Nếu credential helper đang lưu app password, xóa đúng **mục credential liên quan đến Bitbucket** trong kho bảo mật của hệ điều hành rồi nhập token mới. Không xóa toàn bộ credentials của người dùng.

Nếu Git đang dùng **SSH URL** và SSH key hoạt động bình thường, không có app password trong kênh này để thay. Cần kiểm tra các tool khác có đang dùng Git HTTPS/REST riêng hay không.

## 6. Trường hợp B — Di chuyển script gọi REST API

Khác với Git HTTPS, **Bitbucket Cloud REST API dùng email tài khoản Atlassian khi xác thực HTTP Basic bằng API token**; không dùng Bitbucket username, tên token hoặc email không thuộc tài khoản tạo token. Ngoài Basic, API token còn có thể được gửi bằng **Bearer** header.

### Cách thử Basic Auth mà không in token

Ví dụ bên dưới dành cho terminal có `curl` (Bash/Git Bash). URL là giả định:

```bash
# Chỉ chứa email trong câu lệnh; curl yêu cầu nhập token ở dấu nhắc password
curl --fail-with-body --request GET \
  --user 'bot-owner@example.com' \
  --header 'Accept: application/json' \
  'https://api.bitbucket.org/2.0/repositories/acme-engineering/portal-api'
```

Thay `bot-owner@example.com` bằng **email Atlassian của tài khoản tạo token**. Nhập giá trị API token khi `curl` yêu cầu mật khẩu; quyền `read:repository:bitbucket` và quyền truy cập repository phải hợp lệ.

Lưu ý: `curl --fail-with-body` cần phiên bản curl hỗ trợ tùy chọn này; nếu phiên bản cũ, có thể dùng `--fail`. Trên **Windows PowerShell 5.1**, `curl` có thể là alias của `Invoke-WebRequest`; sử dụng `curl.exe` hoặc terminal Git Bash cho các lệnh minh họa.

### Cách dùng Bearer khi chạy job tự động

Với job tự động, hãy để nền tảng đưa API token vào biến bí mật `BITBUCKET_API_TOKEN`; ví dụ Bash/Git Bash:

```bash
# BITBUCKET_API_TOKEN do secret store cung cấp; tuyệt đối không gán giá trị thật trong script
curl --fail-with-body --request GET \
  --header "Authorization: Bearer $BITBUCKET_API_TOKEN" \
  --header 'Accept: application/json' \
  'https://api.bitbucket.org/2.0/repositories/acme-engineering/portal-api'
```

Không chạy `set -x` hay bật log debug in HTTP headers trong job chứa token. Biến môi trường không tự động bảo đảm bí mật nếu job, tiến trình hoặc người dùng hệ thống có thể đọc nó; kết hợp với quản trị secret của môi trường thực thi.

REST API endpoint khác nhau đòi scopes khác nhau. Ví dụ tool đọc PR cần xem scopes `read:pullrequest:bitbucket` và các quyền liên quan ở từng endpoint; tool điều khiển pipelines có thể cần `write:pipeline:bitbucket`. **Đừng mặc định** rằng token dùng `git clone` cũng đủ để gọi mọi REST API.

## 7. Trường hợp C — Sourcetree và ứng dụng bên thứ ba

Atlassian hướng dẫn di chuyển app password trong Sourcetree bằng cách tạo API token và cập nhật tài khoản trong ứng dụng:

1. Nâng cấp Sourcetree lên bản hỗ trợ API token. Theo tài liệu Atlassian, tối thiểu **4.2.14 trên macOS** hoặc **3.4.24 trên Windows**, và nên dùng bản được hỗ trợ mới nhất.
2. Tạo API token với scopes ứng dụng cần. Đối với tính năng duyệt tài khoản/workspace, clone, push, pull, có thể cần `read:user:bitbucket`, `read:workspace:bitbucket`, `read:repository:bitbucket`, `write:repository:bitbucket`; các scopes PR là tùy mục đích.
3. Windows: **Tools → Options → Authentication**; macOS: **Sourcetree → Preferences/Settings → Accounts**.
4. Chọn host **Bitbucket**, loại xác thực **API Token**; nhập **email Atlassian** vào trường User Email và token mới vào trường API Token.
5. Lưu, kiểm tra liệt kê repository, clone/fetch và push theo đúng quyền.

Với các ứng dụng bên thứ ba dùng Basic Auth, hướng dẫn chung của Atlassian là thay **username cũ bằng email Atlassian**, và thay **app password bằng API token mới**. Tuy vậy, hãy đọc tài liệu/phiên bản của chính ứng dụng: giao diện Git CLI và giao diện API/integration có thể cần username khác nhau, và một số tool cũ không nhận API token nếu chưa nâng cấp.

**Ví dụ khác:** Renovate bot tích hợp Bitbucket có thể nhận token thông qua secret/environment variable do công cụ hỗ trợ. Không đặt token nguyên văn trong `config.js` đã commit. Kiểm tra các tên biến, scopes cần thiết và luồng xác thực theo phiên bản Renovate đang vận hành.

## 8. Trường hợp D — CI/CD, runners và tích hợp phát hành

### Thay secret tại điểm sử dụng

Một pipeline thường không chỉ có một điểm xác thực: job có thể clone từ repo khác, cập nhật commit status, tạo PR tự động, điều khiển Bitbucket Pipelines hoặc đọc artifact. Cần kiểm kê **mỗi lệnh và endpoint**, rồi gắn token/scopes phù hợp.

Ví dụ luồng thay ở hệ thống CI bên ngoài:

1. Trong kho secrets của hệ thống, tạo một mục mới như `BITBUCKET_API_TOKEN` (được đánh dấu bí mật) với API token đã kiểm thử.
2. Chỉnh cấu hình Git/API client sử dụng mục này theo giao thức được hỗ trợ, đồng thời giữ URL và log không chứa secret.
3. Chạy thử job có thể đọc repository, thao tác PR hoặc trigger pipeline trong môi trường được phép.
4. Đưa cấu hình mới vào quy trình chạy chính; theo dõi lần chạy có lịch và các nhánh release quan trọng.
5. Ngừng sử dụng mục app password cũ; thu hồi token/credential không còn cần thiết và cập nhật ngày hết hạn trong quy trình vận hành.

Bitbucket Pipelines có cơ chế xác thực/mã định danh được nền tảng cấp cho một số thao tác của job. **Không tự thêm API token nếu tính năng tích hợp sẵn đã đáp ứng nhu cầu**; cần API token hoặc access token khi job thực hiện thao tác riêng ngoài phạm vi credential được cung cấp.

### API token gắn người dùng khác access token gắn tài nguyên

| Loại | Gắn với | Phù hợp khi |
| --- | --- | --- |
| **API token** | Tài khoản Atlassian cá nhân/tài khoản quản lý tích hợp | Script có yêu cầu tác vụ theo danh tính người dùng và scopes. |
| **Repository access token** | Một repository | Job dịch vụ chỉ cần quyền tại một repository. |
| **Project access token** | Một project | Tích hợp hoạt động trong phạm vi project được phép. |
| **Workspace access token** | Một workspace | Tích hợp được phép thao tác với phạm vi workspace theo chức năng sản phẩm/gói dịch vụ. |

Access tokens gắn tài nguyên là **cơ chế riêng**, không thể giả định cùng đường dẫn tạo, cú pháp username, scopes hoặc điều kiện gói với API token của tài khoản. Khi một job chỉ cần đọc Git, có thể cân nhắc SSH repository access key **read-only**, nếu phù hợp chính sách và khả năng sản phẩm.

### Webhook và runner có cần API token không?

- **Webhook gửi sự kiện ra ngoài** là cơ chế thông báo HTTP từ Bitbucket tới endpoint của bạn. Secret xác minh webhook, nếu được hỗ trợ/cấu hình, là vấn đề **xác thực sự kiện đến**; nó không phải app password để đăng nhập Git. Chỉ cần API token khi một thành phần dùng REST API để **đọc, tạo hoặc thay đổi webhook/đối tượng Bitbucket**.
- **Runner** là tác nhân thực thi bước build. Runner có cơ chế đăng ký/xác thực riêng; khi lệnh **bên trong runner** gọi Git hoặc REST API bằng app password cũ, chỉ credential của lệnh đó phải chuyển đổi. Không thay credential runner bằng API token một cách máy móc.

## 9. Chẩn đoán lỗi sau chuyển đổi

| Dấu hiệu | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| Git HTTPS `401`, “Invalid username or password” | Token cũ/sai, credential helper đang lưu app password, Bitbucket username nhập sai. | Kiểm tra remote, username Git hoặc `x-bitbucket-api-token-auth`, token còn hạn và kho credential. |
| REST API `401 Unauthorized` | Dùng Bitbucket username thay cho email Atlassian với Basic; token sai/hết hạn; cấu hình auth lỗi. | Kiểm tra **email Atlassian + token** hoặc Bearer; không dùng mật khẩu tài khoản. |
| REST `403 Forbidden` | Thiếu scopes hoặc tài khoản không có quyền thao tác. | So sánh scopes endpoint, quyền repository/project và chức năng đang gọi. |
| `git clone` thành công nhưng `git push` thất bại | Chỉ cấp `read:repository:bitbucket`, chưa có `write:repository:bitbucket`, thiếu quyền Write hoặc branch restriction. | Kiểm tra token và quyền trên nhánh; thử feature branch khi được phép. |
| API đọc được repo nhưng không đọc được PR | Repo read scope không bao gồm PR read scope. | Bổ sung token mới với `read:pullrequest:bitbucket` khi endpoint yêu cầu. |
| Sourcetree kết nối không thành công sau thay token | Phiên bản cũ, lưu credential cũ, nhập sai User Email/Auth Type. | Cập nhật ứng dụng, chọn API Token, sử dụng email Atlassian, làm mới credential. |
| Job CI thất bại sau một thời gian chạy ổn | Token hết hạn hoặc bị thu hồi, thay quyền người sở hữu, secret không được cập nhật ở job. | Kiểm tra ngày hết hạn, thông báo thay token, quyền và đường dẫn secret. |
| Job tự động còn gửi app password, hoạt động dừng hẳn | App passwords đã kết thúc vòng đời. | Tìm cấu hình còn sót, thay bằng API token/access token/OAuth được hỗ trợ. |

Phân biệt rõ: **`401`** thường gợi ý không xác thực được; **`403`** thường liên quan quyền truy cập hoặc chính sách. Tuy nhiên mã lỗi thực tế phụ thuộc endpoint và cách Bitbucket xử lý, nên phải đọc phản hồi cụ thể, không kết luận chỉ từ mã trạng thái.

### Tình huống: token mới đọc được repository nhưng không trigger pipeline

Một token chỉ có `read:repository:bitbucket` có thể đọc mã, nhưng không tự có quyền điều khiển Bitbucket Pipelines. Kiểm tra:

1. Đúng **endpoint** trigger pipeline và phương thức HTTP chưa?
2. Đã cấp scope `write:pipeline:bitbucket` và các scopes endpoint yêu cầu chưa?
3. Tài khoản sở hữu token có quyền thực tế với repository và pipeline không?
4. Branch, môi trường và chính sách triển khai có cho phép thao tác không?
5. Nếu thiếu scope, tạo token thay thế với scopes đúng rồi cập nhật secret, không chỉnh sửa token cũ.

## 10. Đề xuất vận hành an toàn sau di chuyển

**Một token cho một mục đích:** ví dụ `read-repo-mirror`, `pr-commenter`, `pipeline-trigger`; hạn chế dùng chung token cho hệ thống không liên quan.

**Quản lý vòng đời:** lưu metadata người sở hữu, phạm vi, hệ thống sử dụng, ngày tạo/hết hạn, kế hoạch thay token và người phê duyệt quyền. Không lưu **giá trị token** trong bảng inventory.

**Xoay vòng:** tạo token mới, đặt trong secret store, chạy xác minh, chuyển cấu hình, theo dõi và thu hồi token cũ. Kịch bản thất bại cần có khả năng tạo/đổi sang một token hợp lệ mới, không trông chờ app password.

**Thu hồi ngay khi nghi bị lộ:** không chỉ xóa token khỏi tệp. Thu hồi token tại Atlassian Account, kiểm tra log và quyền liên quan, xóa giá trị khỏi nơi lưu không an toàn. Nếu token từng được commit, điều tra lịch sử Git và quy trình xử lý secret.

**Giới hạn quyền:** scopes chỉ là một lớp. Quyền repository, branch restrictions, merge checks, quy tắc CI/CD và các hạn chế workspace vẫn phải được kiểm tra độc lập.

## 11. Bài thực hành: kế hoạch di chuyển cho nhóm

**Bối cảnh giả định:** Workspace `acme-engineering` có repository private `portal-api`. Nhóm phát hiện ba nơi từng dùng app password: Git của một developer, script REST đọc pull request và Jenkins job clone mã. Chỉ sử dụng môi trường học tập/tài khoản được cấp quyền; không công bố credential.

### Nhiệm vụ 1 — Thiết kế bảng chuyển đổi

Điền bảng sau trước khi thao tác:

| Hệ thống | Hoạt động | Credential đề xuất | Scopes | Kiểm thử thành công khi |
| --- | --- | --- | --- | --- |
| Git HTTPS | Fetch và push feature branch | API token hoặc GCM | Repository Read + Write | `git ls-remote` và push nhánh được phép. |
| Script REST | Đọc danh sách PR | API token / OAuth phù hợp | PR Read và scopes endpoint cần | API trả danh sách/metadata PR đúng. |
| Jenkins | Clone repository private | API token tối thiểu hoặc access key/token phù hợp | Repository Read | Checkout mã trong job thành công. |

### Nhiệm vụ 2 — Mô phỏng di chuyển REST an toàn

1. Với quyền hợp lệ, tạo API token tên `practice-pr-reader`, scopes tối thiểu và ngày hết hạn phù hợp.
2. Lưu token vào secret manager của môi trường thực hành, không đưa vào mã hoặc ảnh chụp.
3. Cấu hình REST client dùng **Atlassian email + API token** hoặc Bearer khi công cụ hỗ trợ; thử endpoint đọc PR mà bạn được phép gọi.
4. Ghi HTTP status và kết quả kiểm thử, không ghi headers chứa token.
5. Đánh giá có cần token chỉ đọc repository/PR hay không; không thêm quyền Admin nếu không có yêu cầu.
6. Sau bài thực hành, thu hồi token nếu không còn mục đích sử dụng.

### Nhiệm vụ 3 — Trả lời câu hỏi

1. Vì sao thay đúng chuỗi app password thành API token vẫn có thể thất bại ở REST API?
2. Git HTTPS và REST Basic dùng thông tin **username** nào khi xác thực bằng API token?
3. Một token có `write:repository:bitbucket` đã đủ để clone và push chưa?
4. Vì sao job chạy đúng hôm nay có thể lỗi sau vài tháng dù không thay code?
5. Khi job Jenkins chỉ cần clone một repository, vì sao không nên cấp `admin:repository:bitbucket`?
6. App password có còn là phương án rollback sau 28/07/2026 không?

**Gợi ý:** (1) khác username, scopes, phạm vi quyền và cách ứng dụng hỗ trợ; (2) Git: Bitbucket username hoặc username cố định, REST Basic: email Atlassian; (3) chưa, cần thêm Read và quyền repository; (4) token hết hạn/thu hồi hoặc quyền thay đổi; (5) vượt quyền cần thiết; (6) không.

## 12. Tài liệu Atlassian để tra cứu

- [Deprecation notice: Bitbucket Cloud app password brownout schedule and next steps](https://community.atlassian.com/forums/discussion/3237429/deprecation-notice-bitbucket-cloud-app-password-brownout-schedule-and-next-steps) — lịch brownout 09/06–27/07/2026 và kết thúc vòng đời 28/07/2026.
- [API tokens](https://support.atlassian.com/bitbucket-cloud/docs/api-tokens) — đặc điểm, giới hạn và cơ chế token gắn người dùng.
- [Create an API token](https://support.atlassian.com/bitbucket-cloud/docs/create-an-api-token) — các bước tạo và lựa chọn scopes.
- [Using API tokens](https://support.atlassian.com/bitbucket-cloud/docs/using-api-tokens/) — cách sử dụng với Git HTTPS và Bitbucket Cloud REST API.
- [API token permissions](https://support.atlassian.com/bitbucket-cloud/docs/api-token-permissions/) — quyền repository, pull request, pipelines, webhook và các scopes.
- [Add an API token to Sourcetree or another application](https://support.atlassian.com/bitbucket-cloud/docs/add-an-api-token-to-sourcetree-or-another-application/) — phiên bản hỗ trợ, email và cấu hình xác thực của ứng dụng.
- [Access tokens](https://support.atlassian.com/bitbucket-cloud/docs/access-tokens/) — phân biệt token gắn tài nguyên với API token cá nhân.
- [Bitbucket Cloud REST APIs](https://developer.atlassian.com/cloud/bitbucket/rest/) — kiểm tra scopes cụ thể theo endpoint.

## Kết luận

Di chuyển từ **app passwords sang API tokens** là một thay đổi **xác thực, phân quyền và vận hành credential**, không chỉ thay giá trị mật khẩu. Hãy kiểm kê tích hợp cũ, phân biệt Git HTTPS với REST/API client, chọn scopes tối thiểu, lưu token trong kho secrets, kiểm thử đúng hành động, chuyển lần lượt từng nơi dùng credential và quản lý vòng đời token mới. Khi áp dụng đúng, nhóm có thể tiếp tục làm việc an toàn với repository, pull request, Pipelines, webhook và các quy trình phát hành trên Bitbucket Cloud.

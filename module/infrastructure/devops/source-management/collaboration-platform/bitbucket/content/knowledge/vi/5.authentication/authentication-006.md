# Sử dụng API token với Git qua HTTPS và REST API đúng ngữ cảnh

Một lập trình viên có thể đăng nhập được Bitbucket trên trình duyệt nhưng lại nhận lỗi `Authentication failed` khi chạy `git push`, hoặc gọi REST API bằng `curl` mà luôn nhận HTTP 401. Nguyên nhân thường không phải repository bị hỏng: mỗi kênh giao tiếp cần **cách định danh và gửi API token riêng**.

Trong mô-đun **COLLABORATION_BITBUCKET**, nhóm dùng Bitbucket để quản lý repository Git, branch, pull request, code review, merge checks, Pipelines, webhook và runner. API token là một trong các phương thức giúp người dùng hoặc công cụ được xác thực khi thao tác Git qua HTTPS và gọi REST API. Chọn đúng phương thức, đúng quyền và bảo vệ token là điều kiện nền tảng trước khi tự động hóa thay đổi mã nguồn.

> **Phạm vi:** Bài học áp dụng cho **Bitbucket Cloud** với **API token có scopes của tài khoản Atlassian**. API token cá nhân của Cloud không đồng nhất với repository/project/workspace access token, OAuth access token hoặc personal access token của Bitbucket Data Center. Mọi tên workspace, repository và email trong ví dụ đều là giả định.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt xác thực **Git qua HTTPS**, **REST API**, **Git qua SSH** và đăng nhập giao diện Bitbucket.
2. Tạo API token có scopes, hạn dùng và phạm vi sử dụng phù hợp.
3. Sử dụng API token khi `git clone`, `fetch`, `pull` và `push` qua HTTPS mà không để lộ token trong remote URL.
4. Gọi Bitbucket Cloud REST API bằng **Basic authentication** hoặc **Bearer authentication** với đúng định danh.
5. Chẩn đoán lỗi HTTP 401/403, lỗi Git authentication và các lỗi do scope, quyền repository hoặc thông tin xác thực đã lưu.
6. Áp dụng nguyên tắc quyền tối thiểu, lưu trữ bí mật và thu hồi token khi tích hợp Pipelines, webhook hoặc công cụ bên ngoài.

## 2. Cùng một API token nhưng cách sử dụng khác nhau

Bitbucket Cloud hỗ trợ API token **gắn với tài khoản người dùng**, có các quyền (scopes) được chọn lúc tạo. Token cấp quyền trong giới hạn tài khoản sở hữu token **và** các scopes được cấp; một token không tự vượt qua quyền repository hay branch restrictions của người dùng đó.

| Ngữ cảnh | Kênh/địa chỉ | Định danh khi xác thực | Bí mật sử dụng |
| --- | --- | --- | --- |
| Git qua HTTPS | `https://bitbucket.org/<workspace>/<repo>.git` | **Bitbucket username** đúng chữ hoa/thường, hoặc username tĩnh `x-bitbucket-api-token-auth` | API token có scope Git phù hợp, nhập tại lời nhắc mật khẩu |
| REST API dùng Basic auth | `https://api.bitbucket.org/2.0/...` | **Email tài khoản Atlassian** gắn với token | API token dùng thay mật khẩu của Basic auth |
| REST API dùng Bearer auth | `https://api.bitbucket.org/2.0/...` | Không cần username/email trong header | `Authorization: Bearer <API_TOKEN>` |
| Git qua SSH | `git@bitbucket.org:<workspace>/<repo>.git` | SSH key và tài khoản gắn với khóa | **Không dùng API token** trong giao thức SSH |
| Đăng nhập trình duyệt | `https://bitbucket.org` | Cơ chế đăng nhập Atlassian/SSO và xác minh tương ứng | **Không đăng nhập bằng API token** |

**Điểm dễ nhầm nhất:** Git qua HTTPS dùng **Bitbucket username** hoặc một username tĩnh do Atlassian hỗ trợ; REST API dùng **Atlassian email** với Basic auth. Tên bạn đặt cho token (token label) không phải username. Tài khoản Atlassian có thể có email khác với Bitbucket username.

```mermaid
flowchart TD
    T["Atlassian API token<br/>gắn với tài khoản và scopes"]
    G["Git HTTPS<br/>bitbucket.org"]
    R["REST API<br/>api.bitbucket.org/2.0"]
    S["Git SSH<br/>SSH key, không dùng API token"]
    T -->|"Bitbucket username hoặc username tĩnh<br/>và token tại lời nhắc mật khẩu"| G
    T -->|"Basic: Atlassian email + token<br/>hoặc Bearer: token"| R
    S -.->|"Phương thức xác thực riêng"| G
```

### 2.1. API token thay thế app password trong Bitbucket Cloud

Atlassian ngừng cho tạo **app password mới từ ngày 9/9/2025** và vô hiệu hóa các app password hiện có từ **ngày 9/6/2026**. Vì vậy, tại thời điểm bài học này, không nên làm theo hướng dẫn cũ yêu cầu tạo app password để thao tác Git hoặc gọi REST API; hãy dùng API token có scopes hoặc phương thức xác thực được Atlassian hỗ trợ cho tình huống tương ứng.

**API token không phải mật khẩu tài khoản:** token có thể giới hạn scopes và thời hạn; mất hoặc lộ token cần thu hồi độc lập. API token không bỏ qua MFA của phiên đăng nhập trình duyệt, nhưng các lệnh dùng token thường không yêu cầu nhập mã MFA cho từng request.

## 3. Tạo API token đúng mục đích

### 3.1. Chuẩn bị trước khi tạo

Xác định bốn yếu tố:

1. **Người sử dụng:** lập trình viên chạy Git, script đọc repository hay công cụ CI/CD.
2. **Hành động:** chỉ đọc mã, cần push, xem pull request hay điều khiển Pipelines.
3. **Phạm vi tài nguyên:** workspace/repository mà tài khoản đang được cấp quyền; có thể giới hạn token vào một workspace nếu lựa chọn này được cung cấp.
4. **Vòng đời:** ngày hết hạn, người chịu trách nhiệm, cách xoay vòng và thu hồi token.

Ví dụ tên token dễ quản lý: `laptop-git-readwrite-2026q4` cho máy lập trình viên hoặc `ci-read-commits` cho công cụ chỉ lấy lịch sử commit. Không dùng chung một token cho cả laptop và runner; khi một nơi bị lộ sẽ khó xác định phạm vi ảnh hưởng.

### 3.2. Các bước trên tài khoản Atlassian

1. Đăng nhập tài khoản Atlassian sở hữu quyền Bitbucket cần sử dụng.
2. Mở trang quản lý token tại `https://id.atlassian.com/manage-profile/security/api-tokens`, hoặc vào **Account settings → Security → Create and manage API tokens**.
3. Chọn **Create API token with scopes**.
4. Đặt tên mô tả mục đích sử dụng; chọn ngày hết hạn phù hợp.
5. Chọn ứng dụng **Bitbucket**, sau đó chọn **scopes** đúng nhu cầu.
6. Xem lại thông tin, tạo token và **sao chép ngay vào nơi lưu bí mật an toàn**. Giá trị token chỉ hiển thị khi tạo; sau đó không xem lại hoặc sửa scopes của token cũ được.

Theo chính sách tài khoản Atlassian, hạn dùng API token có thể chọn từ **1 đến 365 ngày**. Khi cần quyền mới hoặc token đã hết hạn, hãy tạo token thay thế rồi cập nhật nơi sử dụng và thu hồi token cũ. Không chụp màn hình, gửi qua chat hoặc ghi token vào file mã nguồn để “dùng lại sau”.

### 3.3. Chọn scopes tối thiểu

| Nhu cầu | API token scopes Bitbucket Cloud | Ghi chú |
| --- | --- | --- |
| `git clone`, `fetch`, `pull` qua HTTPS | `read:repository:bitbucket` | Còn cần quyền đọc repository phù hợp. |
| Git HTTPS vừa đọc vừa `push` | `read:repository:bitbucket` **và** `write:repository:bitbucket` | Scope Write không tự bao hàm Read. Branch restrictions vẫn có hiệu lực. |
| GET danh sách commit hoặc nội dung mã bằng REST API | `read:repository:bitbucket` | Xem yêu cầu cụ thể của từng endpoint. |
| GET danh sách PR qua REST API | `read:pullrequest:bitbucket` | Scope đọc repository **không tự cấp** quyền đọc API pull request. |
| Tạo/chỉnh sửa/approve/merge PR qua API | `write:pullrequest:bitbucket` và các scopes bổ sung tùy endpoint | Quyền tài khoản và merge checks vẫn giới hạn thao tác. |
| Xem trạng thái hoặc log Pipelines | `read:pipeline:bitbucket` | Không cần quyền sửa pipeline để chỉ đọc kết quả. |
| Chạy hoặc điều khiển Pipelines qua API | `write:pipeline:bitbucket` và các scopes cần thiết khác | Scope Write không tự cấp Read. |

**Không suy diễn scope bằng tên gọi.** Các scope Read, Write và Admin của API token có thể độc lập; ví dụ `write:repository:bitbucket` không tự cấp `read:repository:bitbucket`. Tài liệu REST API của **endpoint cụ thể** mới là nguồn quyết định scopes nào bắt buộc. Scope là giới hạn đối với token, không thay thế quyền của tài khoản đối với repository, project, workspace hoặc nhánh.

## 4. Dùng API token với Git qua HTTPS

### 4.1. Clone repository và nhập token khi được hỏi

Giả sử người học đã được cấp quyền với repository private `checkout-api` trong workspace `acme-eng` và có token mang scope `read:repository:bitbucket`.

```bash
git clone https://x-bitbucket-api-token-auth@bitbucket.org/acme-eng/checkout-api.git
cd checkout-api
git remote -v
```

Git/credential helper có thể hiện lời nhắc mật khẩu. **Nhập API token vào ô Password**, không nhập mật khẩu tài khoản Atlassian. Username tĩnh `x-bitbucket-api-token-auth` do Bitbucket hỗ trợ; nếu không dùng username tĩnh, có thể thay bằng **Bitbucket username chính xác, phân biệt chữ hoa/thường**.

Trong trường hợp môi trường Git tự mở trình duyệt hoặc dùng Git Credential Manager (GCM), hãy tuân theo luồng xác thực mà trình quản lý thông tin xác thực cung cấp. Mục tiêu là lưu token vào kho bí mật thích hợp của hệ điều hành, tránh để token xuất hiện trong lịch sử lệnh hoặc file cấu hình repository.

### 4.2. Cập nhật remote HTTPS của repository đã clone

Nếu repository đang dùng remote URL không phù hợp, hãy thay nó bằng URL HTTPS **không chứa token**:

```bash
git remote -v
git remote set-url origin https://x-bitbucket-api-token-auth@bitbucket.org/acme-eng/checkout-api.git
git remote -v
git fetch origin
```

Lệnh `git remote -v` giúp xác minh không còn token trong URL. `git fetch origin` kiểm tra khả năng đọc dữ liệu từ remote; nếu repository private, quyền truy cập thực tế phải phù hợp với scopes và quyền tài khoản.

Nếu remote đang là dạng SSH (`git@bitbucket.org:...`), Git sẽ sử dụng **SSH key**. Muốn sử dụng API token theo ví dụ này thì remote phải chuyển sang **HTTPS**. Chuyển giao thức là lựa chọn cấu hình, không bắt buộc nếu nhóm đang sử dụng SSH key an toàn và đáp ứng chính sách.

### 4.3. Push qua HTTPS

Để gửi commit/branch lên Bitbucket, token cần có **cả** `read:repository:bitbucket` và `write:repository:bitbucket`; người dùng cũng phải có quyền ghi và thỏa branch restrictions:

```bash
git switch -c feat/cart-validation
# Chỉnh sửa tệp và lưu thay đổi trước khi chạy các lệnh dưới đây
git add .
git commit -m "Validate cart before checkout"
git push -u origin feat/cart-validation
```

`git commit` chạy trong kho cục bộ; `git push` mới cần xác thực remote. Token có quyền push không có nghĩa được push trực tiếp vào nhánh `main` nếu nhánh này bị giới hạn. Pull request, reviewer, merge checks và quy trình code review vẫn được Bitbucket quản lý riêng.

### 4.4. Tránh URL chứa token

**Không dùng** các mẫu sau trong file hướng dẫn nội bộ, terminal dùng chung, log CI hoặc cấu hình Git:

```text
# MINH HỌA KHÔNG AN TOÀN - KHÔNG CHẠY
https://USERNAME:REAL_API_TOKEN@bitbucket.org/acme-eng/checkout-api.git
git remote set-url origin https://USERNAME:REAL_API_TOKEN@bitbucket.org/acme-eng/checkout-api.git
```

Token nhúng trực tiếp vào URL có thể xuất hiện trong `git remote -v`, `.git/config`, lịch sử terminal, log build, báo cáo lỗi hoặc công cụ giám sát tiến trình. Dù Atlassian có mô tả một số trường hợp dùng token trong URL từ secret manager của CI, cách đó chỉ nên được đánh giá riêng theo hệ thống chạy và cách che giấu log/đối số; không dùng làm mặc định cho máy cá nhân.

Trên máy phát triển, ưu tiên **credential helper an toàn** (ví dụ Git Credential Manager và kho thông tin xác thực của hệ điều hành); không cấu hình `credential.helper store` vì chế độ này lưu bí mật dưới dạng văn bản thuần trong file. Nếu nhập token bằng prompt mỗi lần, không sao chép token vào dòng lệnh để tiết kiệm thao tác.

## 5. Gọi Bitbucket Cloud REST API bằng API token

Địa chỉ REST API chuẩn của Bitbucket Cloud bắt đầu bằng:

```text
https://api.bitbucket.org/2.0/
```

Ví dụ endpoint lấy commit mới nhất của một repository:

```http
GET /2.0/repositories/acme-eng/checkout-api/commits?pagelen=5 HTTP/1.1
Host: api.bitbucket.org
Accept: application/json
```

Đây là **GET List commits**. Phản hồi thường là JSON có mảng `values` và có thể có liên kết `next` để lấy trang tiếp theo. Chỉ có token scope `read:repository:bitbucket` vẫn chưa đủ nếu tài khoản không có quyền đọc kho private.

### 5.1. Basic authentication: dùng email Atlassian

Với Basic auth, cặp thông tin phải là:

```text
username = email tài khoản Atlassian (ví dụ dev@example.com)
password = API token có scopes Bitbucket phù hợp
```

Lệnh chạy với `curl` (Bash, Git Bash, WSL hoặc macOS/Linux):

```bash
curl --user "dev@example.com" \
  --header "Accept: application/json" \
  "https://api.bitbucket.org/2.0/repositories/acme-eng/checkout-api/commits?pagelen=5"
```

`curl --user` khi không kèm mật khẩu sẽ nhắc nhập mật khẩu; **nhập API token tại prompt**. Trên Windows PowerShell, dùng `curl.exe` thay `curl` nếu `curl` là alias của lệnh PowerShell. Ví dụ này tránh đưa token vào dòng lệnh. Không thay `dev@example.com` bằng Bitbucket username, token label hoặc địa chỉ email không gắn với token.

Basic auth gửi header dạng `Authorization: Basic base64(email:token)`. **Base64 chỉ là mã hóa biểu diễn, không phải mã hóa bảo mật**; sử dụng HTTPS và không in header Authorization ra log.

### 5.2. Bearer authentication: không cần email

Bitbucket Cloud REST API cũng hỗ trợ header:

```http
Authorization: Bearer <API_TOKEN>
Accept: application/json
```

Với Bearer, token là thông tin xác thực; không cần điền Atlassian email vào header. Khi tự viết client, có thể đưa token từ nơi lưu bí mật vào **header của HTTPS request** thay vì thêm vào URL. Ví dụ Python 3 dưới đây nhập token ẩn qua prompt, không in token hoặc đưa token vào đối số lệnh:

```python
from getpass import getpass
from urllib.request import Request, urlopen
import json

api_token = getpass("Bitbucket API token: ")
url = (
    "https://api.bitbucket.org/2.0/repositories/"
    "acme-eng/checkout-api/commits?pagelen=5"
)
request = Request(
    url,
    headers={
        "Authorization": f"Bearer {api_token}",
        "Accept": "application/json",
    },
    method="GET",
)

with urlopen(request, timeout=15) as response:
    data = json.load(response)

for commit in data.get("values", []):
    print(commit.get("hash", "")[:12], commit.get("message", "").splitlines()[0])
```

Đây là ví dụ **chạy từ máy người học**, giả sử repository tồn tại và token hợp lệ; nó không phải script CI. Trong CI, lấy token từ secret manager/biến bí mật được bảo vệ, không dùng `getpass` tương tác. Khi cần đọc nhiều trang, tiếp tục theo URL `next` trả về và giữ giới hạn domain/HTTPS tin cậy trước khi chuyển header chứa token sang request tiếp theo.

### 5.3. Basic khác Bearer như thế nào?

| Thuộc tính | REST Basic auth | REST Bearer auth |
| --- | --- | --- |
| Header | `Authorization: Basic <base64(email:token)>` | `Authorization: Bearer <token>` |
| Cần email Atlassian? | Có | Không |
| Đặt token ở đâu? | Phần password của Basic | Giá trị Bearer |
| Scopes và quyền repository | Vẫn phải đúng | Vẫn phải đúng |
| Điều cần tránh | Viết `email:token` trực tiếp trong lệnh hoặc log | In giá trị header hoặc lộ token trong log |

Không dùng biểu mẫu Bearer của REST để suy ra rằng Git CLI HTTPS sẽ dùng Bearer tự động. Git thông thường làm việc với HTTP credentials và credential helper; thực hành Git của bài sử dụng username + API token trong prompt mật khẩu.

## 6. API token không đồng nghĩa với mọi loại access token

Bitbucket Cloud có nhiều lựa chọn xác thực. Chọn theo ai sở hữu credential, tài nguyên cần truy cập và cơ chế quản trị:

| Loại credential | Phạm vi và chủ sở hữu điển hình | Khi nên cân nhắc |
| --- | --- | --- |
| **API token có scopes của tài khoản Atlassian** | Gắn với một người dùng Atlassian; có thể giới hạn scopes và workspace. | Git HTTPS cá nhân, script hoặc công cụ cần hành động dưới quyền người dùng đó. |
| **Repository/project/workspace access token** | Gắn với cấp tài nguyên Bitbucket Cloud tương ứng, có hệ quyền/scope **khác** với API token cá nhân. | Tích hợp tự động cần danh tính dịch vụ hoặc ranh giới repository/project/workspace rõ ràng. |
| **OAuth access token** | Được cấp cho ứng dụng/tích hợp theo OAuth; có vòng đời và scopes riêng. | Ứng dụng được người dùng ủy quyền, tích hợp đa người dùng; Atlassian khuyến nghị OAuth khi phù hợp. |
| **SSH key** | Khóa được gắn với tài khoản hoặc phạm vi được hỗ trợ. | Git qua SSH; không dùng trực tiếp cho REST API. |
| **App password (Bitbucket Cloud)** | Cơ chế cũ đã ngừng. | **Không dùng cho tích hợp mới**; app password hiện có đã bị vô hiệu hóa từ 9/6/2026. |
| **Personal access token (Bitbucket Data Center)** | Phụ thuộc instance Data Center tự quản trị. | Làm theo tài liệu và quy tắc riêng của Data Center, không áp dụng nguyên xi hướng dẫn Cloud. |

**Không trộn tên scope.** Ví dụ API token cá nhân dùng `read:repository:bitbucket`, trong khi repository access token có thể dùng scope `repository`. Hai loại credential có nguồn gốc và cơ chế phân quyền khác nhau; không nên copy scope hoặc username của loại này sang loại kia mà không kiểm tra tài liệu.

## 7. Sử dụng API token trong CI/CD và tích hợp nhóm

Trên máy cá nhân, prompt và credential manager có thể đáp ứng nhu cầu. Trong Bitbucket Pipelines, runner hoặc công cụ tự động bên ngoài, việc nhập token thủ công không khả thi. Quy trình hợp lý:

1. Xác định tác vụ: chỉ clone, đẩy commit tạo release branch, đọc PR, cập nhật commit status hay trigger pipeline.
2. Ưu tiên credential gắn với phạm vi tài nguyên/ứng dụng và quyền tối thiểu; nếu dùng API token cá nhân, phải có người chịu trách nhiệm bảo trì khi tài khoản đổi quyền hoặc rời tổ chức.
3. Tạo token riêng cho tích hợp, chọn scopes chính xác, đặt hạn dùng ngắn nhất hợp lý và thiết lập lịch xoay vòng.
4. Lưu trong **secret manager hoặc biến bảo mật** do nền tảng CI/CD cung cấp. Hạn chế quyền xem/sửa biến và không cho job từ nguồn mã không tin cậy truy cập credential có quyền cao.
5. Truyền credential qua kênh được công cụ hỗ trợ, bảo đảm không in ra log, artifact hoặc lệnh có thể bị ghi lại.
6. Khi thay token, triển khai token mới, xác minh tích hợp hoạt động rồi thu hồi token cũ.

Trong Bitbucket Pipelines, cần phân biệt **biến bí mật** và **runner**: runner chỉ là nơi thực thi job, không tự động bảo vệ token nếu script ghi bí mật ra log hoặc lưu token trên đĩa. Tương tự, webhook thường cần cơ chế xác minh tính xác thực của sự kiện gửi tới endpoint nhận; API token để gọi REST API không thay thế hoàn toàn việc kiểm soát webhook.

Ví dụ: một công cụ báo cáo chỉ đọc trạng thái build và danh sách commit nên có phạm vi đọc phù hợp, không nên nhận `write:repository:bitbucket` hay quyền quản trị. Một bot thực hiện push lên nhánh phát hành phải có quyền ghi Git và được kiểm soát thêm bởi branch restrictions, kiểm thử và code review.

## 8. Chẩn đoán lỗi có hệ thống

### 8.1. Lỗi Git HTTPS

| Triệu chứng | Khả năng thường gặp | Kiểm tra và cách xử lý |
| --- | --- | --- |
| `remote: Invalid username or password` | Dùng mật khẩu Atlassian/app password cũ, Bitbucket username sai hoặc credential cache cũ. | Dùng API token có scopes, kiểm tra Bitbucket username chính xác hoặc username tĩnh; cập nhật credential trong trình quản lý bí mật. |
| `git clone` thành công nhưng `git push` lỗi | Token chỉ có scope Read hoặc người dùng không có quyền Write; có thể bị branch restrictions. | Kiểm tra cả `read:repository:bitbucket` và `write:repository:bitbucket`, quyền repository và nhánh đích. |
| Git vẫn thử SSH dù đã tạo API token | Remote đang là `git@bitbucket.org:...`. | Kiểm tra `git remote -v`; nếu chủ đích dùng token thì đổi remote sang HTTPS. |
| Đổi token rồi vẫn nhận lỗi giống cũ | Credential helper hoặc công cụ Git GUI còn lưu token cũ. | Xóa **đúng** credential Bitbucket liên quan trong Credential Manager/Keychain/credential helper, rồi đăng nhập lại. |
| Tự nhiên lỗi sau thời gian hoạt động | Token hết hạn, bị revoke, tài khoản mất quyền hoặc repository đổi tên/chuyển workspace. | Kiểm tra hạn token, quyền tài khoản và URL remote; xoay vòng token nếu cần. |

Chỉ dùng lệnh không hiển thị bí mật khi kiểm tra:

```bash
git remote -v
git status
git fetch origin
```

Đừng bật verbose HTTP tracing hoặc chia sẻ log chứa header Authorization trừ khi đã có cơ chế che bí mật an toàn. Nếu từng đưa token vào remote URL, hãy thay remote bằng URL sạch và xử lý token như credential có khả năng đã lộ.

### 8.2. Lỗi REST API

| Mã/tình huống | Cách diễn giải | Hành động |
| --- | --- | --- |
| **HTTP 401 Unauthorized** | Credential bị thiếu, sai, hết hạn hoặc phương thức Basic/Bearer không đúng. | Với Basic dùng **Atlassian email + API token**; với Bearer dùng token. Kiểm tra token còn hiệu lực và đúng ứng dụng Bitbucket. |
| **HTTP 403 Forbidden** | Xác thực được nhưng thiếu scope hoặc thiếu quyền thao tác; có thể vướng chính sách. | Đọc tài liệu endpoint để xác định scopes và kiểm tra quyền tài khoản/repository/branch. |
| **HTTP 404 Not Found** | Sai workspace/repo slug/đường dẫn; đối tượng private có thể không được tiết lộ cho người thiếu quyền. | Kiểm tra URL và quyền đọc bằng tài khoản có quyền, không kết luận ngay là repository đã bị xóa. |
| **HTTP 400 Bad Request** | Dữ liệu request không hợp lệ, tham số hoặc JSON sai. | Kiểm tra method, body, query và tài liệu endpoint. |
| **HTTP 429 Too Many Requests** | Gặp giới hạn tần suất gọi API. | Tôn trọng thông tin rate limit và cơ chế thử lại với độ trễ phù hợp. |

Khi debug, **không đưa token hoặc header Authorization thật** vào issue tracker, pull request, ticket hỗ trợ hoặc log được chia sẻ. Thu thập phương thức (Git/REST), endpoint đã bỏ dữ liệu nhạy cảm, HTTP status, scopes dự kiến, thời điểm lỗi và thông tin token đã bị che; như vậy đủ để phân tích phần lớn vấn đề.

## 9. Thực hành theo tình huống

Giả sử nhóm có repository private `acme-eng/checkout-api`. Thành viên An cần lấy mã về máy, đẩy một feature branch và kiểm tra năm commit mới nhất qua REST API.

**Bước 1 — Chọn scopes.** An cần `read:repository:bitbucket` và `write:repository:bitbucket` cho Git; lệnh GET commits dùng lại quyền Read. Vì quyền yêu cầu khác nhau giữa đọc và ghi, chỉ chọn thêm Write nếu thực sự cần push.

**Bước 2 — Tạo token.** An tạo token tên `checkout-dev-https`, chọn ứng dụng Bitbucket, các scopes trên và hạn dùng hợp lý, rồi lưu token vào credential manager/secret store cá nhân. Không đưa token vào README hoặc repository.

**Bước 3 — Clone.**

```bash
git clone https://x-bitbucket-api-token-auth@bitbucket.org/acme-eng/checkout-api.git
cd checkout-api
```

An nhập token khi Git yêu cầu password.

**Bước 4 — Tạo nhánh và push.**

```bash
git switch -c feat/cart-validation
# Sau khi thay đổi các tệp cần thiết:
git add .
git commit -m "Add cart validation"
git push -u origin feat/cart-validation
```

Nếu chính sách nhóm bắt buộc review trước merge, An mở pull request trong Bitbucket; API token không loại bỏ bước review hoặc merge checks.

**Bước 5 — Xem commit qua REST API.** An dùng **email Atlassian**, không dùng Bitbucket username trong Basic auth:

```bash
curl --user "an@example.com" \
  --header "Accept: application/json" \
  "https://api.bitbucket.org/2.0/repositories/acme-eng/checkout-api/commits?pagelen=5"
```

An nhập **cùng API token** ở prompt để đọc kết quả. Nếu chuyển sang script dùng Bearer, cần gửi token trong header HTTPS được bảo vệ, không đưa token vào URL hay in ra log. Hai ví dụ chỉ chạy thành công khi token và tài khoản thực sự được cấp quyền ở repository.

**Bước 6 — Kết thúc vòng đời.** Khi không còn dùng máy/công cụ hoặc phát hiện credential có khả năng lộ, An truy cập trang quản lý API tokens, thu hồi token tương ứng; Git và REST API dùng token đó sẽ mất khả năng xác thực. Token hết hạn cần được thay thế có kiểm soát để không làm gián đoạn công cụ phụ thuộc.

## 10. Những điều không nên làm

- Không nhập **mật khẩu tài khoản Atlassian** thay API token vào Git HTTPS hoặc REST Basic auth.
- Không dùng email Atlassian làm Git username nếu đang dùng API token; cũng không dùng Bitbucket username thay email cho REST Basic.
- Không nghĩ scope Write tự bao gồm scope Read; không dùng token không scopes cho Git/REST.
- Không bỏ token vào Git remote URL, mã nguồn, `.env` được commit, README, pull request, screenshot hoặc log CI/CD.
- Không trao token cá nhân cho thành viên khác hoặc dùng chung một token có quyền rộng cho mọi job và runner.
- Không dùng API token của Bitbucket Cloud để đăng nhập web hay dùng quy trình Cloud cho Bitbucket Data Center.
- Không giữ app password cũ trong cấu hình tự động: app passwords Bitbucket Cloud đã bị vô hiệu hóa từ ngày 9/6/2026.
- Không coi token mạnh là lý do bỏ branch restrictions, PR approval, merge checks, kiểm thử và nguyên tắc quyền tối thiểu.

## 11. Tự kiểm tra

**Câu 1.** Bạn dùng API token trong `git clone https://...`. Bạn nhập email Atlassian hay Bitbucket username ở trường username?  
**Đáp án:** Bitbucket username (phân biệt hoa/thường) hoặc username tĩnh `x-bitbucket-api-token-auth`, rồi dùng API token ở trường password.

**Câu 2.** Bạn gọi `GET /2.0/repositories/{workspace}/{repo}/commits` bằng HTTP Basic. Trường username là gì?  
**Đáp án:** Email tài khoản Atlassian sở hữu API token; password là token. Không dùng Bitbucket username hay tên token.

**Câu 3.** Một token chỉ có `write:repository:bitbucket` có đủ để `git clone` và `git push` không?  
**Đáp án:** Không. Git clone cần scope `read:repository:bitbucket`; clone và push cần **cả Read và Write**. Tài khoản còn cần quyền trên repository/branch.

**Câu 4.** Trường hợp REST API nào có thể dùng token mà không gửi email Atlassian trong header?  
**Đáp án:** Bearer auth với header `Authorization: Bearer <API_TOKEN>`. Phải dùng HTTPS và không làm lộ header.

**Câu 5.** Có thể tái sử dụng app password Bitbucket Cloud cũ cho job CI vào tháng 12/2026 không?  
**Đáp án:** Không. App passwords của Bitbucket Cloud đã bị vô hiệu hóa ngày 9/6/2026; cần API token có scopes hoặc phương thức được hỗ trợ khác.

**Câu 6.** Tại sao token có đủ scope Write vẫn không push được lên `main`?  
**Đáp án:** Bitbucket còn xét quyền tài khoản và branch restrictions. Nhóm có thể yêu cầu push vào feature branch rồi mở PR và đạt merge checks.

**Câu 7.** Token đã bị sao chép vào URL remote và xuất hiện trong log CI. Chỉ xóa URL trong tài liệu có đủ không?  
**Đáp án:** Không. Cần coi token đã lộ, thu hồi/rotate token, cập nhật nơi dùng, kiểm tra quyền và xử lý log/credential đã chứa bí mật theo quy trình ứng phó sự cố.

## 12. Tổng kết

**Git qua HTTPS:** Bitbucket username hoặc `x-bitbucket-api-token-auth` + API token nhập ở password prompt. **REST Basic:** Atlassian email + API token. **REST Bearer:** token trong header, không cần email. Cả ba đều phải dùng **scopes và quyền tài nguyên phù hợp**, truyền qua HTTPS và bảo vệ token trong suốt vòng đời. Trong tổ chức sử dụng Bitbucket để phối hợp Git, PR, code review, merge checks và Pipelines, token chỉ là cơ chế xác thực: quyền và quy trình kiểm soát thay đổi vẫn được áp dụng độc lập.

### Tài liệu tham khảo chính thức

- [Atlassian — Using API tokens (Bitbucket Cloud)](https://support.atlassian.com/bitbucket-cloud/docs/using-api-tokens/): username cho Git HTTPS, email cho REST Basic, hỗ trợ Bearer.
- [Atlassian — Create an API token](https://support.atlassian.com/bitbucket-cloud/docs/create-an-api-token/): cách tạo token với scopes.
- [Atlassian — API token permissions](https://support.atlassian.com/bitbucket-cloud/docs/api-token-permissions/): danh sách scopes và tính độc lập giữa quyền Read/Write/Admin.
- [Atlassian — Manage API tokens for your Atlassian account](https://support.atlassian.com/atlassian-account/docs/manage-api-tokens-for-your-atlassian-account/): hạn dùng, quản lý và thu hồi token.
- [Atlassian — Bitbucket Cloud REST API: Commits](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-commits/): endpoint GET danh sách commits và phạm vi quyền.
- [Atlassian — Revoke an app password](https://support.atlassian.com/bitbucket-cloud/docs/revoke-an-app-password/): lịch ngừng app passwords ngày 9/9/2025 và 9/6/2026.
- [Atlassian — Using access tokens for a repository](https://support.atlassian.com/bitbucket-cloud/docs/using-access-tokens/): phân biệt repository access token và API token cá nhân.

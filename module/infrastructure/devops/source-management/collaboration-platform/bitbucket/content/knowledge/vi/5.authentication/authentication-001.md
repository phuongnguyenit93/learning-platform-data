# Phân biệt đăng nhập trình duyệt, Git qua SSH và Git qua HTTPS trong Bitbucket Cloud

Khi làm việc với **Bitbucket Cloud**, bạn có thể truy cập cùng một repository bằng **trình duyệt web** hoặc bằng lệnh Git như `clone`, `fetch`, `pull` và `push`. Ba cách thường gặp là **đăng nhập trình duyệt bằng tài khoản Atlassian**, **Git qua SSH bằng khóa SSH**, và **Git qua HTTPS bằng thông tin xác thực do Git Credential Manager hoặc API token cung cấp**. Cả ba đều có thể đại diện cho cùng một người, nhưng **không dùng chung một cơ chế xác thực**.

Bài thuộc chương **Xác thực** của mô-đun **COLLABORATION_BITBUCKET**. Hiểu rõ cách xác thực là nền tảng để cộng tác trong workspace/repository, làm việc với branch, pull request và code review, thiết lập merge checks, Bitbucket Pipelines, webhook, runner và quản lý quyền truy cập trong quy trình phát triển/phát hành nhóm.

> **Phạm vi:** Bài học mô tả **Bitbucket Cloud** và quy trình thực hành trên Git CLI. Bitbucket Data Center có cấu hình đăng nhập và cơ chế token riêng. Tên mục trên giao diện Cloud có thể thay đổi theo bản cập nhật; hãy đối chiếu tài liệu Atlassian khi thao tác thực tế.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích vì sao đăng nhập thành công tại `bitbucket.org` không tự bảo đảm `git push` thành công.
- Phân biệt **session trình duyệt**, **cặp khóa SSH** và **credential dùng cho HTTPS**.
- Nhận diện URL clone SSH và HTTPS; chọn đúng giao thức theo môi trường và nhu cầu.
- Tạo, đăng ký, kiểm tra khóa SSH cá nhân; hoặc dùng Git Credential Manager/API token để truy cập Git qua HTTPS.
- Phân biệt lỗi **xác thực** (bạn là ai) và lỗi **phân quyền** (bạn được làm gì).
- Kiểm tra và xử lý một số lỗi thường gặp mà không tiết lộ token hoặc khóa riêng.

## 2. Bản chất của ba cơ chế

### Xác thực khác phân quyền

- **Xác thực (authentication):** Bitbucket hoặc dịch vụ liên quan xác nhận bạn đang sử dụng đúng danh tính/credential.
- **Phân quyền (authorization):** Sau khi biết bạn là ai, Bitbucket xác định bạn có được đọc repository, push lên branch hoặc merge pull request hay không.

Ví dụ: An dùng SSH key hợp lệ, hệ thống nhận ra tài khoản An; nhưng An vẫn **không** thể clone một repository private mà An chưa được cấp quyền đọc. Tương tự, một developer có quyền Write có thể bị **branch restrictions** và **merge checks** chặn thao tác ghi trực tiếp hoặc merge vào nhánh chính.

### Sơ đồ luồng truy cập

```mermaid
flowchart TD
    U["Người dùng / máy phát triển"] --> B["Trình duyệt: bitbucket.org"]
    U --> S["Git remote SSH"]
    U --> H["Git remote HTTPS"]
    B --> A["Đăng nhập Atlassian, SSO/MFA nếu áp dụng"]
    S --> K["Máy giữ private key; Bitbucket kiểm tra public key"]
    H --> C["Git Credential Manager hoặc API token"]
    A --> P["Danh tính phiên web"]
    K --> P2["Danh tính Git/SSH"]
    C --> P3["Danh tính Git/HTTPS"]
    P --> Q["Kiểm tra quyền workspace / project / repository"]
    P2 --> Q
    P3 --> Q
    Q --> R["Xem mã / clone / push / mở PR theo quyền hiệu lực"]
```

**Điểm then chốt:** Đăng nhập web tạo phiên làm việc cho trình duyệt. Git CLI kết nối tới remote bằng **SSH hoặc HTTPS** tùy URL và cấu hình credential của Git. Việc cùng dùng một tài khoản Atlassian không khiến các phiên kết nối này tự động dùng chung cookie hay khóa.

### Bảng so sánh nhanh

| Tiêu chí | Trình duyệt web | Git qua SSH | Git qua HTTPS |
| --- | --- | --- | --- |
| Việc thường làm | Mở giao diện Bitbucket, xem repository, quản lý quyền, review PR, Pipelines. | Clone/fetch/pull/push từ Git CLI hoặc ứng dụng Git. | Clone/fetch/pull/push từ Git CLI hoặc ứng dụng Git. |
| Điểm truy cập | `https://bitbucket.org` | Remote `git@bitbucket.org:workspace/repo.git` | Remote `https://bitbucket.org/workspace/repo.git` |
| Bằng chứng danh tính | Đăng nhập tài khoản Atlassian; có thể qua SSO, MFA. | Chứng minh sở hữu **private SSH key** khớp public key đã đăng ký. | Git Credential Manager (luồng ủy quyền/đăng nhập) hoặc **API token có scopes**. |
| Lưu trạng thái ở đâu? | Cookie/session của trình duyệt và hệ thống đăng nhập. | Private key, tùy chọn SSH agent giữ khóa đã mở. | Credential manager hoặc nơi lưu credential/token an toàn. |
| Mã hóa khi truyền | HTTPS/TLS. | Kênh SSH. | HTTPS/TLS. |
| Cần mật khẩu Atlassian nhập trực tiếp vào Git? | Không áp dụng. | Không. | Không; khi Git hỏi “password” để dùng API token thì **nhập token**, không nhập mật khẩu Atlassian. |
| Hạn chế thường gặp | SSO/MFA, phiên hết hạn. | Key không khớp, agent chưa nạp key, cổng SSH bị chặn. | Token sai/hết hạn/thiếu scope, credential cache sai, proxy/TLS. |

**Public repository:** Có trường hợp Git qua HTTPS cho phép clone/đọc mà không cần xác thực. Điều đó **không** cho phép người bất kỳ push vào repository gốc; các thao tác ghi vẫn cần danh tính và quyền phù hợp.

## 3. Cách 1 — Đăng nhập Bitbucket qua trình duyệt

### Quy trình

1. Mở **[https://bitbucket.org](https://bitbucket.org/)**.
2. Đăng nhập bằng tài khoản **Atlassian**: email/mật khẩu hoặc nhà cung cấp danh tính được hỗ trợ (chẳng hạn SSO/Google/Microsoft tùy tài khoản và chính sách tổ chức).
3. Hoàn tất xác minh nhiều yếu tố (**MFA/2SV**) nếu hệ thống yêu cầu.
4. Chọn workspace → project → repository để thao tác trên giao diện.
5. Kiểm tra quyền thực tế: có thể xem Source, tạo pull request, phê duyệt review hoặc quản trị theo vai trò được cấp.

Trình duyệt giữ phiên đăng nhập qua cookie và các cơ chế phiên web. Khi phiên hết hạn hoặc chính sách yêu cầu xác thực lại, bạn có thể cần đăng nhập lần nữa.

### Phạm vi của đăng nhập web

- **Làm được:** xem giao diện, tìm repository, đọc pull request, bình luận review, cài đặt quyền/cấu hình trong phạm vi được cấp.
- **Không suy ra:** lệnh `git clone` bằng SSH trên máy đã có khóa đúng; `git push` HTTPS đã có API token; hoặc nhánh chính cho phép push trực tiếp.
- **Ngoại lệ cần hiểu đúng:** Git Credential Manager có thể mở **một cửa sổ trình duyệt** để bạn đăng nhập/ủy quyền Git qua HTTPS. Khi đó, thành phần quản lý credential nhận quyền truy cập theo luồng của nó; **không phải Git tự lấy cookie từ phiên Bitbucket đang mở**.

**Ví dụ thực tế:** Bình xem được repository private trên trình duyệt nhưng `git clone git@bitbucket.org:...` báo `Permission denied (publickey)`. Đây thường là vấn đề thiết lập **SSH key trên máy**, không phải bằng chứng rằng quyền web bị mất.

## 4. Cách 2 — Git qua SSH

SSH dùng một **cặp khóa** được tạo ở máy của bạn:

- **Private key:** giữ bí mật tại thiết bị; dùng để chứng minh quyền sở hữu khóa khi kết nối. Có thể đặt thêm passphrase để bảo vệ khóa.
- **Public key (`.pub`):** được phép đăng ký trong phần **SSH keys** của tài khoản Bitbucket; không dùng để đăng nhập thay bạn nếu chỉ sở hữu phần công khai.

Khi dùng URL SSH, Git gọi SSH client kết nối đến máy chủ Bitbucket. Server xác minh rằng client sở hữu khóa riêng tương ứng với khóa công khai đã đăng ký. Sau đó Bitbucket vẫn kiểm tra quyền với repository.

### 4.1. Tạo và đăng ký SSH key cá nhân

Các lệnh sau minh họa trong **Git Bash (Windows), Linux hoặc macOS**, khi máy đã cài Git/OpenSSH:

```bash
# Kiểm tra OpenSSH
ssh -V

# Tạo cặp khóa Ed25519. Chọn passphrase mạnh khi được hỏi.
ssh-keygen -t ed25519 -C "bitbucket-work-laptop"
```

Nếu sử dụng vị trí mặc định, lệnh thường tạo:

```text
~/.ssh/id_ed25519       # private key: KHÔNG chia sẻ
~/.ssh/id_ed25519.pub   # public key: đăng ký vào Bitbucket
```

Trong trường hợp đã có khóa tại đường dẫn mặc định, **không ghi đè**. Đặt tên tệp mới, ví dụ `~/.ssh/id_ed25519_bitbucket`, rồi dùng đúng đường dẫn đó ở các lệnh sau.

Khởi động SSH agent nếu cần và nạp **private key**:

```bash
# Ví dụ trong Git Bash/macOS/Linux khi ssh-agent chưa chạy
eval "$(ssh-agent -s)"
ssh-add ~/.ssh/id_ed25519
```

Trên Windows sử dụng OpenSSH tích hợp hệ điều hành, cách bật dịch vụ **ssh-agent** khác với Git Bash; tham khảo hướng dẫn chính thức đúng loại SSH client đang dùng.

Đăng ký **public key**:

1. Mở Bitbucket trên trình duyệt và đi đến **Personal Bitbucket settings → SSH keys** (thường trong mục Security).
2. Chọn **Add key**, nhập nhãn mô tả thiết bị.
3. Mở tệp `~/.ssh/id_ed25519.pub`, sao chép **toàn bộ nội dung public key** vào form.
4. Chọn thời hạn hiệu lực nếu giao diện cung cấp và lưu. **Không bao giờ** dán tệp `id_ed25519` không có phần mở rộng `.pub`.

### 4.2. Thử kết nối SSH và clone

```bash
# Kiểm tra SSH key có được Bitbucket nhận diện hay không
ssh -T git@bitbucket.org

# Ví dụ clone (URL minh họa)
git clone git@bitbucket.org:acme-engineering/portal-api.git
```

Nếu xác thực thành công, bạn thường thấy thông báo rằng đã **authenticated via ssh key** và **shell access is disabled**. Điều này là **bình thường**: Bitbucket hỗ trợ Git qua SSH chứ không mở shell tương tác trên máy chủ.

Một số tài liệu Atlassian cũng dùng `ssh -T git@ssh.bitbucket.org` để kiểm tra. Khi clone, hãy sao chép **SSH URL chính thức từ nút Clone** của repository.

Lần kết nối SSH đầu tiên có thể yêu cầu xác minh host key. Chỉ chấp nhận sau khi đối chiếu fingerprint của Bitbucket từ nguồn chính thức hoặc bộ phận quản trị hệ thống; đừng bỏ qua cảnh báo host-key mismatch.

### 4.3. Đọc đúng URL và username SSH

```text
git@bitbucket.org:acme-engineering/portal-api.git
│   │             │                └─ repository slug
│   │             └─ workspace ID
│   └─ máy chủ Bitbucket SSH
└─ tài khoản kỹ thuật dùng trong giao thức SSH
```

Trong URL SSH, **`git` không phải username Atlassian của An hay Bình**. Người dùng thực tế được nhận diện qua **khóa SSH đã đăng ký**. Vì vậy đổi `git@` thành tên tài khoản cá nhân không phải cách khắc phục lỗi SSH.

### 4.4. Phân biệt khóa SSH cá nhân và access key

**Personal SSH key** liên kết với tài khoản người dùng và phù hợp cho thao tác Git thường ngày. **Repository/Project access key** là một loại khóa riêng dành cho ứng dụng hay máy build cần **đọc/clone** repository theo phạm vi được cấp; loại access key này có thể chỉ hỗ trợ **read-only**. Nếu runner cần push hoặc tạo tag, cần cơ chế credential khác được cấp quyền phù hợp.

Không đưa private SSH key cá nhân của lập trình viên vào nhiều runner hoặc container dùng chung. Với quy trình CI/CD, ưu tiên cơ chế tích hợp sẵn của Bitbucket Pipelines và credential dịch vụ có phạm vi tối thiểu.

## 5. Cách 3 — Git qua HTTPS

Khi remote URL bắt đầu bằng `https://`, Git truyền dữ liệu qua **HTTPS/TLS**. Phần xác thực Git qua HTTPS được xử lý bởi ứng dụng Git và credential helper; trình duyệt đăng nhập Bitbucket không tự cấp quyền cho Git CLI.

### 5.1. Phương án A: Git Credential Manager (GCM)

**Git Credential Manager** quản lý luồng đăng nhập/ủy quyền và lưu credential vào nơi lưu trữ được hệ điều hành hỗ trợ. Trên nhiều bản cài **Git for Windows**, GCM được tích hợp sẵn.

1. Trong repository, chọn **Clone → HTTPS** và sao chép URL.
2. Chạy lệnh ví dụ:

```bash
git clone https://bitbucket.org/acme-engineering/portal-api.git
```

3. Nếu GCM được cấu hình, nó có thể mở cửa sổ trình duyệt để đăng nhập Bitbucket và chấp thuận ủy quyền Git.
4. Hoàn tất đăng nhập, quay lại terminal; credential helper hỗ trợ các lần `fetch`, `pull`, `push` tiếp theo.

Kiểm tra credential helper đang cấu hình:

```bash
git config --show-origin --get credential.helper
```

Nếu lệnh không trả về cấu hình, máy có thể chưa cài/bật helper. Hãy theo hướng dẫn GCM phù hợp với hệ điều hành, không chọn cách lưu credential vào tệp văn bản thuần chỉ để tránh nhập lại.

### 5.2. Phương án B: API token có scopes

Khi không dùng GCM hoặc khi công cụ cần credential rõ ràng, bạn có thể dùng **API token** được tạo trong tài khoản Atlassian. API token **không phải mật khẩu đăng nhập web**, cũng không được dùng để đăng nhập trực tiếp vào `bitbucket.org`.

Trong giao diện tài khoản Atlassian, đến **Account settings → Security → Create and manage API tokens → Create API token with scopes**, chọn **Bitbucket**, đặt tên/mốc hết hạn và cấp các scopes cần thiết. Nhãn giao diện có thể thay đổi, nhưng token cho Git/API **phải có scopes**.

| Tác vụ Git HTTPS | API token scopes tối thiểu thường cần |
| --- | --- |
| Clone/fetch/pull | `read:repository:bitbucket` |
| Clone và push | `read:repository:bitbucket` **và** `write:repository:bitbucket` |

Scopes chỉ giới hạn **khả năng của token**, không tự cấp thêm quyền repository cho tài khoản. Muốn push vào một repository private, người dùng vẫn cần quyền Write và phải tuân theo branch restrictions.

Ví dụ HTTPS bằng **Bitbucket username** (tên đăng nhập Bitbucket, không mặc định là email Atlassian):

```bash
git clone https://BITBUCKET_USERNAME@bitbucket.org/acme-engineering/portal-api.git
```

Khi Git yêu cầu **Password**, nhập **API token** vào dấu nhắc bảo mật. Không dán mật khẩu Atlassian và không in token trong tài liệu, ảnh màn hình hoặc log. Username của Bitbucket dùng cùng API token cho Git có phân biệt chữ hoa/thường; kiểm tra chính xác trong Bitbucket Account settings.

Ngoài username riêng, Atlassian cũng hỗ trợ username cố định `x-bitbucket-api-token-auth` trong URL HTTPS, chẳng hạn:

```bash
git clone https://x-bitbucket-api-token-auth@bitbucket.org/acme-engineering/portal-api.git
```

Lệnh trên **không chứa giá trị token**; nếu cần, Git sẽ hỏi token ở bước xác thực. Chỉ sao chép token từ trang tạo token vào nơi lưu trữ bí mật phù hợp; token thường chỉ hiển thị **một lần**.

**Không** dùng URL dạng `https://username:TOKEN@bitbucket.org/...` trên máy cá nhân: token có thể xuất hiện trong `git remote -v`, `.git/config`, lịch sử shell, log hoặc công cụ giám sát. Với CI/CD, sử dụng kho secret của hệ thống và cách cấp credential được tài liệu bảo mật khuyến nghị.

### 5.3. Thay đổi lịch sử hỗ trợ app password trong Bitbucket Cloud

Một số hướng dẫn cũ dùng **app password** cho Git HTTPS. Theo thông báo Atlassian, Bitbucket Cloud **ngừng tạo mới app password từ 09/09/2025** và **vô hiệu hóa app password cũ từ 09/06/2026**. Tại thời điểm bài học này, hãy dùng **API token có scopes** hoặc **GCM**; nếu công cụ cũ không kết nối được, kiểm tra xem nó còn lưu app password hay không.

Đừng nhầm **API token của Atlassian/Bitbucket** với **repository/project/workspace access token**: các loại token có phạm vi và cách dùng riêng. Với tích hợp tự động, hãy chọn đúng loại credential được hỗ trợ và cấp phạm vi thấp nhất đáp ứng công việc.

## 6. SSH và HTTPS dùng cho cùng repository như thế nào?

Hai remote dưới đây đều trỏ đến **cùng một repository giả định**, nhưng dùng hai phương thức xác thực khác nhau:

```text
SSH:   git@bitbucket.org:acme-engineering/portal-api.git
HTTPS: https://bitbucket.org/acme-engineering/portal-api.git
```

Kiểm tra remote hiện tại trong thư mục Git local:

```bash
git remote -v
git remote get-url origin
```

Nếu đã xác nhận chính xác repository đích, bạn có thể đổi remote từ HTTPS sang SSH:

```bash
git remote set-url origin git@bitbucket.org:acme-engineering/portal-api.git
git remote -v
```

Hoặc từ SSH sang HTTPS:

```bash
git remote set-url origin https://bitbucket.org/acme-engineering/portal-api.git
git remote -v
```

`git remote set-url` **chỉ thay địa chỉ kết nối** trong cấu hình Git local. Nó không đổi mã nguồn, commit, branch, quyền trên Bitbucket hoặc tự chuyển đổi credential. Sau khi đổi, phải chuẩn bị xác thực tương ứng với giao thức mới.

### Khi nào chọn cách nào?

| Tình huống | Cách thường phù hợp | Lý do |
| --- | --- | --- |
| Chỉ cần thao tác trên web, đọc và review PR | Đăng nhập trình duyệt | Không cần thiết lập Git local. |
| Developer làm việc Git hằng ngày trên thiết bị cá nhân tin cậy | SSH cá nhân **hoặc** HTTPS + GCM | Cả hai hỗ trợ Git an toàn nếu quản trị credential đúng cách. |
| Máy doanh nghiệp chặn kết nối SSH thông thường | HTTPS + GCM/API token, theo chính sách công ty | HTTPS thường dễ đi qua proxy/tường lửa hơn; SSH có thể có phương án cấu hình mạng khác. |
| Công cụ tự động chỉ cần đọc Git từ một repo | Repository access key read-only hoặc credential dịch vụ phù hợp | Hạn chế quyền theo mục đích và giảm phụ thuộc vào tài khoản cá nhân. |
| CI/CD cần push tag/commit | Token hoặc credential dịch vụ có quyền ghi, quản lý trong secret store | Read-only key sẽ không đủ quyền push. |
| Laptop bị mất hoặc nhân viên nghỉ việc | Thu hồi SSH key/token liên quan, xem lại quyền | Thu hồi credential nhanh và không chia sẻ lại credential cũ. |

## 7. Những hiểu nhầm thường gặp

**Nhầm 1 — “Tôi đã đăng nhập web nên Git SSH sẽ hoạt động.”**  
Sai. Git SSH cần SSH key phù hợp trên thiết bị và public key được đăng ký vào tài khoản hoặc phạm vi truy cập thích hợp.

**Nhầm 2 — “SSH đã xác thực thành công nên tôi có quyền push mọi repository.”**  
Sai. SSH xác thực danh tính; quyền Git còn phụ thuộc repository và branch.

**Nhầm 3 — “HTTPS nghĩa là dùng mật khẩu tài khoản Atlassian.”**  
Sai trong quy trình Git Cloud hiện hành: Git HTTPS dùng cơ chế GCM/ủy quyền hoặc API token với scopes phù hợp.

**Nhầm 4 — “Git qua SSH và HTTPS có hai lịch sử commit khác nhau.”**  
Sai. Giao thức chỉ là đường kết nối đến cùng repository; dữ liệu Git và pull request vẫn thuộc repository đó.

**Nhầm 5 — “Có thể đăng ký private SSH key lên Bitbucket vì tên cũng có chữ key.”**  
Rất nguy hiểm. Chỉ đăng ký **public key** (`.pub`). Private key phải giữ riêng và nên được bảo vệ bằng passphrase.

**Nhầm 6 — “Mã Git có tên/email commit giống tài khoản là đã xác thực.”**  
Sai. `git config user.name` và `git config user.email` chỉ đặt **metadata tác giả commit**, không thay thế SSH key, HTTPS credential hay quyền repository.

## 8. Chẩn đoán lỗi theo từng lớp

Trước khi thay token/SSH key, xác định Git đang dùng URL gì:

```bash
git remote -v
# Kiểm tra quyền đọc remote mà không thay đổi mã local:
git ls-remote origin
```

Nếu remote bắt đầu bằng `git@...` thì kiểm tra **SSH**; nếu bắt đầu bằng `https://...` thì kiểm tra **HTTPS credential**.

| Triệu chứng | Nguyên nhân thường gặp | Cách kiểm tra an toàn |
| --- | --- | --- |
| Đăng nhập web thành công, `git clone` SSH báo `Permission denied (publickey)` | Máy chưa có key, agent chưa nạp key, key không khớp/đăng ký sai tài khoản. | `ssh -T git@bitbucket.org`, xem public key tại Account settings; xác minh agent và đường dẫn key. |
| `ssh -T` báo đã xác thực nhưng Git không clone được repo private | Đăng nhập được nhưng tài khoản/key không có quyền repo, hoặc URL sai. | Kiểm tra workspace/repository slug và quyền Read tại Bitbucket. |
| `ssh -T` kết nối bị timeout | Cổng SSH hoặc mạng/proxy bị chặn. | Kiểm tra chính sách mạng; cân nhắc dùng HTTPS được tổ chức hỗ trợ. |
| SSH cảnh báo `REMOTE HOST IDENTIFICATION HAS CHANGED` | Host key khác giá trị máy đã ghi; có thể do thay đổi hợp lệ hoặc sự cố an ninh. | Ngừng kết nối, xác minh fingerprint từ Atlassian/đội IT; không vô hiệu hóa kiểm tra host key. |
| HTTPS trả `401` hoặc liên tục hỏi username/password | Token sai/hết hạn, username sai chữ hoa/thường, cache credential cũ. | Kiểm tra Bitbucket username; tạo/đổi token, cập nhật credential helper an toàn. |
| HTTPS `403` hoặc “access denied” | Scope token thiếu, người dùng không có quyền repo, chính sách hạn chế. | Kiểm tra scope Read/Write và quyền thực tế; không cấp Admin chỉ để sửa nhanh lỗi. |
| `git push` bị chặn ở nhánh chính dù `git fetch` được | Read có thể đủ cho fetch nhưng Write/branch restrictions/merge checks chặn push. | Kiểm tra Write, đẩy lên feature branch và tạo PR theo quy trình nhóm. |
| GCM mở trình duyệt nhưng quá trình xác thực không hoàn tất | Sai tài khoản đăng nhập, hết phiên ủy quyền hoặc thiết lập GCM/proxy. | Kiểm tra credential helper, tài khoản đang chọn và hướng dẫn GCM cho hệ điều hành. |

### Chuỗi kiểm tra thực tế khi không push được

1. **Đúng remote chưa?** `git remote -v` và địa chỉ repo trên Bitbucket.
2. **Xác thực qua kênh nào?** SSH key hay HTTPS credential/GCM?
3. **Credential còn hợp lệ không?** SSH key còn đăng ký, API token còn hạn và có scopes tối thiểu?
4. **Tài khoản/khóa đã có quyền không?** Repo private cần Read để clone, Write để push.
5. **Nhánh có hạn chế không?** Nếu bị cấm push vào nhánh chính, tạo feature branch và pull request.

Không thử bằng cách dán token vào lệnh có URL chứa bí mật hoặc bỏ qua kiểm tra SSH host key.

## 9. An toàn thông tin khi dùng Bitbucket cho nhóm

1. **Không chia sẻ private key hoặc API token.** Người dùng dùng tài khoản và credential riêng; máy tự động dùng credential dịch vụ có phạm vi phù hợp.
2. **Bảo vệ SSH key:** dùng passphrase khi khả thi, đặt tệp private key ở nơi được bảo vệ, đăng ký đúng public key, thu hồi khóa của thiết bị thất lạc.
3. **Giới hạn token:** tạo riêng theo mục đích, scopes thấp nhất, có thời hạn và kế hoạch thay định kỳ; xoay vòng hoặc thu hồi ngay khi nghi lộ.
4. **Dùng MFA/SSO** cho tài khoản web theo chính sách tổ chức. MFA hỗ trợ bảo vệ đăng nhập Atlassian nhưng không làm cho credential Git bị đánh cắp trở nên an toàn.
5. **Lưu credential an toàn:** sử dụng GCM hoặc kho secret của hệ thống CI/CD; tránh lưu token dạng plaintext trong `.git/config`, script, Git history, log hoặc biến môi trường in ra console.
6. **Kiểm tra quyền độc lập với xác thực:** repository private, quyền Read/Write/Admin, branch restrictions, reviewer và merge checks cùng quyết định thay đổi nào được chấp nhận.
7. **Không đánh đồng webhook, runner và Git credential:** webhook dùng cơ chế xác minh thông điệp theo cấu hình riêng; runner/Pipelines cần quyền đúng với tài nguyên chúng truy cập.

### Mất thiết bị hoặc nghi lộ khóa/token: xử lý gì?

Thông báo người quản trị, **thu hồi khóa SSH hoặc token bị ảnh hưởng**, kiểm tra các phiên truy cập và quyền liên quan, tạo credential thay thế. Nếu secret đã từng được commit, cần thu hồi secret gốc và xử lý lịch sử/đánh giá mức độ lộ theo quy trình bảo mật; chỉ xóa file khỏi commit mới nhất là chưa đủ.

## 10. Bài thực hành và câu hỏi tự kiểm tra

**Bối cảnh:** Bạn có quyền Read/Write trên repository private `acme-engineering/portal-api`; dữ liệu ví dụ chỉ là giả định. Không cần truy cập bất kỳ repository nào ngoài phạm vi được giao.

### Phần A — Nhận diện ba luồng xác thực

1. Mở Bitbucket bằng trình duyệt, xác định tài khoản đang đăng nhập và xem repository được cấp quyền.
2. Trên máy đã cài Git, mở repository local hợp lệ và chạy `git remote -v`. Ghi lại remote là **SSH** hay **HTTPS**.
3. Nếu dùng SSH, kiểm tra công khai bằng `ssh -T git@bitbucket.org` và xác minh public key trong tài khoản; không in hoặc gửi private key.
4. Nếu dùng HTTPS, kiểm tra `git config --show-origin --get credential.helper`; xác định đang dùng GCM hay API token mà không hiển thị giá trị token.
5. Giải thích tại sao quyền Read/Write trên Bitbucket là điều kiện **thêm** sau khi credential được xác thực.

### Phần B — Tình huống xử lý lỗi

| Tình huống | Bạn cần trả lời |
| --- | --- |
| An đăng nhập web được nhưng `git push` SSH báo `Permission denied (publickey)`. | Cần kiểm tra phần nào trước? |
| Bình clone HTTPS bằng token được, nhưng không thể push. | Thiếu scope/quyền nào hoặc có hạn chế gì? |
| Chi dùng `git@bitbucket.org:workspace/repo.git` và hỏi mật khẩu Atlassian. | Git có nên hỏi mật khẩu tài khoản theo SSH không? |
| Minh đổi `origin` từ SSH sang HTTPS. | Thay URL có tự cấp credential HTTPS hoặc sửa commit không? |
| Dự án dùng app password được ghi trong hướng dẫn năm 2024. | Năm 2026 cần cập nhật sang cơ chế nào? |

**Đáp án gợi ý:** (1) SSH key, agent, public key đã đăng ký và đúng tài khoản; (2) `write:repository:bitbucket`, quyền Write hoặc branch restrictions; (3) không, kiểm tra SSH key/passphrase; (4) không, chỉ đổi giao thức kết nối; (5) API token có scopes hoặc Git Credential Manager.

## 11. Tài liệu chính thức để đối chiếu

- [Atlassian — Log into or connect to Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/log-into-or-connect-to-bitbucket-cloud/): phân biệt đăng nhập web, SSH và các loại token.
- [Atlassian — Clone a Git repository](https://support.atlassian.com/bitbucket-cloud/docs/clone-a-git-repository/): chọn SSH/HTTPS và luồng Git Credential Manager.
- [Atlassian — Set up personal SSH keys on Windows](https://support.atlassian.com/bitbucket-cloud/docs/set-up-personal-ssh-keys-on-windows/): tạo, đăng ký, kiểm tra SSH keys.
- [Atlassian — Configure SSH and two-step verification](https://support.atlassian.com/bitbucket-cloud/docs/configure-ssh-and-two-step-verification/): URL SSH và kiểm tra host keys.
- [Atlassian — Create an API token](https://support.atlassian.com/bitbucket-cloud/docs/create-an-api-token): tạo token Bitbucket có scopes.
- [Atlassian — Using API tokens](https://support.atlassian.com/bitbucket-cloud/docs/using-api-tokens/): username và phạm vi `read:repository:bitbucket`, `write:repository:bitbucket` cho Git HTTPS.
- [Atlassian — Revoke an App password](https://support.atlassian.com/bitbucket-cloud/docs/revoke-an-app-password/): mốc ngừng sử dụng app password cũ.

## Kết luận

**Đăng nhập trình duyệt** tạo phiên để bạn dùng giao diện Bitbucket Cloud; **Git qua SSH** chứng minh danh tính bằng private SSH key tương ứng public key đã đăng ký; **Git qua HTTPS** dùng Git Credential Manager hoặc API token có scopes phù hợp. Các phương thức này có thể cùng truy cập một repository nhưng có cách thiết lập, lưu trữ và thu hồi credential khác nhau. Khi kết nối thành công, **quyền repository và các quy tắc branch/merge vẫn quyết định thao tác nào được phép**, từ clone mã đến push, pull request và phát hành theo nhóm.

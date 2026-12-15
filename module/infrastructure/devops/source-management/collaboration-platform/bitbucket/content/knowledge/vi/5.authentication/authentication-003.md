# Xác minh SSH host key và kiểm tra kết nối an toàn

Trong Bitbucket, lập trình viên thường dùng SSH để clone, fetch và push Git repository. Khi chạy `git clone git@bitbucket.org:<workspace>/<repository>.git`, máy tính cần giải quyết **hai câu hỏi bảo mật khác nhau**: *Máy chủ SSH trước mặt có đúng là máy chủ Bitbucket mà mình định kết nối không?* và *Người dùng có được phép truy cập repository không?* Câu hỏi thứ nhất được giải quyết bằng **SSH host key** và việc xác minh fingerprint; câu hỏi thứ hai liên quan đến **SSH key của người dùng**, tài khoản Bitbucket và quyền repository.

Bài học thuộc chương **Xác thực** của mô-đun **`COLLABORATION_BITBUCKET`**. Sau khi học, bạn có thể kiểm tra danh tính máy chủ trước khi tin cậy, hiểu tệp `known_hosts`, thử kết nối SSH an toàn, xử lý cảnh báo thay đổi host key và phân biệt lỗi mạng, xác thực với lỗi phân quyền. Những thao tác này là nền tảng để cộng tác trên workspace, repository, branch và pull request cũng như vận hành Pipelines và runner mà không bỏ qua cảnh báo bảo mật.

> **Phạm vi:** Ví dụ sử dụng **Bitbucket Cloud**, máy chủ SSH `bitbucket.org` và tài khoản SSH `git`. Với Bitbucket Data Center hoặc máy chủ Git nội bộ, thay `bitbucket.org` bằng **hostname thực tế** và lấy fingerprint từ quản trị viên hoặc tài liệu nội bộ đáng tin cậy. Fingerprint, chính sách khóa và khả năng kết nối có thể thay đổi theo thời gian, vì vậy bài này không cố định một fingerprint làm giá trị đúng vĩnh viễn.

## 1. SSH bảo vệ kết nối Git bằng cách nào?

Khi một SSH client kết nối đến máy chủ Git, giao thức tiến hành trao đổi khóa, xác thực danh tính máy chủ rồi mới chuyển sang xác thực người dùng và thiết lập phiên làm việc bảo mật. Nếu xác thực máy chủ không đáng tin cậy, một máy chủ giả mạo có thể chen vào giữa và khiến người dùng gửi dữ liệu hoặc thao tác Git đến sai điểm đích.

| Khái niệm | Thuộc về ai? | Công dụng | Vị trí hoặc biểu hiện thường thấy |
| --- | --- | --- | --- |
| **SSH host public key** | Máy chủ SSH của Bitbucket. | Giúp client xác minh danh tính máy chủ khi kết nối. | Khóa máy chủ công bố qua nguồn tin cậy; bản ghi trong `known_hosts`. |
| **SSH host private key** | Máy chủ SSH. | Chứng minh máy chủ sở hữu khóa công khai tương ứng. | Được bảo vệ phía máy chủ; **không** được yêu cầu máy chủ chia sẻ. |
| **Host key fingerprint** | Giá trị tóm tắt của host public key. | Giúp con người đối chiếu khóa xuất hiện trên client với khóa do bên đáng tin cậy công bố. | Dạng `SHA256:...`, gắn với thuật toán khóa như ED25519/RSA/ECDSA. |
| **SSH user private key** | Máy người dùng hoặc định danh của runner. | Xác thực người dùng/tác vụ với Git server. | Ví dụ `~/.ssh/id_ed25519`; cần giữ bí mật. |
| **SSH user public key** | Cặp với khóa riêng của người dùng. | Được đăng ký với tài khoản, access key hoặc cơ chế tương ứng để cho phép kết nối. | Ví dụ `~/.ssh/id_ed25519.pub`. |
| **`known_hosts`** | Máy SSH client. | Lưu host key đã được tin cậy cho hostname và port tương ứng. | `~/.ssh/known_hosts` hoặc đường dẫn tương đương trên Windows. |

**Đừng nhầm host key với SSH key dùng để đăng nhập.** Lệnh `ssh-keygen -lf ~/.ssh/id_ed25519.pub` hiển thị fingerprint **khóa cá nhân của người dùng**; fingerprint đó không chứng minh kết nối đang tới đúng Bitbucket. Để xác minh máy chủ, bạn phải đối chiếu **host public key/fingerprint** của máy chủ SSH.

### 1.1. Rủi ro khi bỏ qua xác minh host key

Giả sử bạn làm việc qua Wi-Fi không tin cậy. Kẻ tấn công khiến tên `bitbucket.org` trỏ sang một máy chủ SSH giả mạo. Nếu client chưa lưu host key, nó có thể hiện thông báo đại ý:

```text
The authenticity of host 'bitbucket.org (...)' can't be established.
ED25519 key fingerprint is SHA256:<fingerprint-duoc-may-chu-dua-ra>.
Are you sure you want to continue connecting (yes/no/[fingerprint])?
```

Đây là **yêu cầu xác nhận danh tính máy chủ**, không phải thủ tục vô hại. Nhấn `yes` khi chưa đối chiếu với nguồn độc lập là mô hình *trust on first use* (TOFU): người dùng tin vào khóa đầu tiên nhìn thấy. TOFU có thể phù hợp với môi trường đã có quy trình kiểm soát, nhưng **không tự bảo vệ** trước giả mạo ngay lần kết nối đầu tiên.

Khi danh tính máy chủ chưa được xác minh, đừng nhập `yes`, đừng nhập mật khẩu/mã bí mật vào thông báo lạ và đừng thực hiện Git operation nhạy cảm. Hãy tra cứu và so sánh fingerprint trước.

## 2. Lấy fingerprint từ nguồn tin cậy

### 2.1. Nguồn dùng để đối chiếu

Với Bitbucket Cloud, tìm tài liệu hỗ trợ chính thức của **Atlassian** về *Bitbucket Cloud SSH host keys / SSH host key fingerprints*. Khi truy cập tài liệu, hãy bảo đảm bạn đang mở tên miền chính thức qua HTTPS hợp lệ và đọc thông tin cập nhật cho đúng máy chủ/điểm kết nối. Nếu tổ chức dùng cấu hình SSH do bộ phận hạ tầng quản lý, có thể đối chiếu với bản ghi host key được phân phối qua kênh quản trị đã xác thực.

Với Bitbucket Data Center, máy chủ SSH có thể dùng hostname và port riêng như `git.example.internal:7999`; fingerprint phải lấy từ **quản trị viên của chính máy chủ đó** qua một kênh đáng tin cậy khác với phiên SSH đang kiểm tra.

Một bản xác minh tốt cần đối chiếu đủ:

1. **Hostname và port:** ví dụ `bitbucket.org:22`; kết nối tới cổng khác hoặc hostname khác có thể dùng host key khác.
2. **Loại khóa:** ví dụ ED25519; không so fingerprint ED25519 được công bố với khóa RSA đang hiển thị.
3. **Toàn bộ fingerprint:** so từng ký tự của giá trị `SHA256:...`, không chỉ vài ký tự đầu/cuối.
4. **Nguồn và thời điểm:** xác nhận bản công bố còn hiệu lực, đặc biệt sau thông báo xoay vòng host key hoặc thay đổi hạ tầng.

**Không có fingerprint cố định được điền sẵn trong bài học:** giá trị chính xác phải được lấy từ nguồn chính thức **tại thời điểm bạn cấu hình**, tránh dùng số liệu đã lỗi thời.

### 2.2. `ssh-keyscan` chỉ thu thập khóa, không xác minh khóa

Lệnh sau có thể thu thập host public key do máy chủ ở địa chỉ mạng hiện tại trả về:

```bash
ssh-keyscan -t ed25519 bitbucket.org
```

Tuy nhiên, **`ssh-keyscan` không tự xác thực danh tính điểm đích**. Trong trường hợp bị tấn công DNS hoặc trung gian, nó cũng có thể thu được khóa của máy chủ giả mạo. Vì vậy:

- Dùng kết quả `ssh-keyscan` làm **khóa ứng viên** để đối chiếu với fingerprint đã lấy độc lập.
- Không tự động ghi kết quả `ssh-keyscan` vào `known_hosts` và coi đó là đủ tin cậy nếu chưa có cơ chế xác minh khác.
- Tránh các đoạn script tải host key từ mạng rồi chấp nhận ngay mà không kiểm tra nguồn gốc.

Với hệ thống CI/CD, có thể phân phối một bản `known_hosts` đã được quản trị viên xác minh và kiểm soát phiên bản; khi host key thay đổi, cập nhật theo quy trình thay vì tắt cơ chế kiểm tra.

## 3. Kiểm tra host key lần đầu trên máy cá nhân

### 3.1. Chuẩn bị SSH client

Kiểm tra máy đã có OpenSSH client:

```bash
ssh -V
```

Trên macOS/Linux, `known_hosts` thường ở `~/.ssh/known_hosts`. Trên Windows với OpenSSH, nó thường ở `%USERPROFILE%\.ssh\known_hosts` (trong PowerShell có thể dùng `$HOME\.ssh\known_hosts`). Máy có thể dùng cấu hình tùy chỉnh, Git Bash, WSL hoặc SSH client khác; hãy kiểm tra **client nào đang được Git sử dụng** để tránh so nhầm tệp của một môi trường khác.

Khi đã có thông tin fingerprint chính thức, mở terminal và chạy:

```bash
ssh -T git@bitbucket.org
```

Nếu đây là lần đầu kết nối từ SSH client đang dùng và `known_hosts` chưa có bản ghi tương ứng, client có thể hiển thị loại khóa và fingerprint rồi hỏi có tin cậy máy chủ không. **Đọc fingerprint hiển thị và so sánh với nguồn đã xác minh** trước khi xác nhận. Nếu khớp hoàn toàn theo hostname, port và thuật toán, có thể gõ `yes` để lưu host key. Nếu khác hoặc không có nguồn đối chiếu, hãy dừng và xác minh lại.

Sau khi host key được lưu, các lần kết nối tiếp theo sẽ so sánh khóa máy chủ với bản ghi đã tin cậy. SSH sẽ cảnh báo khi máy chủ trả về khóa không khớp; cơ chế này giúp phát hiện thay đổi bất ngờ.

### 3.2. Đọc bản ghi trong `known_hosts`

Để xem SSH đã lưu những khóa nào cho Bitbucket:

```bash
ssh-keygen -F bitbucket.org
```

Lệnh hỗ trợ tìm bản ghi theo hostname, kể cả khi tên host trong `known_hosts` đã được băm (*hashed*). Nếu sử dụng cổng không mặc định, cần truy vấn đúng dạng host và port, chẳng hạn:

```bash
ssh-keygen -F '[git.example.internal]:7999'
```

Với nhiều SSH client, tùy chọn `-f` cho phép chỉ định tệp `known_hosts` khác:

```bash
ssh-keygen -F bitbucket.org -f ~/.ssh/known_hosts
```

Trên Windows PowerShell, dùng đường dẫn tương ứng nếu cần:

```powershell
ssh-keygen -F bitbucket.org -f "$HOME\.ssh\known_hosts"
```

Các dòng trong `known_hosts` có thể mang dạng:

```text
bitbucket.org ssh-ed25519 AAAA...<du-lieu-host-public-key>
```

Phần `AAAA...` chỉ là ví dụ định dạng, **không phải host key thật**. Nếu đã có một dòng host public key cần kiểm tra fingerprint, có thể lưu **chỉ dòng khóa cần kiểm tra** vào một tệp văn bản tạm rồi chạy `ssh-keygen -lf <duong-dan-tep-khoa>`; sau khi đối chiếu có thể xóa tệp tạm theo chính sách máy. Khi một host có nhiều thuật toán khóa, hãy kiểm tra đúng dòng tương ứng thuật toán được server sử dụng. Tuyệt đối không dùng fingerprint của private key người dùng để thay cho bước này.

> **Lưu ý:** `known_hosts` chứng minh máy đã lưu một khóa, nhưng bản ghi chỉ đáng tin cậy nếu quá trình thêm khóa ban đầu đã được xác minh. Một khóa xuất hiện sẵn trong tệp không đủ chứng minh nó là khóa đúng khi nguồn gốc tệp chưa rõ.

### 3.3. Bắt buộc dùng host key đã được tin cậy

Sau khi đã lưu và xác minh host key, có thể kiểm tra kết nối với chế độ không chấp nhận host mới hoặc host không khớp:

```bash
ssh -o StrictHostKeyChecking=yes -T git@bitbucket.org
```

`StrictHostKeyChecking=yes` yêu cầu host key phù hợp với dữ liệu tin cậy; nếu chưa có bản ghi hoặc bản ghi không khớp, SSH sẽ từ chối kết nối. Đây là lựa chọn hữu ích trong pipeline hoặc các lần kiểm tra tự động, khi bản ghi host key đã được cung cấp **từ nguồn đáng tin cậy**.

## 4. Kiểm tra cả danh tính máy chủ và quyền Git

Kiểm tra SSH thành công là quá trình **nhiều tầng**. Xem thông báo và nguyên nhân ở đúng tầng sẽ tránh sửa sai chỗ:

```mermaid
flowchart TD
    A["Kết nối đến hostname:port"] --> B{"Có kết nối mạng?"}
    B -->|"Không"| X["Kiểm tra DNS, tường lửa, proxy và port"]
    B -->|"Có"| C{"Host key đúng nguồn tin cậy?"}
    C -->|"Không rõ/khác"| Y["Dừng kết nối, xác minh qua kênh độc lập"]
    C -->|"Khớp"| D{"Xác thực user SSH thành công?"}
    D -->|"Không"| Z["Kiểm tra user key, SSH agent, tài khoản"]
    D -->|"Có"| E{"Repository cho phép thao tác?"}
    E -->|"Không"| K["Kiểm tra URL kho, membership và quyền"]
    E -->|"Có"| F["Có thể thực hiện Git operation phù hợp"]
```

### 4.1. Phép thử kết nối SSH

```bash
ssh -T git@bitbucket.org
```

Với Bitbucket Cloud, kết nối thành công thường có thông báo đã xác thực bằng SSH key và cho biết quyền sử dụng Git; **không cung cấp interactive shell**. Do đó, thông báo về việc không được dùng shell không nhất thiết là lỗi kết nối. Hãy đọc nội dung xác thực và nhật ký thay vì chỉ nhìn mã thoát của lệnh `ssh -T`.

Nếu cần xem chi tiết chuỗi xác thực và host key:

```bash
ssh -vT git@bitbucket.org
```

Chế độ `-v` có thể in ra host key algorithm, fingerprint, danh sách identity được thử, hoặc lý do xác thực thất bại. `-vv` hoặc `-vvv` cung cấp thêm log nếu thật sự cần. Trước khi chia sẻ log với nhóm hỗ trợ, kiểm tra và ẩn tên máy nội bộ, đường dẫn nhạy cảm, định danh tài khoản và dữ liệu có tính riêng tư.

### 4.2. Phép thử với repository cụ thể

Sau khi host key đã được xác minh và SSH authentication đạt, hãy thử một thao tác Git **chỉ đọc** trên repository mà bạn có quyền:

```bash
git ls-remote git@bitbucket.org:<workspace>/<repository>.git HEAD
```

Thay `<workspace>` và `<repository>` bằng định danh thực tế trong Bitbucket. Lệnh `ls-remote` truy vấn tham chiếu từ máy chủ, không clone và không sửa repository. Nếu máy chủ SSH đúng và xác thực thành công nhưng trả về lỗi repository không tồn tại hoặc bạn không có quyền, cần kiểm tra **đường dẫn và quyền truy cập**, không kết luận rằng host key sai.

Để ép Git cũng tuân thủ việc kiểm tra nghiêm ngặt, có thể cấu hình SSH client theo chính sách công ty hoặc đặt biến `GIT_SSH_COMMAND` cho **một lệnh kiểm thử** trên Bash:

```bash
GIT_SSH_COMMAND='ssh -o StrictHostKeyChecking=yes' \
  git ls-remote git@bitbucket.org:<workspace>/<repository>.git HEAD
```

Trên PowerShell, cách đặt biến môi trường khác cú pháp Bash:

```powershell
$env:GIT_SSH_COMMAND = "ssh -o StrictHostKeyChecking=yes"
git ls-remote git@bitbucket.org:<workspace>/<repository>.git HEAD
Remove-Item Env:GIT_SSH_COMMAND
```

Lệnh này **không** tạo niềm tin mới: nếu chưa có host key hợp lệ trong tệp tin cậy, nó sẽ dừng. Đó là hành vi mong muốn trong hệ thống tự động có kiểm soát.

## 5. Xử lý các thông báo lỗi thường gặp

| Thông báo hoặc triệu chứng | Ý nghĩa có thể xảy ra | Hướng xử lý an toàn |
| --- | --- | --- |
| `The authenticity of host ... can't be established` | Chưa có bản ghi host key tin cậy cho đúng host/port. | So fingerprint với nguồn độc lập, chỉ xác nhận khi khớp. |
| `REMOTE HOST IDENTIFICATION HAS CHANGED!` | Host key nhận được khác bản ghi cũ; có thể là thay đổi hợp lệ hoặc nguy cơ giả mạo. | **Dừng kết nối**, kiểm tra hostname/port, thông báo xoay vòng khóa, quản trị viên và fingerprint mới; không xóa bản ghi ngay. |
| `Host key verification failed` | SSH không thể xác minh khóa máy chủ theo chính sách hiện tại. | Kiểm tra `known_hosts`, đường dẫn client, thuật toán và đối chiếu khóa chính thức. |
| `Permission denied (publickey)` | Quá trình xác thực user SSH thất bại **sau** giai đoạn bắt tay máy chủ. | Kiểm tra user key, agent, public key đã đăng ký, tài khoản và cấu hình SSH. |
| `Connection timed out`, `Connection refused` | Lỗi DNS/mạng/tường lửa hoặc dịch vụ/cổng không khả dụng. | Kiểm tra khả năng truy cập đúng hostname/port với nhóm mạng; không tắt host verification. |
| SSH xác thực nhưng `git ls-remote` thất bại | Có thể sai URL hoặc thiếu quyền repository; cũng có thể repository đã chuyển. | Xác minh workspace, slug và quyền trên repository. |
| Chỉ lỗi trên runner/CI | Runner có tệp `known_hosts`, SSH client hoặc identity khác máy cá nhân. | Kiểm tra cấu hình xác thực **trong môi trường runner** và nguồn khóa được cấp. |

### 5.1. Nếu host key thay đổi bất ngờ

Thông báo thay đổi host key là tín hiệu bảo mật quan trọng. **Không** xử lý bằng cách xóa `known_hosts` rồi lập tức chấp nhận khóa mới. Làm theo trình tự:

1. Dừng Git operation và lưu lại hostname, port, loại khóa, fingerprint cũ/mới cùng thời điểm xảy ra cảnh báo; tránh công khai thông tin nhạy cảm.
2. Kiểm tra tên host thực sự đang kết nối; SSH config, proxy, alias hoặc dịch vụ Git nội bộ có thể chuyển đến máy khác với dự kiến.
3. Tra cứu thông báo chính thức về việc Bitbucket/đơn vị quản trị **xoay vòng host key** qua kênh tin cậy; xác nhận fingerprint mới tương ứng đúng server và thuật toán.
4. Nếu không có xác nhận đáng tin cậy, báo cho nhóm quản trị/bảo mật và **giữ nguyên trạng thái từ chối kết nối**.
5. Chỉ sau khi thay đổi đã được xác minh, cập nhật bản ghi cụ thể trong `known_hosts`, kiểm tra lại fingerprint và thử SSH/Git.

Lệnh OpenSSH có thể giúp loại bỏ **bản ghi cũ cho đúng hostname** sau khi quá trình xác minh đã hoàn tất:

```bash
ssh-keygen -R bitbucket.org
```

Nếu host dùng cổng không chuẩn, phải chỉ định đúng host và port:

```bash
ssh-keygen -R '[git.example.internal]:7999'
```

`ssh-keygen -R` có thể xóa các dòng phù hợp, kể cả bản ghi có hostname đã băm, và đôi khi tạo tệp sao lưu. Hãy xác định rõ tệp và phạm vi cần chỉnh trước khi chạy. Lệnh này **không xác minh** host key mới; không dùng nó như cách tự động vượt qua cảnh báo. Trong môi trường được quản lý tập trung, hãy áp dụng quy trình cập nhật `known_hosts` của tổ chức.

### 5.2. Nếu xác thực người dùng thất bại

Lỗi `Permission denied (publickey)` thường liên quan đến khóa đăng nhập người dùng:

- Kiểm tra Git đang gọi đúng SSH client và tài khoản `git`, hostname, port.
- Xem cấu hình `~/.ssh/config` và các khóa được SSH agent cung cấp, chẳng hạn `ssh-add -l`.
- Xác minh **public key** tương ứng với private key đang dùng được đăng ký đúng tài khoản hoặc cơ chế access key được hỗ trợ và chưa bị thu hồi.
- Xác minh tài khoản có quyền đọc/ghi repository và nếu push thì không bị branch restrictions chặn.
- Không gửi private key hoặc bản dump SSH agent cho người khác để nhờ xử lý lỗi.

Việc tạo một cặp user key mới hoặc đăng ký public key có thể giải quyết xác thực tài khoản, nhưng **không giải quyết** cảnh báo host key bị thay đổi. Cần xử lý từng tầng theo đúng nguyên nhân.

## 6. Sử dụng SSH qua cổng thay thế và trên mạng doanh nghiệp

Một số mạng doanh nghiệp chặn kết nối đi ra cổng SSH mặc định `22`. Bitbucket Cloud có điểm truy cập SSH qua cổng `443` ở hostname `altssh.bitbucket.org` trong những cấu hình hỗ trợ. Bạn có thể thử kết nối trực tiếp:

```bash
ssh -T -p 443 git@altssh.bitbucket.org
```

Đây là **hostname/port khác** với `bitbucket.org:22`. Vì vậy hãy xác minh host key/fingerprint được công bố **cho đúng điểm truy cập này** và xem `known_hosts` theo dạng host cộng cổng:

```bash
ssh-keygen -F '[altssh.bitbucket.org]:443'
```

Không giả định fingerprint của `altssh.bitbucket.org:443` giống fingerprint của `bitbucket.org:22`; đối chiếu theo hướng dẫn chính thức. Nếu doanh nghiệp dùng proxy hoặc cổng SSH nội bộ, cần phối hợp với bộ phận mạng để xác định điểm đích và kênh xác minh phù hợp.

Khi dùng alias trong `~/.ssh/config`, đừng quên tùy chọn `HostName`, `Port`, `HostKeyAlias` (nếu được đặt) hoặc `UserKnownHostsFile` có thể thay đổi **tên định danh dùng để đối chiếu**. Kiểm tra cấu hình SSH hiệu lực:

```bash
ssh -G bitbucket.org
```

Đọc các dòng như `hostname`, `port`, `user`, `identityfile` và `userknownhostsfile` để hiểu SSH thực sự sẽ kết nối và tìm khóa ở đâu. Trước khi chỉnh cấu hình, hãy xác nhận với quy ước của nhóm.

## 7. Đưa việc xác minh host key vào quy trình nhóm và Pipelines

Một máy cá nhân có thể xác minh thủ công lần đầu, nhưng runner/CI thường hoạt động không tương tác. Nếu runner xuất hiện hộp thoại hỏi có tin máy chủ không, pipeline có thể bị treo hoặc thất bại. **Giải pháp là cung cấp khóa tin cậy trước khi chạy**, không tắt kiểm tra.

Ví dụ một luồng thiết lập chuẩn:

1. Quản trị viên xác định hostname/port Git mà runner cần truy cập.
2. Lấy host public key/fingerprint từ nguồn đáng tin cậy và đối chiếu độc lập với máy chủ đích.
3. Phân phối bản ghi `known_hosts` đã được xác minh qua cơ chế cấu hình an toàn của runner hoặc secret/config management được tổ chức phê duyệt.
4. Đặt quyền tệp phù hợp, dùng `StrictHostKeyChecking=yes` khi chạy Git/SSH.
5. Chạy thử một thao tác đọc như `git ls-remote` trên repository được cấp quyền.
6. Khi máy chủ thay khóa, thực hiện quy trình xoay vòng có ghi nhận, cập nhật bản ghi và kiểm thử lại trước khi triển khai.

Đừng nhầm ba loại dữ liệu trong pipeline:

| Dữ liệu | Có phải bí mật không? | Cần bảo vệ điều gì? |
| --- | --- | --- |
| **Host public key/`known_hosts`** | Bản thân khóa công khai không phải secret. | **Tính toàn vẹn và nguồn gốc đáng tin cậy**: không cho phép tùy ý thay khóa. |
| **User public key** | Không phải secret. | Đăng ký ở đúng tài khoản/phạm vi truy cập. |
| **User private key, token, biến chứa credential** | **Là secret.** | Chỉ cấp cho job cần dùng, hạn chế đọc và không in ra log. |

Tuyệt đối tránh các cách xử lý tắt như:

```text
StrictHostKeyChecking=no
UserKnownHostsFile=/dev/null
Tự động chấp nhận mọi host key lấy từ ssh-keyscan
```

Các cấu hình trên làm suy yếu hoặc loại bỏ khả năng nhận biết máy chủ giả mạo. Tùy chọn `StrictHostKeyChecking=accept-new` tự chấp nhận host chưa gặp, nhưng vẫn dựa vào TOFU; nó **không thay thế** việc xác minh fingerprint độc lập khi tổ chức yêu cầu mức đảm bảo cao.

Ngoài Git từ máy cá nhân, cần kiểm tra tương tự với SSH connection do Pipelines, runner, deployment script hoặc công cụ tích hợp thực hiện. Một runner chạy tốt ở dự án thử nghiệm vẫn có thể không kết nối an toàn ở production nếu nó dùng tệp tin cậy khác.

## 8. Tình huống thực hành: nhận diện host key giả mạo

Nhóm `Payments` trong workspace `acme-engineering` chuẩn bị clone repository `payments-api`. Một thành viên mới đang làm việc từ mạng công cộng.

**Bước 1 — Nhận diện điểm đích.** Thành viên lấy clone URL SSH từ đúng trang repository của Bitbucket và xác nhận host là `bitbucket.org`, sử dụng cổng SSH mặc định.

**Bước 2 — Lấy nguồn tin cậy.** Người đó mở tài liệu chính thức của Atlassian qua kết nối HTTPS hợp lệ, tìm danh sách host key/fingerprint được công bố cho Bitbucket Cloud và ghi nhận thuật toán cần đối chiếu.

**Bước 3 — Thử kết nối.** Thành viên chạy `ssh -T git@bitbucket.org`. Client hiển thị fingerprint ED25519 lần đầu nhưng fingerprint này **khác** tài liệu đã xác minh.

**Bước 4 — Dừng đúng lúc.** Thành viên không bấm `yes`, không ghi kết quả `ssh-keyscan` vào `known_hosts` và không chạy lại lệnh với `StrictHostKeyChecking=no`. Người đó ghi lại thông báo lỗi, kiểm tra cấu hình proxy và báo nhóm quản trị bảo mật.

**Bước 5 — Xử lý nguyên nhân.** Bộ phận mạng xác nhận máy đang bị chuyển hướng qua một cấu hình thử nghiệm không được phép. Sau khi khắc phục, thành viên thử lại trên đường truyền đã được kiểm tra và đối chiếu fingerprint mới với nguồn độc lập.

**Bước 6 — Xác nhận toàn trình.** Khi host key khớp, thành viên mới chấp nhận, xác thực user key, rồi thử `git ls-remote git@bitbucket.org:acme-engineering/payments-api.git HEAD`. Nếu gặp lỗi repository access, nhóm kiểm tra quyền riêng thay vì bỏ qua bước xác minh máy chủ.

Tình huống này cho thấy một cảnh báo host key khác thường **không thể** được kết luận là trục trặc Git đơn giản. Việc dừng và xác minh giúp bảo vệ mã nguồn và luồng phát hành của cả nhóm.

## 9. Checklist trước khi kết nối Git qua SSH

**Trên máy lập trình viên**

- [ ] Xác định đúng URL Git, hostname, port và workspace/repository.
- [ ] Lấy fingerprint host key từ tài liệu chính thức hoặc quản trị viên qua kênh độc lập.
- [ ] So sánh **đúng loại khóa và toàn bộ fingerprint** trước khi chấp nhận máy chủ.
- [ ] Kiểm tra bản ghi `known_hosts` bằng `ssh-keygen -F` nếu đã có khóa lưu.
- [ ] Thử `ssh -T` và đọc thông báo; chỉ dùng `-vT` khi cần chẩn đoán.
- [ ] Thử `git ls-remote` với repository được cấp quyền trước thao tác ghi.
- [ ] Nếu khóa thay đổi, dừng lại để xác minh; không tự động tắt bảo vệ.

**Trên runner/CI**

- [ ] Bản ghi `known_hosts` được xác minh và phân phối từ nguồn được quản lý.
- [ ] Kiểm tra host key được bật và không có cơ chế bỏ qua xác minh vô điều kiện.
- [ ] User private key, token và credential được cấp tối thiểu, lưu ở vị trí bí mật.
- [ ] Cấu hình hostname/port/alias khớp điểm kết nối thực tế của Git.
- [ ] Có quy trình theo dõi và cập nhật host key khi máy chủ được xoay vòng khóa.
- [ ] Có test kết nối và quyền Git sau thay đổi hạ tầng hoặc runner.

## 10. Ghi nhớ

**SSH host key** cho phép client xác minh danh tính **máy chủ Git**; **SSH user key** dùng để xác thực **người hoặc tác vụ**. Trước khi chấp nhận host key lần đầu, hãy đối chiếu fingerprint với nguồn tin cậy độc lập cho đúng hostname, port và thuật toán. `known_hosts` lưu bản ghi tin cậy, còn `ssh-keyscan` chỉ thu thập dữ liệu và không tự xác thực máy chủ. Khi gặp cảnh báo host key thay đổi, dừng kết nối và xác minh nguyên nhân trước khi sửa bản ghi. Áp dụng cùng nguyên tắc trên máy cá nhân, Bitbucket Pipelines và runner để cộng tác Git an toàn từ lúc clone mã đến khi tích hợp và phát hành.

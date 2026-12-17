# Tạo, phân phối và bảo vệ cặp khóa SSH

Xác thực SSH bằng khóa cho phép máy khách chứng minh quyền sử dụng private key mà không gửi private key tới máy chủ. Public key được cấp quyền cho một tài khoản đích; private key ở máy khách tạo chữ ký theo giao thức khi đăng nhập.

Một quy trình hoàn chỉnh cần nhiều hơn lệnh tạo khóa. Bạn phải biết khóa thuộc ai, được phép vào tài khoản nào, máy chủ đã được xác minh chưa, bản public nào đã được cài và cách thu hồi khi thiết bị hoặc private key không còn an toàn.

Bài học dùng OpenSSH trên Ubuntu với client Linux/Bash cho các lệnh thực hành. Hostname, tài khoản, port và fingerprint minh họa phải được thay bằng dữ kiện của môi trường được cấp. Bài không thực hiện thay đổi cấu hình sshd hoặc tắt phương thức đăng nhập hiện có.

## Mục tiêu và phạm vi

Sau bài học, bạn có thể:

- Phân biệt user key, host key, authorized_keys và known_hosts.
- Tạo một cặp khóa ở đường dẫn mới mà không ghi đè khóa đang dùng.
- Đặt passphrase qua prompt tương tác và giữ private key đúng phạm vi.
- Xác minh fingerprint của public key trước và sau phân phối.
- Cài đúng public key vào đúng tài khoản máy chủ.
- Thử một kết nối mới bằng identity được chỉ định, tránh nhầm với password fallback hoặc phiên dùng lại.
- Dùng ssh-agent với thời hạn và hiểu giới hạn bảo vệ của agent.
- Luân chuyển, thu hồi hoặc thay thế khóa bị lộ mà không làm mất đường quản trị hợp lệ.

Phần tạo và cài khóa là thao tác có thay đổi. Chỉ thực hành với tài khoản/server đã được cho phép, có một đường đăng nhập hiện hữu hoặc console quản trị để xử lý khi có lỗi.

Không dán private key hoặc passphrase vào chat, ticket, log hỗ trợ hay một file bài tập. Báo cáo chỉ cần public fingerprint và phạm vi cấp quyền.

## 1. Cặp khóa chứng minh điều gì?

### Private key ở phía client

Private key là bí mật dùng để ký. Người hoặc tiến trình có thể sử dụng nó có thể chứng minh identity ấy theo điều kiện của server.

Passphrase mã hóa/bảo vệ file private key khi lưu trên đĩa. Nó khác mật khẩu tài khoản Linux của server, dù bạn có thể được hỏi cả hai ở những thời điểm khác nhau.

Một public key không phải mật khẩu có thể “giải mã” thành private key bằng một thao tác quản trị bình thường.

### Public key ở phía server

Server lưu public key được cho phép hoặc nhận nó qua một cơ chế quản lý như certificate/AuthorizedKeysCommand. Khi client chứng minh được quyền sử dụng private key tương ứng, server tiếp tục xét các chính sách của tài khoản và phiên đăng nhập.

Có public key hợp lệ không có nghĩa mọi lệnh sudo đều được cho phép. SSH authentication, quyền tài khoản, sudo và chính sách dịch vụ là các lớp riêng.

### Luồng giản lược

```text
Máy khách                                 Máy chủ SSH
private key + passphrase/agent             public key được cấp quyền
         |                                         |
         +---- chữ ký chứng minh identity -------->|
                                                   |
                                        xét tài khoản và chính sách
                                                   |
                                              mở phiên nếu đạt
```

Đây là hình dung về vai trò dữ liệu, không phải mô tả chi tiết từng message của giao thức. Private key và passphrase không phải dữ liệu cần copy vào server để đăng nhập.

### Một khóa có thể được cấp quyền ở nhiều nơi

Khóa không mặc định gắn cứng với một server. Cùng public key có thể được cấp vào nhiều tài khoản nếu người quản trị làm như vậy.

Điều này làm việc kiểm kê quan trọng: mất private key của một identity dùng rộng có thể ảnh hưởng nhiều đích. Dùng identity tách theo người/thiết bị/mục đích giúp xác định phạm vi và thu hồi có kiểm soát.

Không tạo một private key chung rồi phát cho cả nhóm như cách quản lý danh tính cá nhân. Mỗi người/thiết bị cần có chủ sở hữu và đường thu hồi phù hợp.

## 2. Bốn loại file không được nhầm

| Đối tượng | Thường ở đâu trong ví dụ OpenSSH | Vai trò |
|---|---|---|
| User private key | Client: `~/.ssh/id_ed25519_lab_admin` | Bí mật của identity người dùng |
| User public key | Client: cùng tên có thêm `.pub` | Bản được phân phối để cấp quyền |
| `authorized_keys` | Home của tài khoản đích trên server, theo cấu hình | Public key nào được phép đăng nhập tài khoản đó |
| `known_hosts` | Client hoặc nguồn quản lý host trust | Host key nào được tin cho máy chủ |
| Host private/public key | Server: `/etc/ssh/ssh_host_...` | Identity của máy chủ SSH |

Một dòng user public key không nên được cài vào known_hosts để “cho phép đăng nhập”. Một host public key cũng không tự trở thành khóa của người dùng.

### Xác thực server trước, rồi người dùng

SSH cần giải quyết hai câu hỏi khác nhau:

1. Client đang nói với đúng máy chủ được tin cậy không?
2. Người dùng có quyền đăng nhập tài khoản đích không?

Host key/known_hosts tham gia câu đầu. User key/authorized_keys tham gia câu sau.

Không bỏ kiểm tra host key để làm quy trình cấp user key nhanh hơn. Nếu bạn cài public key vào nhầm server, việc user key đúng không sửa được sai đích.

### Tài khoản đích quyết định nơi cấp quyền

`ops@ssh-lab.example` và `root@ssh-lab.example` là hai tài khoản khác nhau. Public key trong authorized_keys của ops không tự cấp quyền đăng nhập root.

Các lệnh trong bài dùng tài khoản giả định `ops`. Đó phải là tài khoản thật được môi trường cho phép; không tạo quyền root chỉ vì một phép thử ops chưa thành công.

### authorized_keys có thể do hệ thống khác quản lý

Đường mặc định thuận tiện cho lab, nhưng server có thể dùng AuthorizedKeysFile khác, khóa do cloud-init/quản lý cấu hình cấp hoặc một nguồn tập trung.

Trước khi chỉnh file, xác định nguồn sở hữu. Sửa một file sẽ bị công cụ tạo lại có thể làm khóa mất sau reboot hoặc bị thu hồi ngoài dự kiến.

## 3. Chọn loại khóa và tên identity

### Ví dụ chính dùng Ed25519 tường minh

Bài chọn:

```text
-t ed25519
```

để không phụ thuộc loại mặc định của phiên bản ssh-keygen. Kiểm tra client, server và chính sách mật mã của môi trường có hỗ trợ loại này không.

Một môi trường có yêu cầu tương thích hoặc chính sách đặc biệt có thể chọn RSA với kích thước được tổ chức cho phép, chẳng hạn 3072 bit trở lên theo yêu cầu cụ thể. Không so sức mạnh của các loại khóa chỉ bằng số bit hiển thị.

Không bật lại thuật toán chữ ký cũ yếu hoặc sửa toàn hệ thống để làm một thiết bị cũ đăng nhập. Nếu có vấn đề tương thích, ghi phiên bản/thuật toán rồi xử lý theo chính sách riêng.

### Tên file giúp quản lý, không tạo ràng buộc mật mã

Ví dụ:

```text
id_ed25519_lab_admin
```

gợi ý loại và mục đích. Nó không ngăn khóa đăng nhập server khác nếu public key được cấp ở đó.

Tên file chứa prod, lab hoặc readonly không làm khóa có quyền tương ứng. Quyền được quyết định ở nơi cấp authorization và chính sách tài khoản.

### Comment là nhãn

Một comment như:

```text
lab-admin-workstation-2026-12
```

giúp inventory. Nó có thể được sửa mà public key cryptographic identity không thay đổi.

Không dùng riêng comment hoặc tên file để thu hồi khóa. Dùng public key/fingerprint đã được đối chiếu. Cũng không đưa mật khẩu hoặc dữ liệu nhạy cảm vào comment, vì public key có thể được chia sẻ cho người quản trị.

### Khóa phần cứng là một lựa chọn khác

OpenSSH có các loại khóa gắn với authenticator như ed25519-sk khi cả phần cứng và phần mềm phù hợp. Cách dùng có thể yêu cầu token, touch/PIN và file handle theo loại khóa.

Đừng áp mọi giả định về backup của software private key lên hardware-backed key. Mất token và mất file handle có cơ chế phục hồi khác; cần phương án dự phòng riêng. [Tài liệu authenticator của ssh-keygen](https://man.openbsd.org/ssh-keygen#FIDO_AUTHENTICATOR).

Bài thực hành chính dùng software key có passphrase để dễ quan sát vòng đời cơ bản.


## 4. Tạo cặp khóa trên đúng máy khách

### Xác nhận đang ở client và đúng người dùng

```bash
hostname
id -un
ssh -V
command -v ssh-keygen
```

Chạy ở workstation/client sẽ giữ private key. Không SSH vào server rồi tạo khóa ở đó chỉ vì terminal đang mở sẵn.

Không dùng sudo cho ssh-keygen của tài khoản cá nhân. Làm vậy có thể tạo file thuộc root hoặc nhầm home, khiến identity không nằm ở nơi bạn nghĩ.

### Kiểm tra thư mục và chọn tên mới

Đọc trạng thái thư mục `.ssh` hiện có nếu có. Nếu nó là symlink, có owner lạ hoặc được công cụ doanh nghiệp quản lý, xác định quy trình phù hợp trước khi tạo.

Trong home thông thường của chính người dùng:

```bash
install -d -m 700 "$HOME/.ssh"
SSH_LAB_KEY="$HOME/.ssh/id_ed25519_lab_admin"
```

Biến chỉ giữ đường dẫn, không giữ passphrase. Không dùng một tên đang phục vụ công việc khác rồi ghi đè.

### Tạo với kiểm tra va chạm

Đoạn Bash:

```bash
if [ -e "$SSH_LAB_KEY" ] || [ -L "$SSH_LAB_KEY" ] \
   || [ -e "$SSH_LAB_KEY.pub" ] || [ -L "$SSH_LAB_KEY.pub" ]
then
  printf 'Tên khóa đã tồn tại; chọn đường dẫn mới trước khi tiếp tục.\n'
else
  ssh-keygen -t ed25519 -a 100 \
    -f "$SSH_LAB_KEY" \
    -C "lab-admin-workstation-2026-12"
fi
```

Chỉ tiếp tục các bước sau nếu quá trình tạo đã thành công. Nếu công cụ hỏi overwrite ngoài kỳ vọng, dừng để kiểm tra đường dẫn; không trả lời yes theo thói quen.

`-a 100` là giá trị minh họa cho số vòng KDF bảo vệ private key khi có passphrase. Nó không đổi độ dài khóa Ed25519 và không phải con số tối ưu bắt buộc cho mọi workstation. Giá trị cao hơn làm việc thử passphrase tốn hơn nhưng cũng tăng thời gian mở khóa hợp lệ.

### Nhập passphrase tại prompt của công cụ

Dùng một passphrase khó đoán, đủ mạnh theo chính sách và được lưu/khôi phục bằng phương thức quản lý bí mật được cho phép. Nhập trực tiếp ở terminal tin cậy; việc ký tự không hiện khi gõ là bình thường.

Không dùng ví dụ kiểu `-N 'mat-khau-thuc'` trong một lệnh được lưu lịch sử. Không đặt passphrase vào biến shell, file script hoặc nội dung ticket chỉ để chạy không tương tác.

Đối với identity của người dùng, bài dùng passphrase. Bỏ passphrase có hệ quả rõ khi file private bị lấy; không coi “đăng nhập không hỏi gì” là tiêu chí tốt nhất.

### Hai file được tạo

```text
~/.ssh/id_ed25519_lab_admin        private key
~/.ssh/id_ed25519_lab_admin.pub    public key
```

SSH-keygen quản lý cặp khóa, passphrase và public key theo các tùy chọn tương ứng. [Tài liệu ssh-keygen](https://man.openbsd.org/ssh-keygen).

Không dùng `cat` file không có `.pub` để chép vào server. Nếu thấy một khối bắt đầu dạng PRIVATE KEY, đó không phải dòng cần phân phối.

## 5. Xác minh public key và quyền lưu trữ

### Đọc quyền, không in bí mật

```bash
stat -c '%a %U:%G %n' \
  "$HOME/.ssh" \
  "$SSH_LAB_KEY" \
  "$SSH_LAB_KEY.pub"
```

Với software key trong home thông thường, lựa chọn thực hành:

| Đối tượng | Quyền minh họa |
|---|---|
| Thư mục `.ssh` | `700` |
| Private key | `600` |
| Public key | `644` hoặc chặt hơn theo chính sách |
| Client config nếu có | `600` là lựa chọn dễ quản lý |

Nếu cần chỉnh đúng hai file vừa tạo:

```bash
chmod 600 "$SSH_LAB_KEY"
chmod 644 "$SSH_LAB_KEY.pub"
```

Không dùng chmod -R 777 để chữa SSH. Không chown/chmod đệ quy toàn bộ home mà chưa biết file nào sai.

Owner, ACL, filesystem và chính sách môi trường cũng liên quan. Permission bits đúng không chống được malware chạy cùng quyền hoặc một tài khoản quản trị có quyền đọc bộ nhớ/file.

### Lấy fingerprint public key

```bash
ssh-keygen -lf "$SSH_LAB_KEY.pub" -E sha256
```

Ghi loại khóa và chuỗi SHA256 được công cụ trả, cùng chủ sở hữu/mục đích. Fingerprint giúp đối chiếu một public key cụ thể mà không chép toàn bộ blob trong mọi báo cáo.

Đây là **fingerprint user key**, chưa phải fingerprint host key của server. Hai bản ghi có thể cùng thuật toán nhưng thuộc hai identity khác nhau.

### Xác minh public key thực sự đi cùng private key

Nếu cần đối chiếu, ssh-keygen có thể dẫn xuất phần public:

```bash
ssh-keygen -y -f "$SSH_LAB_KEY"
```

Công cụ có thể hỏi passphrase cục bộ. Output là public key, không phải private key, và có thể không chứa cùng comment với file .pub.

So fingerprint của public material theo quy trình phù hợp. Đổi comment không tạo cặp khóa mới.

Không ghi đè file .pub bằng một chuyển hướng vội khi chưa xác định file đang dùng. Nếu phải phục hồi public key, lưu vào tên mới rồi đối chiếu trước.

### Mất public và mất private khác nhau

| Sự cố | Cách hiểu |
|---|---|
| Mất .pub nhưng còn private và mở khóa được | Có thể dẫn xuất public từ private |
| Mất private, chỉ còn .pub | Public không dùng để tái tạo private theo cách quản trị thông thường |
| Quên passphrase, không còn cách sử dụng/bản phục hồi hợp lệ | Cần một identity mới và đường cấp quyền khác |
| Private có khả năng bị copy trái phép | Phải xử lý phạm vi cấp quyền/thu hồi, không chỉ đổi tên |

Agent đang giữ một identity có thể còn ký trong phiên hiện tại dù bạn quên passphrase của file. Điều này không phải cơ chế xuất lại private key và không nên là kế hoạch phục hồi dài hạn.

## 6. Xác minh host trước khi phân phối

### Thu thập dữ kiện đích

Ca lab giả định:

| Mục | Giá trị minh họa |
|---|---|
| Server | `ssh-lab.example` |
| Tài khoản | `ops` |
| Port | `2222` |
| Client key | `id_ed25519_lab_admin` |
| Cơ chế server cho user key | authorized_keys theo home của ops |
| Đường dự phòng | Một phiên/console quản trị được phép |

Không chạy nguyên hostname này nếu lab chưa tạo nó. Port khác 22 là dữ kiện để luyện chỉ định tường minh, không phải một biện pháp bảo vệ thay kiểm soát truy cập.

### Host fingerprint phải đến từ nguồn đáng tin

Quản trị viên có thể cung cấp host key/fingerprint qua console hoặc inventory đã xác minh. Ví dụ trên **console của đúng server**, với host key tương ứng thực sự đang dùng:

```bash
sudo ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub -E sha256
```

Chỉ đọc file public. Không gửi hoặc đọc private host key để chia sẻ.

Client so fingerprint được server đưa ra với nguồn độc lập đáng tin. Nếu khác, xác định đúng host, port, thuật toán và lịch sử thay host key trước khi chấp nhận.

### Không biến cảnh báo thành bước bấm yes tự động

Một prompt host mới không phải lời xác minh từ bên ngoài. Nó chỉ cho biết client chưa có trust phù hợp cho đích đó.

Không dùng `StrictHostKeyChecking=no` hoặc bỏ known_hosts để làm script không dừng. Khi host key đổi, kiểm tra thay đổi có được quản lý hợp lệ không.

`ssh-keyscan` có thể thu thập host public key từ mạng, nhưng một kết quả scan đơn lẻ không xác thực danh tính server. Nó cần được đối chiếu với nguồn tin cậy trước khi dùng làm trust.

### known_hosts và port

Client có thể phân biệt cùng hostname ở các port theo cách lưu entry tương ứng. Một entry cho port 22 không tự chứng minh đích ở 2222 là cùng server được tin.

Nếu truy cập qua alias, jump host hoặc load balancer, hiểu HostName/HostKeyAlias và host trust đang được quản lý thế nào. Bài lab chính giả định đường trực tiếp để kiểm tra identity mới rõ ràng.


## 7. Phân phối đúng public key bằng ssh-copy-id

### Điều kiện trước khi cài

Bạn cần một cách được phép để ghi authorization của tài khoản đích, chẳng hạn:

- Đăng nhập hiện hữu bằng phương thức đang được server cho phép.
- Một identity quản trị đã được cấp phù hợp.
- Console hoặc quy trình enrollment do người quản trị vận hành.

Không cần bật root login hoặc bật lại password toàn server chỉ để dùng ssh-copy-id. Nếu bạn chưa có quyền ghi authorization, chuyển public key/fingerprint qua quy trình cấp quyền hợp lệ.

### Chỉ rõ file .pub

Trên client:

```bash
ssh-copy-id -i "$SSH_LAB_KEY.pub" \
  -p 2222 ops@ssh-lab.example
```

Dùng file .pub tường minh để tránh cài nhầm identity từ agent hoặc lựa chọn mặc định của công cụ.

Theo cách hoạt động của ssh-copy-id, nó đăng nhập bằng SSH và cài các public key tương ứng vào authorization của tài khoản, thường bằng cách thêm vào authorized_keys. [Tài liệu ssh-copy-id trên Ubuntu](https://manpages.ubuntu.com/manpages/noble/man1/ssh-copy-id.1.html).

Server/port/tài khoản phải đúng dữ kiện được cấp. Đọc prompt xác minh host key theo bước trước trước khi nhập credential.

### Lệnh đang hỏi bí mật nào?

| Prompt | Ý nghĩa |
|---|---|
| Passphrase for key ở đường dẫn client | Mở khóa private key trên client |
| Password của ops@server | Xác thực tài khoản remote theo phương thức hiện có |
| Host authenticity/fingerprint | Trust identity của server |
| PIN/touch của token | Điều kiện phần cứng theo loại identity |

Không gửi passphrase private key cho người quản trị server như một yêu cầu enrollment. Họ chỉ cần public key và thông tin cấp quyền.

Một lần enrollment có thể hỏi credential của đường hiện hữu; điều đó không có nghĩa khóa mới sai. Phép thử sau enrollment mới xác nhận identity mới hoạt động.

### Kết quả “đã thêm khóa” cần được đối chiếu

Ghi fingerprint của public key đã chọn. Trên server, xác nhận đúng tài khoản/file nhận và fingerprint tương ứng.

Không chỉ dựa vào số lượng key mà công cụ báo. Nếu bạn đã chạy nhiều lần, có thể khóa đã có hoặc authorization đến từ một cơ chế khác.

Không dùng chế độ force để bỏ qua mọi kiểm tra trùng chỉ vì thấy thông báo không như kỳ vọng. Đọc trạng thái và dùng fingerprint để biết key nào đang được cấp.

## 8. Phân phối thủ công khi quy trình yêu cầu

Đây là **phương án thay thế**, không phải bước bắt buộc sau ssh-copy-id.

### Client: chỉ lấy public material

```bash
cat "$SSH_LAB_KEY.pub"
ssh-keygen -lf "$SSH_LAB_KEY.pub" -E sha256
```

Kiểm tra đúng hậu tố .pub và đường dẫn trước khi in/copy. Chuyển toàn bộ dòng public key qua kênh enrollment được phép và giữ tính toàn vẹn.

Public key không phải bí mật tương đương private key, nhưng có thể tiết lộ comment/chủ sở hữu. Người nhận vẫn phải xác minh nó thuộc đúng yêu cầu; một public key bị thay thế có thể cấp quyền cho người khác.

### Server: thao tác trong đúng tài khoản đích

Trong phiên của tài khoản `ops` trên server:

```bash
id -un
printf 'Home đích: %s\n' "$HOME"
ls -ld "$HOME" "$HOME/.ssh"
```

Nếu `.ssh` chưa có, thông báo thiếu là dữ kiện để tạo theo quy trình. Nếu file/thư mục là symlink, thuộc công cụ quản lý hoặc owner khác kỳ vọng, dừng việc sửa tay để xác định cơ chế.

Trong home thông thường của chính tài khoản lab:

```bash
install -d -m 700 "$HOME/.ssh"
```

Mở `~/.ssh/authorized_keys` bằng editor có trên máy và thêm public key ở **một dòng mới**, giữ nguyên các mục hiện hữu. Nếu chưa có file, tạo nó trong phiên tài khoản đúng theo cơ chế được phép.

Không chạy:

```bash
# Không dùng mẫu ghi đè này lên authorization hiện hữu
cat mot-key.pub > ~/.ssh/authorized_keys
```

Dấu `>` có thể thay toàn bộ nội dung và làm mất quyền của identity khác. Dùng editor/quy trình quản lý có khả năng giữ các mục cũ và xem diff rõ ràng.

### Một public key là một dòng logic

Dạng minh họa, không phải khóa dùng được:

```text
ssh-ed25519 <PUBLIC_KEY_BASE64> lab-admin-workstation-2026-12
```

Đừng thêm dòng PRIVATE KEY vào đây. Đừng copy dấu code fence, bullet, dấu ngoặc mẫu hoặc xuống dòng cứng giữa blob base64.

Terminal/editor có thể wrap để hiển thị; đó khác việc thực sự chèn newline vào file. Sau lưu, dùng công cụ fingerprint/parser để xác nhận key được đọc đúng.

Authorized_keys có thể có options trước keytype; comment chỉ hỗ trợ nhận diện bằng mắt. [Định dạng authorized_keys của OpenSSH](https://man.openbsd.org/sshd#AUTHORIZED_KEYS_FILE_FORMAT).

### Quyền trên server

Trong home thông thường của tài khoản đích:

```bash
chmod 700 "$HOME/.ssh"
chmod 600 "$HOME/.ssh/authorized_keys"
stat -c '%a %U:%G %n' \
  "$HOME" "$HOME/.ssh" "$HOME/.ssh/authorized_keys"
```

Những lựa chọn này giúp giữ quyền ghi authorization đúng phạm vi. Owner/home/ACL và chính sách sshd còn phải phù hợp.

Không dùng sudo với `~` rồi mặc định nó trỏ tới home của ops. Cần biết lệnh đang chạy dưới tài khoản nào và path cuối cùng là gì.

Không dùng chown -R hoặc chmod -R toàn home chỉ để sửa một mục. Nếu owner sai, xác định đúng file và lý do trước khi chỉnh có mục tiêu.

### Xác minh fingerprint ở đích

```bash
ssh-keygen -lf "$HOME/.ssh/authorized_keys" -E sha256
```

Công cụ có thể liệt kê nhiều key trong file. Tìm fingerprint identity mới và so với fingerprint client đã ghi.

Cùng comment chưa đủ. Hai key khác nhau có thể có comment giống nhau; một key đổi comment vẫn có thể là cùng public material.

Nếu authorization do CA/dịch vụ tập trung cung cấp, kiểm chứng theo cơ chế đó thay vì ép mọi thứ thành một file local.

### Có cần restart sshd không?

Thêm một public key vào file authorized_keys đang được cấu hình sử dụng thường không cần restart daemon; nó được xét trong luồng xác thực mới.

Bài không yêu cầu sửa sshd_config, chuyển port hoặc tắt password. Những thay đổi ấy có tác động khác và cần kế hoạch riêng.

Nếu server không đọc đường dẫn bạn sửa, restart không biến đường dẫn sai thành đúng. Đối chiếu cấu hình hiệu lực và nguồn quản lý.

## 9. Chứng minh đăng nhập bằng identity mới

### Giữ một đường quản trị hiện hữu

Đừng đóng phiên/console đang dùng để cài key trước khi xác nhận một kết nối mới hoạt động. Một phiên cũ sống tiếp không chứng minh lần đăng nhập mới bằng key sẽ thành công.

Ghi đúng host, port, tài khoản và fingerprint identity mới. Nếu server yêu cầu MFA, tiêu chí là key được chấp nhận trong chuỗi xác thực đúng chính sách; không tắt bước thứ hai.

### Phép thử thông thường

Trên client:

```bash
ssh -i "$SSH_LAB_KEY" \
  -o IdentitiesOnly=yes \
  -p 2222 ops@ssh-lab.example
```

Passphrase được hỏi ở client là bình thường khi cần mở file. “Có hỏi bí mật” không đồng nghĩa server đã dùng password account.

Tuy vậy, một lệnh đăng nhập thành công còn có thể chịu cấu hình client, agent, certificate hoặc reuse của phiên khác. Muốn bằng chứng rõ hơn cho lab, dùng phép thử có kiểm soát dưới đây.

### Một kết nối mới trong lab trực tiếp, chỉ dùng public key

Điều kiện của phép thử này:

- Client nối trực tiếp tới server lab, không cần ProxyJump/ProxyCommand đặc thù.
- Khóa lab là software key mới, không có certificate đi kèm ngoài ý định.
- Server cho phép phương thức publickey đủ cho ca lab này.
- Host trust đã được xác minh theo quy trình.
- Passphrase được nhập trực tiếp ở prompt cục bộ.

```bash
ssh -F /dev/null \
  -o ControlMaster=no \
  -o ControlPath=none \
  -o IdentityAgent=none \
  -o IdentitiesOnly=yes \
  -o PreferredAuthentications=publickey \
  -o PasswordAuthentication=no \
  -o KbdInteractiveAuthentication=no \
  -i "$SSH_LAB_KEY" \
  -p 2222 ops@ssh-lab.example 'id -un'
```

Ý nghĩa của các lựa chọn:

| Lựa chọn | Điều được kiểm soát |
|---|---|
| `-F /dev/null` | Tránh các identity/proxy/điều kiện ẩn trong config thường của client trong ca trực tiếp |
| `ControlPath=none` và không master | Không dùng lại một kết nối đã xác thực từ trước |
| `IdentityAgent=none` | Kiểm tra khả năng dùng file key, không nhờ identity ở agent |
| `IdentitiesOnly=yes` với file tường minh | Giữ lựa chọn identity của ca |
| Chỉ publickey, không password/keyboard-interactive | Tránh một lần thành công do password fallback trong ca một yếu tố |
| `id -un` | Kiểm tra tài khoản thực tế của phiên mới |

Các tùy chọn identity và agent có ý nghĩa riêng; IdentitiesOnly không tự xóa mọi IdentityFile trong một config đã nạp. [Tài liệu cấu hình client OpenSSH](https://man.openbsd.org/ssh_config).

Nếu phép thử này bỏ qua một cấu hình đường mạng bắt buộc của môi trường thật, không dùng nó nguyên mẫu. Giữ những yếu tố cần thiết và chứng minh identity trong luồng thực bằng log phù hợp.

### Server yêu cầu MFA

Khi policy yêu cầu publickey rồi bước khác, phép thử chỉ-publickey có thể dừng sau một thành công một phần. Đó không tự chứng minh key sai.

Không giảm policy để làm lệnh lab thành công. Kiểm tra log cho public key được chấp nhận rồi hoàn thành chuỗi MFA được cấp trong một phép thử phù hợp.

Cũng không gọi passphrase của private key là “MFA của server”. Nó bảo vệ việc mở key ở phía client, khác bước xác thực bổ sung mà server yêu cầu.

### Dùng verbose khi cần xác minh phương thức

```bash
ssh -v -i "$SSH_LAB_KEY" \
  -o IdentitiesOnly=yes \
  -p 2222 ops@ssh-lab.example
```

Đọc identity fingerprint được offer, kết quả chấp nhận và phương thức authenticated cuối cùng hoặc partial success. Văn bản chính xác phụ thuộc phiên bản.

Một dòng “Offering public key” chưa chứng minh server đã chấp nhận và xác thực xong. Theo dõi tới kết quả của phương thức đó.

Log có thể chứa username, địa chỉ và public fingerprint. Chia sẻ phần cần thiết và che metadata theo chính sách; không kèm private key/passphrase.


## 10. Dùng ssh-agent để giảm việc nhập passphrase

### Agent giữ khả năng ký cho phiên làm việc

Sau khi private key được mở và nạp vào agent, client có thể yêu cầu agent ký mà không nhập lại passphrase ở mỗi kết nối.

Điều này giúp sử dụng key có passphrase thuận tiện hơn. Nó không có nghĩa private key không cần bảo vệ hoặc mọi tiến trình trên workstation đều đáng tin.

Agent có thể do môi trường desktop, phiên đăng nhập hoặc một công cụ quản lý key cung cấp. Không tạo agent mới ở mọi terminal trước khi biết agent hiện hữu.

### Kiểm tra agent đang có

```bash
ssh-add -l
```

Phân biệt:

| Kết quả | Cách hiểu |
|---|---|
| Có danh sách fingerprint | Agent có các identity tương ứng |
| Agent không có identity | Có thể kết nối agent, nhưng chưa có key được nạp |
| Không kết nối được agent | Kiểm tra môi trường/socket hoặc cách phiên được tạo |
| Không thấy key lab | Không tự có nghĩa file key bị mất |

Đây là inventory của agent, không phải danh sách mọi private key trên đĩa và không phải danh sách key server đang cấp quyền.

### Một agent riêng có vòng đời rõ cho lab

Nếu cần agent riêng cho ca lab Bash, có thể mở một subshell dưới agent:

```bash
ssh-agent -t 1h bash
```

Thực hiện các bước agent của lab trong shell mới đó. Khi shell kết thúc, agent được chạy theo command có thể kết thúc cùng vòng đời.

Không dùng kill tất cả ssh-agent để dọn lab; bạn có thể làm mất identity của phiên công việc khác. Nếu môi trường đã có agent được quản lý, thường nên dùng cơ chế đó thay vì agent con.

### Nạp đúng key với thời hạn

```bash
ssh-add -t 1h "$HOME/.ssh/id_ed25519_lab_admin"
ssh-add -l
```

Công cụ hỏi passphrase ở client. Thời hạn giảm khoảng thời gian identity tiếp tục sẵn sàng trong agent; nó không tự xóa private key hoặc thu hồi public key trên server.

Có thể dùng yêu cầu xác nhận theo từng lần sử dụng nếu môi trường askpass phù hợp, nhưng cần thử đúng UX/công cụ. Không thêm tùy chọn xác nhận rồi mặc định nó bảo vệ trong mọi môi trường headless.

OpenSSH mô tả thời hạn và cách agent được tìm qua socket/môi trường; ssh-add cung cấp thao tác nạp/liệt kê/gỡ identity. [Tài liệu ssh-agent](https://man.openbsd.org/ssh-agent), [tài liệu ssh-add](https://man.openbsd.org/ssh-add).

### Gỡ một identity khỏi agent

```bash
ssh-add -d "$HOME/.ssh/id_ed25519_lab_admin.pub"
```

Đối chiếu danh sách sau đó:

```bash
ssh-add -l
```

Dùng đúng public key giúp chỉ rõ identity cần gỡ. Không chạy `ssh-add -D` như bước bắt buộc nếu agent còn key của công việc khác.

Gỡ khỏi agent chỉ dừng khả năng sử dụng qua agent đó. Nếu private key còn trên đĩa và biết passphrase, client vẫn có thể mở lại.

### Agent forwarding cần quyết định riêng

Agent forwarding đưa khả năng gửi yêu cầu tới agent qua server trung gian. Người có quyền tiếp cận socket forwarded ở máy trung gian có thể yêu cầu ký để xác thực trong điều kiện liên quan, dù không trích được private key material trực tiếp từ agent.

Không bật `ForwardAgent yes` toàn cục hoặc thêm `ssh -A` theo thói quen. Nếu chỉ cần đi qua bastion tới server đích, ProxyJump có thể giữ luồng xác thực từ client mà không cần cấp agent socket cho hop giữa theo cùng cách. [Tài liệu ssh về agent forwarding](https://man.openbsd.org/ssh).

Bài lab tạo/cấp key không cần agent forwarding. Đừng copy private key lên bastion như một cách thay thế để đi hop tiếp theo.

### Giới hạn của passphrase khi workstation đã bị chiếm

Passphrase giúp khi kẻ khác lấy file mã hóa để thử offline. Nếu malware chạy trong phiên đã mở khóa hoặc có quyền sử dụng agent, passphrase không là một rào chắn đầy đủ.

Bảo vệ workstation, phiên người dùng, cập nhật và quyền truy cập cùng quan trọng. Một khóa được mã hóa nhưng bị dùng trái phép trong phiên vẫn là sự cố cần xử lý.

## 11. Tạo cấu hình client dễ dùng mà giữ lựa chọn identity rõ

Sau khi kết nối tường minh thành công, có thể thêm một alias vào `~/.ssh/config` của client.

Ví dụ:

```sshconfig
Host ssh-lab-admin
    HostName ssh-lab.example
    User ops
    Port 2222
    IdentityFile ~/.ssh/id_ed25519_lab_admin
    IdentitiesOnly yes
    ForwardAgent no
```

Mở/giữ các mục hiện có trước khi thêm. Không ghi đè file config toàn bộ bằng một đoạn ví dụ.

Sau đó:

```bash
ssh ssh-lab-admin
```

Alias này là cấu hình client, không đổi hostname server và không tạo quyền remote. Nó vẫn dựa vào public key đã được cấp cho ops.

### Đọc cấu hình hiệu lực

```bash
ssh -G ssh-lab-admin
```

Đây là cách xem cấu hình sau khi xét Host/Match và các giá trị liên quan. Xem user, hostname, port, identityfile, identitiesonly và agent setting.

`ssh -G` không mở một phiên đăng nhập, nhưng việc xử lý một config có chỉ thị thực thi như Match exec có thể có hành vi của cấu hình đó. Chỉ dùng config được quản lý/tin cậy; không chạy config SSH lạ từ một nguồn không rõ chỉ để “xem”.

### Cấu hình tích lũy identity

Nhiều IdentityFile có thể được thêm từ các block/include. IdentitiesOnly giới hạn theo các identity đã được cấu hình, không luôn có nghĩa chỉ một file duy nhất bạn đang nhìn.

Nếu gặp too many authentication failures, đọc cấu hình hiệu lực và danh sách agent. Đừng vội tăng MaxAuthTries trên server để che việc client offer quá nhiều identity ngoài ý định.

### Không sửa global để chữa một host

Một lựa chọn tương thích đặc thù nên có phạm vi đúng host nếu chính sách cho phép, được ghi lý do và thời hạn. Không nới rộng toàn bộ Host * theo một lỗi chưa được xác định.

Bài này không yêu cầu thêm thuật toán cũ, bỏ host checking hoặc thay các cơ chế xác thực của server.

## 12. Bảo vệ private key trong suốt vòng đời

### Quyền file là lớp cơ bản

Private key cần owner đúng và không được người khác đọc ngoài ý định. OpenSSH client có thể bỏ qua file quá mở; một số filesystem hoặc cơ chế ACL cần kiểm tra thêm.

Không tắt kiểm tra chỉ để công cụ dùng một file nằm trong thư mục chia sẻ. Chuyển/giữ identity ở kho được phép với quyền phù hợp theo môi trường.

### Backup phải vẫn là bí mật

Một bản backup private key có cùng khả năng cấp quyền như bản chính khi được mở. Passphrase không làm nó trở thành file công khai.

Nếu chính sách cho phép backup, dùng kho mã hóa/quản lý bí mật được chấp nhận, kiểm soát quyền và thử khả năng khôi phục theo quy trình. Giữ passphrase và phương án truy cập backup có quản lý riêng phù hợp.

Không đưa private key vào repository, image container, cloud-init user-data dùng lại, ảnh chụp màn hình hoặc thư mục sync không được kiểm soát.

### Nhiều thiết bị nên có identity riêng

Thay vì copy cùng private key tới laptop và workstation, có thể tạo key riêng cho từng thiết bị rồi cấp cả hai public key khi cần.

Khi một thiết bị mất, bạn có thể thu hồi đúng fingerprint của thiết bị đó mà giữ đường hợp lệ của thiết bị kia. Điều này cũng cải thiện attribution trong log.

Không có nghĩa mỗi server bắt buộc một key riêng trong mọi tổ chức; mức chia phải phù hợp quản lý và rủi ro. Điều thiết yếu là chủ sở hữu, phạm vi và thu hồi được ghi rõ.

### Đổi passphrase không thay authorization

Trên client:

```bash
ssh-keygen -p -a 100 -f "$HOME/.ssh/id_ed25519_lab_admin"
```

Nhập passphrase cũ/mới qua prompt. Đây là thay đổi bảo vệ file local; public key/fingerprint của identity vẫn giữ khi chỉ đổi passphrase thành công.

Không cần copy lại public key chỉ vì đổi passphrase. Nhưng nếu một bản private key cũ đã bị lấy, đổi passphrase bản hiện tại không sửa bản đã bị copy; cần xử lý thu hồi identity.

### Comment không phải chứng thực chủ sở hữu

Ai có một public key có thể thay comment hoặc đề xuất một nhãn giống tên người khác. Quy trình enrollment phải xác minh người gửi/quyền yêu cầu, không chỉ đọc nhãn ở cuối dòng.

Một inventory tốt chứa fingerprint, thiết bị/chủ sở hữu, tài khoản/host được cấp và sự kiện vòng đời. Không lưu passphrase trong inventory đó.

### Tự động hóa cần identity chuyên dụng

Một job không tương tác cần cách mở khóa/quản lý bí mật phù hợp, tài khoản ít quyền và phạm vi đích rõ. Đừng bỏ passphrase của key quản trị cá nhân rồi dùng chung cho CI chỉ vì job không có terminal.

Tùy mô hình có thể dùng secret manager, agent được quản lý, hardware hoặc certificate. Lựa chọn đó cần thiết kế riêng; bài cơ bản không yêu cầu một key không passphrase.


## 13. Luân chuyển khóa mà vẫn giữ đường quản trị

Luân chuyển có kế hoạch khác xử lý một identity đã bị lộ. Với luân chuyển bình thường, có thể giữ chồng một khoảng ngắn để kiểm tra key mới; với sự cố, cần ưu tiên chặn khả năng lạm dụng theo mức độ và quy trình ứng cứu.

### Quy trình luân chuyển bình thường

1. Kiểm kê fingerprint cũ và mọi đích/tài khoản đang cấp quyền.
2. Tạo cặp khóa mới ở đường dẫn mới, không ghi đè key cũ.
3. Cấp public key mới qua quy trình enrollment đã xác minh.
4. Thử một kết nối mới bằng đúng identity mới.
5. Cập nhật client config, automation hoặc secret reference liên quan.
6. Gỡ public key cũ ở từng nguồn cấp quyền.
7. Kiểm tra identity cũ không còn mở được một phiên mới trong phạm vi đã thu hồi.
8. Xử lý key cũ trong agent, file và backup theo chính sách.
9. Cập nhật inventory và bằng chứng.

Không đổi tên private key cũ rồi gọi đó là rotation. Chỉ một cặp khóa mới mới tạo identity cryptographic mới.

### Giữ lại phương án khôi phục đúng phạm vi

Một console hoặc một identity quản trị hợp lệ khác giúp xử lý khi key mới chưa hoạt động. Không giữ vô thời hạn mọi key cũ như “backup” nếu chúng không còn được phép.

Trước khi gỡ key cuối cùng của một tài khoản quản trị, xác nhận ai còn quyền vào và cách phục hồi được phê duyệt. Không dùng việc có một phiên SSH cũ đang mở thay cho đường đăng nhập mới.

### Thu hồi plain public key

Trong mô hình authorized_keys local, thu hồi thường là gỡ đúng public key khỏi file/nguồn cấp quyền của đúng tài khoản. Dùng fingerprint/public material để xác định mục.

Nếu key được cấp ở nhiều server hoặc nhiều tài khoản, phải xử lý mọi nơi trong phạm vi. Xóa file .pub ở client không sửa authorization remote.

Nếu nguồn do quản lý cấu hình tạo, sửa chính nguồn đó; nếu không key có thể xuất hiện lại. Với cơ chế certificate/CA hoặc KRL, cách thu hồi và phạm vi trust khác, cần workflow tương ứng.

### Xóa khỏi agent không phải thu hồi remote

`ssh-add -d` chỉ tác động agent đang xét. `chmod` private key chỉ sửa quyền local. Đổi comment chỉ sửa nhãn. Cả ba không tự xóa public key đang được server cho phép.

Bảng thao tác và phạm vi:

| Thao tác | Điều thay đổi | Điều không tự thay đổi |
|---|---|---|
| Gỡ identity khỏi agent | Khả năng ký qua agent đó | Bản private trên đĩa và authorization server |
| Đổi passphrase | Lớp bảo vệ file được sửa | Bản bị copy trước đó và public key |
| Gỡ public key khỏi nguồn remote | Quyền cho các lần xác thực mới theo nguồn đó | Mọi phiên đã mở hoặc nguồn khác |
| Xóa private local | Bản file ở vị trí đó | Bản backup/copy và quyền remote |
| Tạo key mới | Một identity khác | Key cũ còn được cấp ở đâu |

### Kiểm tra key cũ sau thu hồi

Phép thử phải dùng kết nối mới và identity cũ tường minh, tránh reuse phiên hoặc fallback sang key khác. Nếu môi trường dùng MFA/certificate, kiểm tra theo chuỗi chính sách thực.

Một thất bại vì server unreachable không chứng minh thu hồi thành công. Cần server reachable và bằng chứng phù hợp rằng key cũ không còn được chấp nhận, đồng thời key/đường quản trị hợp lệ vẫn đạt.

Không cố thử lặp nhiều lần gây lockout; một kế hoạch kiểm chứng có log và phạm vi đủ rõ là cần thiết.

## 14. Khi private key hoặc thiết bị có thể đã bị lộ

### Trước hết xác định phạm vi

Ghi identity fingerprint, chủ sở hữu, thiết bị, các đích/tài khoản và automation có liên quan. Không đưa private key vào biên bản để chứng minh sự cố.

Nếu file private từng được đăng vào repository/ticket hoặc bị gửi trái phép, coi bản đó có thể đã bị copy. Xóa message hoặc commit hiện tại không bảo đảm các bản sao biến mất.

Không chỉ tạo lại file .pub từ cùng private key rồi gọi là đã thay khóa.

### Đổi passphrase không làm bản bị lấy thay đổi

Kẻ đã có bản private mã hóa cũ vẫn có bản đó để thử offline. Việc đổi passphrase trên file hiện tại không mã hóa lại các bản ngoài quyền kiểm soát của bạn.

Nếu identity có khả năng bị sử dụng trái phép, cần thu hồi ở nơi cấp quyền và thay bằng identity mới theo quy trình ứng cứu. Tốc độ cô lập/thu hồi phải phù hợp tác động; không chờ hoàn tất một vòng luân chuyển bình thường nếu có lạm dụng đang diễn ra.

### Thu hồi không tự kết thúc phiên đã mở

Gỡ authorized_keys ảnh hưởng các lần xác thực mới từ nguồn đó. Một session đã xác thực hoặc một multiplexed connection còn hoạt động có thể tiếp tục theo vòng đời của nó.

Xử lý session/tunnel đang mở là quyết định ứng cứu riêng: xác định đúng tài khoản, phiên và tác động trước khi chấm dứt có mục tiêu. Không kill mọi phiên người dùng khác hoặc restart toàn server theo một lệnh chung.

### Nếu workstation bị chiếm

Ngoài thay key, cần xử lý thiết bị/phiên/agent và những bí mật khác có thể bị tiếp cận. Một key mới tạo ngay trên workstation chưa sạch có thể lại bị lấy.

Việc kiểm tra log SSH và phạm vi truy cập phải qua kênh quản trị đáng tin. Bài không thay thế quy trình ứng cứu của tổ chức, nhưng làm rõ rằng key là một phần của sự cố thiết bị.

### Mất thiết bị khác quên passphrase

Mất thiết bị có thể cần thu hồi dù key có passphrase, tùy chính sách và mức độ bảo vệ. Quên passphrase mà không nghi bị lộ chủ yếu là bài toán phục hồi quyền truy cập/identity mới.

Không có một nút reset passphrase remote cho software private key. Quản trị viên server có thể cấp public key mới qua đường hợp lệ; họ không thể khôi phục bí mật cũ từ authorized_keys.

## 15. Chẩn đoán khi key chưa đăng nhập được

### Đi từ giai đoạn lỗi

```text
DNS/route/TCP tới server
       |
       v
Host key và trust
       |
       v
Identity client được offer
       |
       v
Server tìm authorization
       |
       v
Chữ ký và policy tài khoản/MFA
       |
       v
Mở shell/command/session
```

Nếu chưa tới server, việc tạo thêm key không sửa route. Nếu host key mismatch, tạo user key mới không xác minh server.

### Lỗi client không đọc được private key

Đọc đường dẫn, owner, quyền và định dạng. Một lỗi load key có thể do file sai, hỏng hoặc quyền quá mở; không gửi file vào chat để nhờ kiểm tra.

Xác nhận đang chỉ tới private key phần mềm của ca, không phải file public mẫu, thư mục hoặc file đã copy qua định dạng không đúng. OpenSSH cũng có các trường hợp dùng public key để chọn identity trong agent, nhưng đó là luồng khác với phép thử file key độc lập của bài.

Không “sửa định dạng” bằng cách xóa ngẫu nhiên dòng đầu/cuối của private key. Nếu cần conversion vì công cụ khác, dùng cơ chế được hỗ trợ và giữ nguyên bản theo chính sách.

### Key không được offer

Kiểm tra:

```bash
ssh -G ssh-lab-admin
ssh-add -l
```

Đối chiếu user, hostname, port, IdentityFile, agent và các Host/Match/include. Với log verbose, phân biệt key được cấu hình, key được thử và kết quả thực.

Không tự đổi server để chấp nhận mọi key khi client còn chưa offer đúng identity.

### Server nhận key nhưng từ chối

Các câu hỏi theo thứ tự:

| Lớp | Điều cần xác minh |
|---|---|
| Tài khoản | Đúng username và home không? |
| Authorization | Đúng public key/fingerprint ở nguồn sshd dùng không? |
| Cú pháp | Một dòng hợp lệ, không bị ngắt blob hoặc copy code fence? |
| Quyền/owner | Home, .ssh, authorized_keys và ACL phù hợp không? |
| Chính sách key | Type/signature và giới hạn source/command có phù hợp không? |
| Chính sách tài khoản | Allow/Deny, account expiry, lock hoặc điều kiện khác? |
| MFA | Key được chấp nhận một phần nhưng còn bước khác không? |

StrictModes kiểm tra mode/ownership của các file và home trước khi chấp nhận theo chính sách. Không đặt StrictModes no như cách chữa mặc định cho quyền sai. [Tài liệu StrictModes](https://man.openbsd.org/sshd_config#StrictModes).

### Log phía server

Trên Ubuntu server được phép quản trị:

```bash
sudo journalctl -b -u ssh.service --no-pager -n 160
```

Unit/log routing có thể khác theo image. Nếu không có entry, kiểm tra dịch vụ thực và nơi hệ thống ghi auth log thay vì kết luận không có yêu cầu nào tới.

Dùng thời điểm, username, địa chỉ nguồn và fingerprint khi log có để ghép với lần thử client. Không gửi toàn bộ auth log của người khác ra kênh hỗ trợ.

### Kiểm tra cấu hình hiệu lực khi cần

Người quản trị có thể dùng chế độ kiểm tra của sshd để xem cấu hình và các Match liên quan, với đúng tham số connection spec theo phiên bản.

Không chỉ grep một dòng PubkeyAuthentication rồi bỏ qua include/Match/AuthorizedKeysFile/AuthenticationMethods. Cũng không restart sshd sau mỗi phỏng đoán khi chưa có một thay đổi cấu hình rõ.

Bài không yêu cầu thay sshd_config. Nếu cần thay ở một công việc khác, kiểm tra cú pháp và giữ đường quản trị trước khi reload theo quy trình.

### Những lỗi không nên chữa bằng key mới

| Triệu chứng | Lớp ưu tiên |
|---|---|
| Timeout tới port | Mạng/listener/firewall/route |
| Connection refused | Port/listener hoặc chính sách từ chối |
| Host key changed | Xác minh server và sự kiện đổi host key |
| Too many authentication failures | Identity client/agent/config được thử |
| Wrong account sau đăng nhập | Username/client config và đích thực |
| Auth thành công nhưng không có shell | Policy shell/forced command/session |
| Publickey partial success | Chuỗi MFA hoặc AuthenticationMethods |
| Private key bị lộ | Thu hồi/phạm vi/thiết bị, không chỉ chmod |

### Không hạ bảo vệ để làm phép thử qua

Không cần các thao tác sau để hoàn thành bài:

- Tắt host key checking.
- Mở authorized_keys cho mọi người ghi.
- Gửi private key sang server.
- Bật root/password toàn server vì một enrollment chưa có đường.
- Nới mọi thuật toán hoặc tắt StrictModes.
- Xóa authorized_keys/known_hosts toàn bộ.

Mỗi thao tác có phạm vi lớn hơn lỗi đang cần xác định. Hãy dùng bằng chứng giai đoạn lỗi để sửa đúng nguyên nhân.


## 16. Giới hạn quyền của một key chuyên dụng

Đối với người dùng tương tác, quyền tài khoản là một phần chính của phạm vi truy cập. Với automation, một key chuyên dụng còn có thể được giới hạn ngay trong authorization khi môi trường hỗ trợ.

Ví dụ các khả năng cần đánh giá:

| Cơ chế | Mục đích | Giới hạn cần hiểu |
|---|---|---|
| `from=` | Giới hạn địa chỉ/nguồn nhìn từ server | NAT/bastion có thể làm IP server thấy khác máy gốc |
| `restrict` | Tắt một tập khả năng forwarding/PTY/user rc | Không tự là một danh sách lệnh được phép |
| Forced command | Buộc một thao tác cụ thể | Wrapper phải được thiết kế an toàn, không đánh giá chuỗi client tùy tiện |
| Thời hạn key/certificate | Giới hạn thời gian authorization | Phụ thuộc cơ chế/phiên bản và đồng hồ đúng |
| Tài khoản ít quyền | Hạn chế tác động của phiên | Cần cấu hình OS/filesystem/sudo phù hợp |

OpenSSH mô tả các option của authorized_keys và cách chúng kết hợp với policy. [Các giới hạn theo public key](https://man.openbsd.org/sshd#AUTHORIZED_KEYS_FILE_FORMAT).

Không thêm restrict vào key quản trị tương tác rồi ngạc nhiên vì không có PTY hoặc forwarding. Hãy thiết kế quyền theo mục đích và kiểm tra đúng thao tác cần dùng.

Bài không cung cấp một wrapper forced command tổng quát để chạy mọi chuỗi client. Nếu automation cần backup/deploy, đó là một thiết kế quyền cụ thể, không chỉ một tiền tố đặt trước key.

## 17. Bài thực hành hoàn chỉnh

### Dữ kiện cần chuẩn bị

| Mục | Dữ kiện thật của lab |
|---|---|
| Client và tài khoản local | |
| Server/port | |
| Tài khoản remote | |
| Host fingerprint từ nguồn đáng tin | |
| Đường đăng nhập/console hiện hữu | |
| Cơ chế authorization của server | |
| Tên file key mới | |
| Mục đích và thời hạn cấp quyền | |

Không cần chép private key hoặc passphrase vào bảng.

### Các mốc hoàn thành

1. Xác nhận client, owner và tên file chưa có.
2. Tạo cặp khóa mới với passphrase tương tác.
3. Kiểm tra quyền và fingerprint public key.
4. Xác minh host trust của đích.
5. Cấp đúng .pub cho đúng tài khoản qua một phương án enrollment.
6. Đối chiếu fingerprint ở nguồn authorization.
7. Thử kết nối mới bằng identity mới.
8. Nếu dùng agent, nạp đúng key có thời hạn và kiểm tra danh sách.
9. Ghi inventory cùng cách thu hồi.
10. Nếu chỉ là quyền lab tạm, gỡ đúng authorization khi kết thúc rồi kiểm chứng.

Không yêu cầu tắt password, đổi port SSH hoặc reboot để hoàn thành. Một file authorized_keys được cập nhật đúng và một phiên mới đã chứng minh identity là đủ cho mục tiêu của bài.

### Nếu thiếu điều kiện

| Điều thiếu | Kết quả có thể hoàn thành |
|---|---|
| Không có server lab | Tạo/quan sát key local và làm bài tập; chưa phân phối |
| Không có quyền enrollment | Chuẩn bị .pub/fingerprint, chuyển qua quy trình được phép |
| Chưa xác minh host key | Giữ enrollment chờ nguồn trust đúng |
| Không có phương thức cài trực tiếp | Dùng console/quản lý tập trung đã được cấp |
| Server bắt MFA | Kiểm tra key trong chuỗi MFA, không hạ policy |
| Quyền file do nền tảng quản lý | Theo cơ chế nền tảng và ghi rõ phạm vi |

Không bịa một kết quả remote chỉ vì phần local đã xong.

## 18. Bài tập tình huống

Các ca độc lập. Giải trước khi xem lời giải và không thực hiện thay đổi trên hệ thống thật chỉ để tái tạo lỗi.

### Ca A: Tên file đã có

Trên client, `id_ed25519` đang được dùng cho công việc. Người học định tạo key lab cùng tên và chấp nhận overwrite.

**Yêu cầu:** Vì sao đây không phải cách tạo key lab độc lập? Cần chọn đường dẫn thế nào?

### Ca B: Người nhận yêu cầu private key

Một người quản trị server nói cần file không có hậu tố .pub và passphrase để thêm quyền cho ops.

**Yêu cầu:** Dữ liệu nào thực sự cần được enrollment? Có nên gửi hai bí mật đó không?

### Ca C: User fingerprint đúng, host fingerprint sai

Public key người dùng đã được kiểm tra. Lần kết nối server cho fingerprint host khác nguồn inventory đáng tin.

**Yêu cầu:** User key đúng có giải quyết sai khác này không? Bước nào cần xử lý trước phân phối?

### Ca D: Cài vào sai tài khoản

Public key được thêm vào authorized_keys của root, nhưng client thử `ops@server` và bị từ chối.

**Yêu cầu:** Có đủ kết luận cặp khóa không khớp không? Cần đối chiếu phạm vi tài khoản thế nào?

### Ca E: Đăng nhập thành công nhờ phiên cũ

Sau khi cài public key mới, một lệnh ssh mở phiên qua control connection đã được xác thực trước đó bằng key cũ.

**Yêu cầu:** Lần thành công này chứng minh identity mới được dùng chưa? Phép thử cần thay đổi điều gì?

### Ca F: Có dòng offer nhưng vẫn nhập password

Verbose có dòng Offering public key cho key lab. Sau đó server từ chối key, client fallback password và đăng nhập được.

**Yêu cầu:** Có được ghi “key lab đã đạt” không? Cần theo dõi log tới mốc nào?

### Ca G: Đổi passphrase sau khi file bị copy

Private key mã hóa cũ đã có khả năng bị lấy. Người vận hành đổi passphrase trên bản local và cho rằng mọi bản copy đều không dùng được nữa.

**Yêu cầu:** Vì sao kết luận sai? Cần xử lý authorization và identity thế nào?

### Ca H: Comment giống nhau

Authorized_keys có hai public key khác nhau cùng comment `laptop-admin`. Người quản trị muốn thu hồi một thiết bị.

**Yêu cầu:** Có nên xóa mọi dòng chứa comment đó không? Dữ kiện nào phải dùng để chọn đúng key?

### Ca I: Agent còn nhiều identity khác

Bài lab kết thúc, agent đang giữ key lab và key của nhiều công việc. Người học định chạy ssh-add -D để gỡ key lab.

**Yêu cầu:** Phạm vi lệnh có lớn hơn mục tiêu không? Cách gỡ có mục tiêu là gì?

### Ca J: Gỡ key nhưng session vẫn chạy

Public key cũ đã được gỡ khỏi mọi nguồn authorization đã kiểm kê. Một session được mở từ trước vẫn còn hoạt động.

**Yêu cầu:** Điều này có tự chứng minh thu hồi cho lần đăng nhập mới thất bại không? Cần tách hai hành động nào?

### Ca K: Agent forwarding trên bastion

Người dùng chỉ cần đi qua bastion tới host đích. Họ bật ForwardAgent yes cho mọi host và copy thêm private key lên bastion “để chắc”.

**Yêu cầu:** Những quyền/bí mật nào đã được mở rộng? Có một hướng kết nối nào cần đánh giá để giữ identity ở client?

### Ca L: Key được chấp nhận một phần

Server yêu cầu publickey cùng một bước MFA. Log cho thấy key mới đạt publickey, nhưng phép thử chỉ-publickey không mở được shell.

**Yêu cầu:** Có thể kết luận key mới sai không? Tiêu chí xác minh nào phù hợp mà không hạ policy?

## 19. Tự đối chiếu lời giải

### Lời giải A

Overwrite có thể làm mất private key của identity đang phục vụ công việc và không còn là một ca độc lập.

Chọn tên mới, kiểm tra cả private/public path và dừng nếu có collision. Không tái tạo bằng tên cũ chỉ vì đó là default quen thuộc.

### Lời giải B

Enrollment thường cần public key, fingerprint, chủ sở hữu, tài khoản/đích và phê duyệt phạm vi. Private key và passphrase ở client.

Không gửi chúng để thêm authorized_keys. Nếu đã gửi trái phép, cần xử lý như một khả năng lộ identity, không chỉ xóa message hiện tại.

### Lời giải C

Không. User key trả lời quyền người dùng; host key xác minh server.

Xác định đúng host/port/thuật toán và sự kiện đổi host key qua nguồn đáng tin trước khi chấp nhận hoặc cài authorization. Không bỏ host checking để tiếp tục.

### Lời giải D

Chưa đủ kết luận key sai. Authorization được cấp theo tài khoản/cơ chế server.

Xác nhận ops, home và AuthorizedKeysFile/nguồn cấp quyền của ops. Không bật root login như một cách làm phép thử ops qua được.

### Lời giải E

Chưa. Một connection reuse có thể không thực hiện lại user authentication bằng identity mới.

Dùng kết nối mới không qua control socket cũ, chỉ rõ key và tránh fallback theo ca lab. Đối chiếu fingerprint/phương thức trong log nếu cần.

### Lời giải F

Không. Offer chỉ là client đề xuất key; thành công cuối là password trong ca.

Phải theo tới chấp nhận publickey và kết quả xác thực cuối cùng hoặc partial success theo policy. Một shell mở được chưa đủ nếu chưa biết phương thức nào đã mở nó.

### Lời giải G

Đổi passphrase chỉ mã hóa lại file bạn đang sửa. Bản mã hóa cũ đã bị copy vẫn tồn tại ngoài kiểm soát.

Cần thu hồi identity ở các nguồn authorization liên quan, tạo key mới trên thiết bị tin cậy và kiểm tra phạm vi sử dụng/session theo quy trình ứng cứu.

### Lời giải H

Comment không là identity độc nhất. Xóa theo comment có thể thu hồi nhầm thiết bị hợp lệ.

Dùng fingerprint/public material, inventory thiết bị/chủ sở hữu và đích được cấp để chọn đúng mục. Sau sửa, kiểm tra key đúng bị thu hồi và đường hợp lệ còn hoạt động.

### Lời giải I

Có. -D xóa tất cả identity trong agent đang xét.

Dùng -d với public key của lab, rồi liệt kê lại. Điều này chỉ gỡ khỏi agent, không thay việc thu hồi public key remote nếu quyền lab phải kết thúc.

### Lời giải J

Không tự chứng minh thất bại của authorization mới. Phiên đã xác thực có vòng đời riêng.

Tách việc chặn lần xác thực mới với việc xử lý session/tunnel hiện hữu. Kiểm chứng thu hồi bằng kết nối mới có kiểm soát; nếu cần chấm dứt phiên cũ, làm theo phạm vi ứng cứu được xác định.

### Lời giải K

Forwarding mở khả năng yêu cầu ký qua socket ở hop giữa; copy private key tạo thêm một bản bí mật trên bastion. Cả hai vượt nhu cầu chỉ vận chuyển kết nối nếu không có lý do riêng.

Đánh giá ProxyJump/luồng end-to-end phù hợp để identity vẫn ở client. Không bật forwarding toàn cục như mặc định cho mọi đích.

### Lời giải L

Không. Key có thể đã đạt bước publickey và server còn chờ yếu tố khác theo policy.

Ghi partial success, đúng fingerprint và hoàn thành MFA trong một phiên kiểm tra phù hợp. Không tắt MFA hoặc đổi AuthenticationMethods để làm một lệnh chỉ-publickey mở shell.

## 20. Mẫu inventory và biên bản kiểm tra

```text
Chủ sở hữu / thiết bị client:
Mục đích identity:
Loại khóa:
Tên file local (không kèm nội dung private):
Public fingerprint SHA256:
Ngày tạo:
Phương thức bảo vệ file/token:
Kho backup được phép, nếu có:
Không ghi passphrase tại đây.

Đích được cấp:
- Host / port:
- Tài khoản:
- Host trust xác minh từ đâu:
- Nguồn authorization:
- Fingerprint đã đối chiếu:
- Policy/MFA/giới hạn theo key:
- Ngày cấp / ngày hết nhu cầu:

Kiểm chứng:
- Kết nối mới hay reuse:
- Identity thực sự được dùng:
- Phương thức xác thực đạt:
- Tài khoản remote:
- Lỗi hoặc điểm chưa xác nhận:

Agent:
- Agent thuộc phiên nào:
- Identity lab được nạp:
- Thời hạn:
- Đã gỡ khỏi agent khi kết thúc hay chưa:

Vòng đời:
- Kế hoạch luân chuyển:
- Các nguồn cần thu hồi:
- Đường quản trị dự phòng:
- Kết quả thu hồi và thử phiên mới:
- Session cũ cần xử lý, nếu có:
```

Cặp khóa được quản lý tốt khi private key giữ đúng phạm vi, public key được cấp đúng đích và mỗi quyền có thể được kiểm tra, luân chuyển, thu hồi. Một lần đăng nhập thành công là một mốc; biết identity nào đã được dùng và quyền ấy tồn tại ở đâu mới hoàn thành quy trình.

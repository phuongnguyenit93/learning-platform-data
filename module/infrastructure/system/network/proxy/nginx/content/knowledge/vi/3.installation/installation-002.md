# Cài Nginx từ kho hệ điều hành và từ kho gói Nginx

## 1. Mục tiêu và phạm vi

Trong module **NETWORK_PROXY_NGINX**, Nginx là thành phần tiếp nhận HTTP/HTTPS, phục vụ nội dung web và chuyển tiếp request đến các backend. Trước khi thực hành virtual host, location, upstream, cân bằng tải, TLS/HTTPS, cache, WebSocket, gRPC, kiểm soát truy cập, giới hạn lưu lượng và logging, cần cài được một bản Nginx có nguồn gói rõ ràng, biết cách khởi động dịch vụ và kiểm chứng phiên bản đang chạy.

Bài này hướng dẫn hai phương án cài Nginx trên Linux:

1. **Kho phần mềm của hệ điều hành**: Ubuntu/Debian dùng APT; RHEL/Rocky/AlmaLinux và các bản tương thích thường dùng DNF.
2. **Kho gói chính thức của Nginx**: lấy gói do dự án Nginx phát hành, có thể chọn nhánh stable hoặc mainline tùy repository.

Các ví dụ tập trung vào hệ thống dùng systemd. Tên gói, phiên bản có sẵn, đường dẫn cấu hình và cách quản lý dịch vụ có thể khác theo bản phân phối. Hãy xác nhận đúng hệ điều hành trước khi chạy lệnh.

Sau bài học, người học có thể giải thích khác biệt giữa hai nguồn gói, chọn nguồn phù hợp, cài đặt Nginx, kiểm tra chữ ký gói và phiên bản, khởi động dịch vụ, xác minh cổng HTTP và đọc log khi cài đặt gặp lỗi.

## 2. Hai nguồn gói khác nhau như thế nào?

### 2.1. Kho của bản phân phối Linux

Nhà phân phối hệ điều hành đóng gói Nginx và đưa vào kho phần mềm của họ. Người quản trị cài và cập nhật bằng trình quản lý gói quen thuộc của hệ thống.

**Ưu điểm**

- Quy trình cài đặt và cập nhật đồng nhất với các gói hệ thống khác.
- Gói thường được tích hợp với cơ chế bảo mật, quản lý dịch vụ và chính sách của bản phân phối.
- Có thể nhận bản vá bảo mật được nhà phân phối backport mà không nhất thiết thay đổi lên phiên bản upstream mới nhất.
- Phù hợp với máy chủ ưu tiên tính nhất quán và vòng đời hỗ trợ của hệ điều hành.

**Điểm cần cân nhắc**

- Phiên bản có thể cũ hơn phiên bản Nginx upstream.
- Cách chia gói, mô-đun được biên dịch và tùy chọn mặc định phụ thuộc bản phân phối.
- Một số tính năng hoặc chỉ thị mới có thể chưa có trong phiên bản đang được cung cấp.

### 2.2. Kho gói chính thức của Nginx

Nginx cung cấp kho gói riêng cho các bản phân phối được hỗ trợ. Kho này cho phép cài các bản phát hành do dự án Nginx đóng gói, với nhánh stable hoặc mainline tùy kho và cấu hình đã chọn.

**Ưu điểm**

- Có thể tiếp cận bản phát hành upstream mới hơn kho mặc định của hệ điều hành.
- Cách đóng gói gần với hướng dẫn và vòng đời phát hành của Nginx.
- Phù hợp khi ứng dụng cần một phiên bản hoặc tính năng cụ thể đã được phát hành trong nhánh tương ứng.

**Điểm cần cân nhắc**

- Phải xác nhận bản phân phối và phiên bản hệ điều hành nằm trong danh sách hỗ trợ của kho.
- Quản trị viên cần quản lý nguồn APT/DNF, khóa ký gói và chính sách cập nhật.
- Chuyển nguồn gói có thể thay thế gói hiện có hoặc làm thay đổi mô-đun và cấu hình mặc định.

### 2.3. Stable và mainline

- **Stable** là nhánh phát hành ổn định dành cho môi trường ưu tiên tính ổn định của giao diện và thay đổi có kiểm soát.
- **Mainline** nhận các tính năng và thay đổi mới sớm hơn. Nó phù hợp khi cần tính năng mới và có quy trình kiểm thử trước khi đưa vào production.

Mainline không đồng nghĩa với bản thử nghiệm không ổn định. Tuy nhiên, việc chọn nhánh nào phải dựa trên nhu cầu tính năng, chính sách cập nhật và kết quả kiểm thử của hệ thống. Không bật đồng thời hai nguồn stable và mainline cho cùng một gói nếu chưa có chủ đích rõ ràng.

### 2.4. Chọn nguồn theo yêu cầu

| Tiêu chí | Kho hệ điều hành | Kho chính thức Nginx |
| --- | --- | --- |
| Mục tiêu | Đồng bộ với vòng đời distro | Theo bản phát hành Nginx upstream |
| Phiên bản | Có thể chậm hơn upstream | Thường cập nhật theo nhánh Nginx |
| Tích hợp hệ thống | Theo chính sách nhà phân phối | Theo cách đóng gói của Nginx |
| Vận hành | Ít nguồn bên ngoài hơn | Phải theo dõi khóa và repo riêng |
| Phù hợp khi | Ưu tiên chuẩn hóa OS và hỗ trợ distro | Cần phiên bản/tính năng cụ thể của Nginx |

Không có lựa chọn tốt nhất cho mọi hệ thống. Trước khi chọn, trả lời ba câu hỏi: phiên bản Nginx tối thiểu mà ứng dụng cần là gì, bản phân phối hỗ trợ phiên bản đó trong bao lâu, và đội vận hành đang quản lý cập nhật từ nguồn nào?

## 3. Khảo sát hệ thống trước khi cài

Đầu tiên xác định bản phân phối, phiên bản, kiến trúc CPU và trình quản lý gói:

```bash
cat /etc/os-release
uname -m
command -v apt
command -v dnf
command -v yum
```

Một số giá trị thường gặp:

- Ubuntu/Debian: dùng APT; tên mã phát hành có thể xem trong file /etc/os-release ở biến VERSION_CODENAME.
- RHEL, Rocky Linux, AlmaLinux, Fedora và nhiều bản tương thích: thường dùng DNF; một số hệ cũ còn dùng YUM.
- Kiến trúc thường là x86_64 hoặc aarch64. Phải chọn kho có gói phù hợp kiến trúc.

Kiểm tra Nginx đã tồn tại hay chưa:

```bash
nginx -v
nginx -V
systemctl status nginx
```

Lệnh có thể báo không tìm thấy nếu chưa cài. Nếu đã có Nginx, xác định nó được cài bằng gói nào và từ nguồn nào trước khi thay đổi. Không cài chồng một nguồn mới theo thói quen vì trình quản lý gói có thể nâng cấp, hạ cấp hoặc thay thế gói hiện hữu.

Trên Ubuntu/Debian, kiểm tra ứng viên gói:

```bash
apt-cache policy nginx
```

Trên hệ dùng DNF:

```bash
dnf info nginx
dnf list --showduplicates nginx
```

Các lệnh này giúp xem phiên bản và repository cung cấp gói. Nếu không thấy ứng viên, kiểm tra metadata kho, phiên bản hệ điều hành, kiến trúc và tên repository trước khi cài.

Trước khi đổi nguồn hoặc cài lại trên máy đã có cấu hình, sao lưu thư mục cấu hình và ghi nhận phiên bản đang chạy:

```bash
sudo cp -a /etc/nginx /etc/nginx.backup-before-install
nginx -v
```

Chỉ thực hiện lệnh sao lưu khi /etc/nginx đã tồn tại. Đặt bản sao lưu ở vị trí được bảo vệ và áp dụng chính sách quyền truy cập phù hợp; cấu hình có thể chứa thông tin nhạy cảm.

## 4. Cài từ kho của hệ điều hành

### 4.1. Ubuntu và Debian bằng APT

Cập nhật danh sách gói:

```bash
sudo apt update
apt-cache policy nginx
```

Đọc trường Candidate và nguồn repository trong kết quả. Sau đó cài gói:

```bash
sudo apt install nginx
```

Xác nhận phiên bản và thông tin gói:

```bash
nginx -v
nginx -V
dpkg -s nginx
```

`nginx -v` in phiên bản ngắn; `nginx -V` in thêm tham số build và các mô-đun đã biên dịch. `dpkg -s nginx` cho biết phiên bản và trạng thái của gói đã cài.

### 4.2. RHEL, Rocky Linux, AlmaLinux và hệ tương thích bằng DNF

Làm mới metadata và xem gói:

```bash
sudo dnf makecache
dnf info nginx
```

Cài đặt:

```bash
sudo dnf install nginx
```

Xác nhận:

```bash
nginx -v
nginx -V
rpm -q nginx
```

Nếu hệ điều hành cũ dùng YUM, cú pháp thường tương tự với `yum install nginx`; hãy ưu tiên trình quản lý gói được bản phân phối hỗ trợ.

### 4.3. Kiểm tra giao dịch trước khi xác nhận

Trình quản lý gói sẽ hiển thị các gói mới, gói được nâng cấp, gói bị gỡ và dung lượng thay đổi. Đọc danh sách đó trước khi xác nhận. Nếu nó đề xuất gỡ một gói web server, thay đổi nhiều thư viện hoặc thay nguồn phiên bản ngoài dự kiến, dừng lại và kiểm tra nguyên nhân.

Không dùng `apt remove`, `apt purge` hoặc `dnf remove` theo một hướng dẫn chung khi chưa biết cấu hình và gói phụ thuộc của máy. Nếu đang chuyển từ một flavor Nginx sang flavor khác, cần lập kế hoạch chuyển đổi và bảo toàn cấu hình trước.

## 5. Cài từ kho gói chính thức của Nginx

Kho chính thức chỉ nên được thêm sau khi đã xác định bản phân phối, codename/release và kiến trúc được hỗ trợ. Đọc hướng dẫn cài đặt hiện hành của Nginx cho đúng hệ điều hành tại [NGINX Linux packages](https://nginx.org/en/linux_packages.html). Cấu trúc repository và các bản phân phối hỗ trợ có thể thay đổi theo thời gian.

### 5.1. Debian và Ubuntu: thêm khóa ký gói

Cài công cụ cần thiết:

```bash
sudo apt update
sudo apt install curl gnupg2 ca-certificates
```

Tải khóa ký gói từ máy chủ chính thức:

```bash
curl -fsSLo /tmp/nginx_signing.key https://nginx.org/keys/nginx_signing.key
gpg --show-keys --with-fingerprint /tmp/nginx_signing.key
```

Đối chiếu toàn bộ fingerprint hiển thị với fingerprint được công bố trong tài liệu chính thức của Nginx qua kết nối HTTPS. Chỉ tiếp tục khi khóa đúng. Việc tải một khóa qua HTTPS tự nó chưa đủ để xác nhận khóa thuộc đúng nhà phát hành.

Sau khi xác minh, tạo keyring riêng cho repository:

```bash
gpg --dearmor < /tmp/nginx_signing.key | sudo tee /usr/share/keyrings/nginx-archive-keyring.gpg >/dev/null
sudo chmod 644 /usr/share/keyrings/nginx-archive-keyring.gpg
```

Cách dùng `signed-by` giới hạn khóa nào được phép xác thực gói từ repository này, thay vì thêm khóa vào vùng tin cậy toàn hệ thống.

### 5.2. Debian và Ubuntu: khai báo repository stable

Nạp thông tin codename của hệ thống và khai báo nguồn stable:

```bash
. /etc/os-release
echo "deb [signed-by=/usr/share/keyrings/nginx-archive-keyring.gpg] https://nginx.org/packages/$ID $VERSION_CODENAME nginx" | sudo tee /etc/apt/sources.list.d/nginx.list
```

Ví dụ trên dành cho các hệ Debian hoặc Ubuntu có ID và VERSION_CODENAME được Nginx hỗ trợ. Với Linux Mint, Ubuntu derivative hoặc hệ có codename tùy biến, không giả định rằng ID hiện tại có repository tương ứng; hãy dùng đúng hướng dẫn cho distro nền và release được Nginx hỗ trợ.

Cập nhật metadata và xem nguồn gói:

```bash
sudo apt update
apt-cache policy nginx
```

Trong kết quả, kiểm tra phiên bản ứng viên và URL repository có phải nginx.org như dự kiến hay không. Chỉ sau khi xác nhận đúng nguồn mới cài:

```bash
sudo apt install nginx
nginx -v
nginx -V
```

Nếu muốn dùng **mainline**, hãy thay đường dẫn repository stable bằng đường dẫn mainline tương ứng trong hướng dẫn chính thức, có dạng `https://nginx.org/packages/mainline/ubuntu` hoặc `https://nginx.org/packages/mainline/debian` tùy distro. Chọn đúng một nhánh cho gói Nginx và xác minh lại bằng `apt-cache policy nginx`.

### 5.3. RHEL và các hệ tương thích: thêm repository RPM

Đảm bảo có công cụ tải file và kiểm tra khóa:

```bash
sudo dnf install curl gnupg2
```

Tải khóa ký gói và xem fingerprint:

```bash
curl -fsSLo /tmp/nginx_signing.key https://nginx.org/keys/nginx_signing.key
gpg --show-keys --with-fingerprint /tmp/nginx_signing.key
```

Đối chiếu fingerprint với tài liệu chính thức của Nginx trước khi tin cậy. Sau khi xác minh, cài khóa vào vị trí dành cho khóa RPM:

```bash
sudo install -m 0644 /tmp/nginx_signing.key /etc/pki/rpm-gpg/RPM-GPG-KEY-nginx
sudo rpm --import /etc/pki/rpm-gpg/RPM-GPG-KEY-nginx
```

Tạo file repository cho hệ RHEL được hỗ trợ:

```bash
sudo tee /etc/yum.repos.d/nginx.repo >/dev/null <<'EOF'
[nginx-stable]
name=nginx stable repo
baseurl=https://nginx.org/packages/rhel/$releasever/$basearch/
gpgcheck=1
enabled=1
gpgkey=file:///etc/pki/rpm-gpg/RPM-GPG-KEY-nginx
module_hotfixes=true
EOF
```

`$releasever` và `$basearch` là biến do DNF/YUM thay thế khi truy cập repository. Ví dụ này dùng đường dẫn RHEL; với CentOS hoặc distro tương thích khác, chọn đúng nhánh repository và release theo tài liệu Nginx. Không sửa đường dẫn tùy đoán nếu repository trả về 404.

Làm mới metadata, kiểm tra nguồn và phiên bản:

```bash
sudo dnf clean metadata
sudo dnf makecache
dnf info nginx
dnf list --showduplicates nginx
```

Sau khi xác nhận đúng repository và gói, cài đặt:

```bash
sudo dnf install nginx
nginx -v
nginx -V
rpm -q nginx
```

Với **mainline**, dùng tên repository và `baseurl` mainline theo hướng dẫn chính thức, chẳng hạn đường dẫn có thành phần `/packages/mainline/`. Đảm bảo chỉ bật nhánh mong muốn cho gói Nginx. Trên các hệ RHEL có module stream trùng tên, việc lọc module có thể ảnh hưởng gói từ repository bên ngoài; đọc thông báo DNF và hướng dẫn tương ứng của bản phân phối trước khi điều chỉnh module.

### 5.4. Kiểm tra chữ ký và nguồn gói

- Với APT, tùy chọn `signed-by` gắn repository với keyring đã xác minh. Nếu `apt update` báo chữ ký không hợp lệ, khóa thiếu hoặc metadata không xác thực được, không bỏ qua lỗi bằng cách tắt kiểm tra chữ ký.
- Với RPM, `gpgcheck=1` yêu cầu xác thực chữ ký gói. Không đặt `gpgcheck=0` để làm cho quá trình cài đặt tiếp tục.
- Kiểm tra `apt-cache policy nginx`, `dnf info nginx` hoặc thông tin package đã cài để biết gói đến từ đâu.
- Không trộn nhiều repository cung cấp cùng một gói nếu chưa xác định rõ thứ tự ưu tiên và chính sách nâng cấp.

## 6. Khởi động và xác minh dịch vụ

Sau khi cài, bật dịch vụ để khởi động cùng hệ thống và khởi động ngay:

```bash
sudo systemctl enable --now nginx
systemctl status nginx --no-pager
```

Nếu lệnh báo không tìm thấy unit, kiểm tra tên gói, cách đóng gói dịch vụ và hệ thống init của bản phân phối. Trên môi trường không dùng systemd, dùng công cụ quản lý dịch vụ tương ứng.

Kiểm tra cú pháp cấu hình:

```bash
sudo nginx -t
```

Kết quả thành công thường có hai thông báo xác nhận cú pháp và kiểm tra cấu hình thành công. Nếu thất bại, đọc tên file và số dòng trong thông báo, sửa lỗi rồi chạy lại `nginx -t`. Không reload một cấu hình chưa kiểm tra.

Kiểm tra tiến trình và socket đang lắng nghe:

```bash
ps -ef | grep '[n]ginx'
sudo ss -lntp
```

Theo cấu hình mặc định, Nginx thường lắng nghe HTTP trên cổng 80. Gửi request từ chính máy chủ:

```bash
curl -i http://127.0.0.1/
```

Nếu nhận được phản hồi HTTP, đã có bằng chứng client kết nối được tới Nginx. Trang mặc định có thể trả mã `200 OK`, nhưng nội dung và trang hiển thị tùy gói, cấu hình và bản phân phối.

Nếu muốn kiểm tra từ máy khác, cần bảo đảm firewall của máy chủ, firewall mạng và security group của nhà cung cấp cloud cho phép cổng tương ứng. Chỉ mở cổng khi dịch vụ cần được truy cập từ mạng đó.

Ví dụ với UFW trên Ubuntu, nếu cần công khai HTTP:

```bash
sudo ufw status
sudo ufw allow 'Nginx HTTP'
```

Ví dụ với firewalld trên hệ RHEL:

```bash
sudo firewall-cmd --get-active-zones
sudo firewall-cmd --permanent --add-service=http
sudo firewall-cmd --reload
```

Mở HTTPS riêng khi đã cấu hình TLS và cần phục vụ cổng 443. Không mở tất cả cổng để xử lý một lỗi kết nối HTTP.

## 7. Nhận biết cấu trúc sau cài đặt

Các gói thường đặt cấu hình chính ở:

`/etc/nginx/nginx.conf`

Các thư mục và file thường gặp:

| Đường dẫn | Vai trò |
| --- | --- |
| `/etc/nginx/nginx.conf` | Cấu hình chính, khai báo các ngữ cảnh và include |
| `/etc/nginx/conf.d/` | Các file cấu hình bổ sung, thường được include từ `http` |
| `/etc/nginx/sites-available/` | Nơi lưu cấu hình site trên một số gói Debian/Ubuntu |
| `/etc/nginx/sites-enabled/` | Các site được bật bằng liên kết hoặc cơ chế include trên một số gói Debian/Ubuntu |
| `/var/log/nginx/access.log` | Access log mặc định thường gặp |
| `/var/log/nginx/error.log` | Error log mặc định thường gặp |

Không phải mọi gói đều tạo `sites-available` và `sites-enabled`. Hãy xem cấu hình thực tế thay vì giả định mọi bản phân phối giống nhau:

```bash
sudo nginx -T
```

`nginx -T` kiểm tra và in cấu hình hợp nhất, bao gồm các file được include. Đầu ra có thể chứa hostname nội bộ, đường dẫn chứng chỉ, header xác thực hoặc thông tin nhạy cảm; không đăng toàn bộ đầu ra lên nơi công khai.

Xem user worker, PID và các đường dẫn build bằng:

```bash
nginx -V
```

Tên user chạy worker có thể là `www-data`, `nginx` hoặc tên khác tùy gói. Khi cấp quyền cho thư mục web, chỉ cấp quyền đọc cần thiết cho user thực tế; tránh dùng `chmod -R 777`.

## 8. Đọc log và xử lý lỗi cài đặt thường gặp

### 8.1. Gói không tìm thấy

**Biểu hiện:** `apt install nginx` hoặc `dnf install nginx` báo không tìm thấy gói.

Kiểm tra:

- Đã chạy cập nhật metadata (`apt update`, `dnf makecache`) chưa?
- Repository có đang bật và truy cập được không?
- Release hệ điều hành và kiến trúc có được repository hỗ trợ không?
- Tên gói có đúng với bản phân phối không?

Không thêm repository của một release khác chỉ để tìm thấy gói. Gói không tương thích có thể kéo theo thư viện không phù hợp.

### 8.2. Repository trả về 404 hoặc không tải được metadata

**Biểu hiện:** `apt update` hoặc `dnf makecache` báo không tải được `InRelease`, `repomd.xml` hay metadata.

Kiểm tra `ID`, `VERSION_CODENAME`, `$releasever`, `$basearch`, URL repository và khả năng DNS/HTTPS tới máy chủ. Trên distro dẫn xuất, dùng repository của distro nền chỉ khi phiên bản đó được Nginx hỗ trợ. Sửa đúng thông tin nguồn rồi mới làm mới metadata.

### 8.3. Lỗi khóa hoặc chữ ký

**Biểu hiện:** APT báo `NO_PUBKEY`, `EXPKEYSIG` hoặc lỗi xác minh; RPM báo chữ ký không hợp lệ.

Kiểm tra nguồn tải khóa, fingerprint, quyền đọc keyring, `signed-by` hoặc `gpgkey` trong repo. Xác nhận đồng hồ hệ thống chính xác nếu chứng chỉ HTTPS báo lỗi thời gian. Không dùng tùy chọn bỏ qua xác minh hoặc tắt `gpgcheck`/kiểm tra chữ ký để vượt qua lỗi.

### 8.4. Xung đột với Nginx đã cài

**Biểu hiện:** trình quản lý gói muốn thay thế/gỡ package flavor cũ hoặc báo xung đột file.

Xem các gói Nginx đã cài, nguồn repository và kế hoạch giao dịch trước khi xác nhận. Lưu cấu hình và các file tùy chỉnh; so sánh `nginx -V` trước/sau để biết thay đổi mô-đun. Không xóa thủ công file trong `/etc/nginx` để ép cài đặt.

### 8.5. Dịch vụ không khởi động

Xem trạng thái và journal:

```bash
sudo systemctl status nginx --no-pager
sudo journalctl -u nginx -n 100 --no-pager
sudo nginx -t
```

Các nguyên nhân thường gặp gồm lỗi cú pháp, cổng 80/443 đã bị tiến trình khác chiếm, file chứng chỉ được tham chiếu nhưng không tồn tại, hoặc quyền truy cập file không phù hợp. Sửa nguyên nhân cụ thể rồi thử lại.

Kiểm tra cổng bị chiếm:

```bash
sudo ss -lntp
```

Nếu một dịch vụ khác đang dùng cổng 80, xác định dịch vụ đó có phải Apache, một proxy khác hay một instance Nginx khác. Chọn lại kiến trúc/cổng theo mục tiêu triển khai; không dừng dịch vụ đang phục vụ lưu lượng khi chưa có kế hoạch chuyển đổi.

### 8.6. Nginx chạy nhưng máy khác không truy cập được

Phân biệt ba lớp:

1. Nginx có lắng nghe trên địa chỉ/cổng mà client cần truy cập không?
2. Firewall trên máy chủ có cho phép cổng đó không?
3. Firewall mạng, NAT, security group hoặc định tuyến có cho phép kết nối không?

Dùng `curl http://127.0.0.1/` trên máy chủ trước. Nếu local thành công nhưng máy khác thất bại, kiểm tra địa chỉ bind và các lớp mạng. Không kết luận lỗi nằm ở Nginx chỉ từ việc trình duyệt client không kết nối được.

## 9. Cập nhật và quản lý vòng đời gói

Cập nhật Nginx qua cùng nguồn đã chọn để giữ nhất quán về chữ ký, dependency và chính sách hỗ trợ.

Ubuntu/Debian:

```bash
sudo apt update
apt-cache policy nginx
sudo apt upgrade nginx
```

RHEL và hệ tương thích:

```bash
sudo dnf check-update nginx
sudo dnf upgrade nginx
```

`dnf check-update` có thể trả mã thoát khác 0 khi có bản cập nhật; đọc kết quả theo quy ước của DNF. Trong môi trường production, kiểm tra changelog, tương thích cấu hình, kế hoạch bảo trì và rollback trước khi triển khai cập nhật.

Sau cập nhật, xác minh:

```bash
nginx -v
sudo nginx -t
systemctl status nginx --no-pager
curl -i http://127.0.0.1/
```

Cập nhật package không thay thế kiểm thử ứng dụng. Một cấu hình hợp lệ vẫn có thể thay đổi hành vi giữa các phiên bản hoặc sau khi mô-đun thay đổi.

Không ghim phiên bản vô thời hạn nếu không có cơ chế theo dõi và xử lý bản vá bảo mật. Nếu cần khóa phiên bản để kiểm soát triển khai, hãy ghi rõ lý do, thời hạn, người chịu trách nhiệm và lịch đánh giá lại.

## 10. Bài thực hành: cài, xác minh và so sánh hai nguồn

Thực hiện trong VM hoặc máy lab có thể khôi phục. Chọn một trong hai họ hệ điều hành: Ubuntu/Debian hoặc RHEL tương thích. Nếu cần so sánh trực tiếp hai nguồn, dùng hai VM cùng phiên bản hệ điều hành hoặc snapshot riêng để tránh trộn repository trên một máy.

**Phần A — Kho hệ điều hành**

1. Ghi lại `cat /etc/os-release` và `uname -m`.
2. Cập nhật metadata, kiểm tra ứng viên gói bằng `apt-cache policy nginx` hoặc `dnf info nginx`.
3. Cài Nginx từ kho của distro.
4. Ghi lại `nginx -v`, `nginx -V`, nguồn gói và phiên bản package.
5. Bật dịch vụ, kiểm tra `nginx -t`, trạng thái systemd, socket và `curl http://127.0.0.1/`.

**Phần B — Kho chính thức Nginx**

1. Dùng VM/snapshot riêng hoặc quy trình chuyển nguồn đã sao lưu.
2. Đối chiếu distro, codename/release và kiến trúc với danh sách hỗ trợ.
3. Tải khóa, xác minh fingerprint theo tài liệu chính thức, sau đó khai báo repository có kiểm tra chữ ký.
4. Xem phiên bản ứng viên và repository bằng công cụ của hệ điều hành.
5. Cài gói, ghi lại phiên bản, build options, trạng thái dịch vụ và kết quả request HTTP.

**Phần C — So sánh và giải thích**

| Nội dung cần ghi | Bản từ kho OS | Bản từ kho Nginx |
| --- | --- | --- |
| Phiên bản package | Ghi kết quả thực tế | Ghi kết quả thực tế |
| Repository cung cấp | Tên/URL nguồn | Tên/URL nguồn |
| Build options | Kết quả `nginx -V` | Kết quả `nginx -V` |
| Đường dẫn cấu hình | Kiểm tra `nginx -T` | Kiểm tra `nginx -T` |
| Trạng thái dịch vụ | systemd và socket | systemd và socket |
| HTTP local | Mã phản hồi và nội dung | Mã phản hồi và nội dung |
| Cách cập nhật | Lệnh và repo | Lệnh và repo |

Không điền trước kết quả giả định. Hai nguồn có thể có cùng số phiên bản nhưng build options hoặc cách đóng gói khác nhau; cần quan sát kết quả trên máy lab.

**Tiêu chí hoàn thành**

- Xác định đúng hệ điều hành, codename/release và kiến trúc.
- Giải thích được nguồn gói đang được sử dụng và lý do chọn nguồn.
- Xác minh khóa ký gói trước khi tin cậy repository Nginx.
- Cài đặt thành công, xác định phiên bản và build options.
- Dịch vụ chạy, `nginx -t` thành công và request HTTP local nhận phản hồi.
- Biết tìm journal/error log và xác định lớp gây lỗi khi client không kết nối được.

## 11. Kết nối với các bài cấu hình tiếp theo

Sau khi cài đặt, hãy giữ lại thông tin phiên bản, repository, build options và cấu trúc cấu hình của máy lab. Đây là cơ sở để hiểu vì sao một chỉ thị hoặc mô-đun có thể xuất hiện trên hệ thống này nhưng không có trên hệ thống khác.

Lộ trình tiếp theo sử dụng chính Nginx đã cài để:

- Tạo web server và virtual host với `server`/`server_name`.
- Định tuyến URI bằng `location`, `root`, `alias` và `try_files`.
- Chuyển request đến backend bằng `proxy_pass`, `upstream` và cân bằng tải.
- Cấu hình TLS/HTTPS và xác minh chứng chỉ.
- Thực hành cache, WebSocket, gRPC, kiểm soát truy cập, giới hạn lưu lượng, logging và chẩn đoán lỗi.

Khi gặp khác biệt về cú pháp, mô-đun hoặc hành vi, kiểm tra phiên bản và build options trước khi sao chép cấu hình từ một máy khác. Tài liệu cài đặt và gói chính thức: [NGINX Linux packages](https://nginx.org/en/linux_packages.html), [NGINX documentation](https://nginx.org/en/docs/).

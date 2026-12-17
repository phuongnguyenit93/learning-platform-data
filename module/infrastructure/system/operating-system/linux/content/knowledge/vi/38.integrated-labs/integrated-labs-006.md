# Xây dựng máy chủ web có SSH bằng khóa, TLS và quy tắc UFW

## 1. Mục tiêu và giới hạn của bài thực hành

Bài thuộc chương **Thực hành tổng hợp** của module `OPERATING_SYSTEM_LINUX`. Bạn sẽ kết hợp quản trị tài khoản, gói APT, dịch vụ systemd, quyền tệp, OpenSSH, Nginx và tường lửa UFW trên Ubuntu Server 24.04 LTS.

Kết quả cần đạt:

- Quản trị máy chủ bằng tài khoản thường có quyền `sudo`, đăng nhập SSH bằng khóa công khai.
- Không cho SSH đăng nhập bằng mật khẩu, tương tác bàn phím hoặc tài khoản `root`.
- Phục vụ một trang tĩnh qua HTTPS, với chứng chỉ có SAN đúng tên/IP và được máy khách xác minh bằng CA riêng của lab.
- Chỉ cho máy quản trị được chỉ định kết nối TCP 22 và 443 trên giao diện lab; không mở HTTP 80.
- Chứng minh cả truy cập hợp lệ lẫn truy cập bị từ chối, đồng thời giữ được đường phục hồi qua console.

> Đây là tài liệu để người học thực hiện trên máy ảo được phép quản trị. Các lệnh dưới đây không được tác giả chạy trên hệ thống thật. Không áp dụng nguyên trạng lên máy sản xuất, máy đang phục vụ người dùng hoặc máy có IP công khai.

### Tại sao ghép ba lớp kiểm soát?

SSH bằng khóa giải quyết **xác thực người quản trị**. TLS giải quyết **mã hóa và xác minh máy chủ web**. UFW giới hạn **máy nào được kết nối tới dịch vụ**. Một lớp không thay cho lớp còn lại: firewall cho phép TCP 443 chưa chứng minh HTTPS có chứng chỉ đúng; HTTPS hoạt động cũng chưa chứng minh SSH an toàn.

## 2. Mô hình lab cô lập

Dùng mạng ảo internal/host-only, không bridge vào mạng công cộng, không NAT port forwarding và không cấu hình chuyển tiếp cổng trên router. Host-only có thể cho máy chủ vật lý cùng tham gia mạng: vẫn phải kiểm tra phạm vi và quyền truy cập của host đó.

| Thành phần | Giá trị dùng trong bài | Vai trò |
|---|---|---|
| Máy chủ | Ubuntu Server 24.04 LTS, `10.77.0.20/24` | OpenSSH, Nginx, UFW |
| Máy quản trị | Ubuntu, `10.77.0.10/24` | SSH client, CA lab, kiểm tra HTTPS |
| Máy kiểm tra âm | Ubuntu, `10.77.0.30/24` | Không nằm trong danh sách UFW cho phép |
| Giao diện lab trên server | `enp0s8` | Ví dụ; phải thay theo kết quả thực tế |
| Tài khoản quản trị | `labadmin` | Có `sudo`, không dùng `root` qua SSH |
| Tên HTTPS | `web.lab.test` | Tên thử nghiệm, không phải tên công khai |
| Cổng được phép | TCP 22, TCP 443 | Chỉ từ `10.77.0.10` tới `10.77.0.20` |

Tên dưới `.test` dành cho thử nghiệm, không cần đăng ký tên miền công khai. Bài dùng `curl --resolve` để ánh xạ tên mà không sửa DNS hay `/etc/hosts`; xem [RFC 2606](https://www.rfc-editor.org/rfc/rfc2606).

Máy ảo có thể có thêm adapter NAT **chỉ để tải gói ra ngoài**, nhưng không được có chuyển tiếp cổng vào máy ảo. Sau khi cài gói, có thể ngắt adapter tải gói. Không dùng Docker, Kubernetes, VPN hay phần mềm tự chèn quy tắc firewall trong lab này vì chúng có thể làm đường đi gói tin khác giả định của bài.

```text
Client được phép 10.77.0.10 ── SSH 22 / HTTPS 443 ──┐
                                                   ├── Server 10.77.0.20
Client kiểm tra 10.77.0.30 ── phải bị UFW chặn ─────┘

Console hypervisor ── đường phục hồi ngoài kết nối SSH
```

### Điều kiện trước khi bắt đầu

1. Có quyền quản trị cả ba máy và mạng ảo này.
2. Server là VM lab mới, chưa có cấu hình SSH/UFW/Nginx tùy biến; có snapshot trước bài.
3. IP tĩnh đã được thiết lập và không trùng. Không đổi Netplan, IP hoặc route trong cùng phiên hardening này.
4. Có console hypervisor đăng nhập được bằng tài khoản có `sudo`. Kiểm tra `sudo -v` ngay tại console và giữ console mở đến hết bài.
5. Đồng hồ máy chủ/máy khách đúng để kiểm tra thời hạn chứng chỉ.
6. Không chép mật khẩu, khóa riêng hoặc nội dung khóa vào bài nộp.

Nếu có cấu hình hiện hữu, dừng và dùng VM sạch hoặc lập kế hoạch thay đổi riêng. Không dùng `ufw reset`, không ghi đè khóa và không xóa cấu hình chưa hiểu.

## 3. Quy ước thao tác và điểm dừng an toàn

Mỗi khối lệnh ghi rõ nơi chạy. Các địa chỉ và tên giao diện trong bài là bộ dữ liệu mẫu; nếu lab dùng bộ khác, thay nhất quán trong SSH, UFW, SAN và các phép thử. Không sao chép lệnh chứa giá trị chưa đối chiếu.

**Các cổng kiểm soát bắt buộc:**

| Trước hành động | Bằng chứng phải có |
|---|---|
| Bật UFW | Console mở, IP/giao diện đúng, đã thêm rule SSH từ máy quản trị |
| Tắt SSH bằng mật khẩu | Một phiên SSH mới đã đăng nhập thành công chỉ bằng khóa |
| Nạp lại SSH | `sshd -t` thành công, `sshd -T` cho giá trị mong muốn |
| Nạp lại Nginx | Chứng chỉ và khóa đã đúng vị trí, `nginx -t` thành công |
| Kết thúc lab | Phiên SSH mới và HTTPS xác minh được từ client cho phép; client khác bị chặn |

Không đóng console hay phiên SSH đang hoạt động chỉ vì lệnh reload không báo lỗi. Kết nối cũ có thể còn sống nhờ trạng thái kết nối, trong khi kết nối mới đã bị chặn.

## 4. Chuẩn bị server và sao lưu cấu hình

### 4.1. Kiểm tra hệ thống tại console server

```bash
cat /etc/os-release
ip -br address
ip route
timedatectl status
sudo -v
```

Xác định giao diện mang `10.77.0.20/24`. Trong các phần sau, chỉ dùng `enp0s8` nếu đúng là giao diện đó. Việc tải gói qua adapter khác không làm adapter đó trở thành giao diện được phép nhận SSH/HTTPS.

Cài công cụ quản trị trước; chưa cài web server:

```bash
sudo apt update
sudo apt install openssh-server ufw openssl
sudo systemctl enable --now ssh.service
sudo systemctl status ssh.service ssh.socket --no-pager
sudo ss -lntp
```

Ubuntu có thể dùng socket activation cho SSH. Bài giữ nguyên cổng 22 và cơ chế lắng nghe mặc định; không thay `Port` hoặc `ListenAddress`, không tự vô hiệu hóa `ssh.socket`. Kiểm tra trạng thái và socket thực tế thay vì suy từ một unit đang active.

Nếu tài khoản `labadmin` chưa tồn tại, tạo tại console và đặt mật khẩu riêng cho console/`sudo`:

```bash
sudo adduser labadmin
sudo usermod -aG sudo labadmin
```

Không tạo lại nếu đã có. Từ console đăng nhập bằng `labadmin`, chạy `id` và `sudo -v` để chứng minh quyền đã có hiệu lực. Chặn mật khẩu SSH sau này không đồng nghĩa xóa mật khẩu tài khoản hoặc vô hiệu hóa `sudo`.

### 4.2. Kiểm tra trạng thái UFW và giữ bản sao

Chạy tại console server:

```bash
sudo ufw status verbose
sudo ufw show added
sudo grep '^IPV6=' /etc/default/ufw
sudo ls -l /etc/ssh/sshd_config.d
```

Bài giả định UFW **inactive**, chưa có rule tùy biến và `IPV6=yes`. Nếu khác, dừng để đánh giá cấu hình hiện hữu. Không tắt hỗ trợ IPv6 chỉ để tránh cấu hình firewall: bài không thêm rule cho IPv6 nên kết nối IPv6 mới tới dịch vụ cũng không được mở.

Tạo thư mục sao lưu riêng; thực hiện các thay đổi server ở cùng console để giữ biến `BACKUP`:

```bash
BACKUP="/root/linux-web-lab-$(date +%Y%m%d-%H%M%S)"
sudo install -d -m 700 "$BACKUP"
sudo cp -a /etc/ssh/sshd_config /etc/ssh/sshd_config.d /etc/ufw "$BACKUP/"
printf 'Thu muc sao luu: %s\n' "$BACKUP"
```

Ghi lại tên thư mục này. Chưa ghi đè nếu `/etc/ssh/sshd_config.d/00-lab-hardening.conf` đã tồn tại: đó là dấu hiệu môi trường không còn đúng trạng thái đầu bài.

## 5. Giới hạn mạng bằng UFW trước khi mở web

### 5.1. Tạo đúng hai rule vào

Tại console server, thay `enp0s8` nếu cần:

```bash
sudo ufw default deny incoming
sudo ufw default allow outgoing
sudo ufw allow in on enp0s8 proto tcp from 10.77.0.10 to 10.77.0.20 port 22 comment 'lab admin SSH'
sudo ufw allow in on enp0s8 proto tcp from 10.77.0.10 to 10.77.0.20 port 443 comment 'lab admin HTTPS'
sudo ufw show added
```

Kiểm tra lại từng thành phần: chiều `in`, giao diện, nguồn, đích, giao thức và cổng. Không dùng `ufw allow OpenSSH`, `ufw allow 'Nginx Full'`, `ufw allow 22` hoặc `ufw allow 443` trong bài này: những cách đó rộng hơn yêu cầu nguồn cụ thể, hoặc mở cả HTTP.

Khi console còn mở và hai rule đúng, bật UFW, đọc cảnh báo rồi xác nhận:

```bash
sudo ufw enable
sudo ufw status verbose
sudo ufw status numbered
```

Kỳ vọng: trạng thái active, mặc định deny incoming/allow outgoing, chỉ hai rule vào đã nêu. UFW có thể hiển thị thêm thông tin về chính sách khác; không được có rule `Anywhere` cho 22, 80 hay 443. Chính sách này cho phép máy chủ lấy bản cập nhật ra ngoài, không phải chính sách hạn chế lưu lượng ra nghiêm ngặt.

### 5.2. Kiểm tra kết nối ban đầu từ đúng client

Tại console server, đọc fingerprint khóa host:

```bash
sudo ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub
```

Trên máy quản trị `10.77.0.10`, cài công cụ nếu thiếu:

```bash
sudo apt update
sudo apt install openssh-client curl openssl netcat-openbsd
```

Kết nối lần đầu và so fingerprint với console qua kênh độc lập:

```bash
ssh -o HostKeyAlgorithms=ssh-ed25519 labadmin@10.77.0.20
```

Chỉ chấp nhận host key nếu fingerprint trùng. Nếu có cảnh báo host key thay đổi, xác minh lại máy ảo và khóa tại console; không bỏ qua bằng `StrictHostKeyChecking=no` hoặc xóa `known_hosts` hàng loạt.

Giai đoạn chuyển tiếp này chỉ dùng mật khẩu trong mạng lab cô lập. Nếu server vốn không cho mật khẩu SSH, không bật lại chỉ để làm theo bài: dùng console để cài đúng public key vào `authorized_keys`, với chủ sở hữu `labadmin`, thư mục `.ssh` mode 700 và tệp mode 600.

## 6. Cài và kiểm chứng khóa SSH

### 6.1. Tạo khóa riêng cho lab trên máy quản trị

Không dùng lại khóa của người khác. Kiểm tra chưa có tệp cùng tên trước khi tạo; nếu đã có, chọn tên mới, không ghi đè.

```bash
ssh-keygen -t ed25519 -a 64 -f ~/.ssh/id_ed25519_linux_web_lab -C 'linux-web-lab-admin'
```

Đặt passphrase khi được hỏi. Khóa `.pub` có thể đưa lên server; tệp không có `.pub` là khóa riêng, chỉ giữ trên client. Passphrase bảo vệ tệp khóa riêng, không phải mật khẩu đăng nhập server.

Cài public key từ máy quản trị:

```bash
ssh-copy-id -i ~/.ssh/id_ed25519_linux_web_lab.pub -o HostKeyAlgorithms=ssh-ed25519 labadmin@10.77.0.20
```

Mở **terminal client thứ hai**, thử chỉ dùng public key, không cho rơi về mật khẩu SSH:

```bash
ssh -i ~/.ssh/id_ed25519_linux_web_lab \
  -o IdentitiesOnly=yes \
  -o PreferredAuthentications=publickey \
  -o PasswordAuthentication=no \
  -o KbdInteractiveAuthentication=no \
  labadmin@10.77.0.20 'id; hostname'
```

Lệnh có thể hỏi passphrase của khóa riêng ở máy khách. Đó không phải prompt mật khẩu `labadmin@10.77.0.20`. Nếu không thành công, sửa quyền/chủ sở hữu `~/.ssh` hoặc khóa trước; chưa tắt xác thực mật khẩu server.

### 6.2. Chỉ cho SSH bằng khóa

Tại console server, tạo một fragment riêng:

```bash
sudo tee /etc/ssh/sshd_config.d/00-lab-hardening.conf >/dev/null <<'SSHCONF'
PubkeyAuthentication yes
AuthenticationMethods publickey
PasswordAuthentication no
KbdInteractiveAuthentication no
PermitRootLogin no
AllowUsers labadmin
SSHCONF

sudo chmod 644 /etc/ssh/sshd_config.d/00-lab-hardening.conf
sudo /usr/sbin/sshd -t
```

`AuthenticationMethods publickey` yêu cầu phương thức khóa; hai tùy chọn mật khẩu/tương tác bàn phím bị tắt riêng. `AllowUsers labadmin` cũng giới hạn các tài khoản được phép dùng SSH trong lab; phải điều chỉnh có kế hoạch nếu hệ thống thực có nhiều quản trị viên.

Không suy cấu hình hiệu lực chỉ từ nội dung fragment. OpenSSH thường dùng giá trị nhận được đầu tiên cho một chỉ thị; vị trí `Include`, file trước đó hoặc khối `Match` có thể làm kết quả khác dự định. Kiểm tra cấu hình cho kết nối mẫu:

```bash
sudo /usr/sbin/sshd -T \
  -C user=labadmin,addr=10.77.0.10,host=client.lab.test,laddr=10.77.0.20,lport=22 \
  | grep -E '^(pubkeyauthentication|authenticationmethods|passwordauthentication|kbdinteractiveauthentication|permitrootlogin|allowusers) '
```

Kỳ vọng:

```text
pubkeyauthentication yes
authenticationmethods publickey
passwordauthentication no
kbdinteractiveauthentication no
permitrootlogin no
allowusers labadmin
```

Thứ tự dòng có thể khác. Nếu giá trị không khớp, xem cấu hình hiện có tại console, chưa reload. Nếu có `Match Host`, cần đối chiếu thêm hostname thực mà server dùng, không coi `client.lab.test` là dữ liệu DNS đã có.

Chỉ sau khi `sshd -t` thành công và giá trị hiệu lực đúng:

```bash
sudo systemctl reload ssh.service
sudo systemctl status ssh.service --no-pager
```

Lặp lại phép đăng nhập **mới** chỉ bằng public key ở mục 6.1. Giữ console và phiên hiện tại mở cho tới khi kết nối mới thành công. Tham khảo cách cấu hình Ubuntu trong [OpenSSH server](https://documentation.ubuntu.com/server/how-to/security/openssh-server/) và ý nghĩa chỉ thị trong [OpenSSH sshd_config](https://man.openbsd.org/sshd_config).

## 7. Tạo CA lab và chứng chỉ TLS đúng danh tính

### 7.1. Cài Nginx sau khi firewall đã hoạt động

Tại console server:

```bash
sudo apt install nginx
sudo cp -a /etc/nginx "$BACKUP/nginx"
sudo ls -l /etc/nginx/sites-enabled
```

Gói có thể tự khởi động Nginx với site mặc định ở cổng 80. UFW đã chặn truy cập vào cổng đó; ở bước cấu hình sẽ bỏ listener HTTP. Nếu thấy site không thuộc VM mới, dừng thay vì gỡ tùy tiện.

### 7.2. Sinh khóa web và CSR tại server

Khóa riêng của web chỉ được sinh và giữ trên server:

```bash
sudo install -d -o root -g root -m 700 /etc/nginx/tls
sudo install -d -o root -g root -m 755 /var/lib/linux-web-lab
sudo openssl genpkey -algorithm RSA -pkeyopt rsa_keygen_bits:3072 \
  -out /etc/nginx/tls/web.lab.test.key
sudo chmod 600 /etc/nginx/tls/web.lab.test.key
sudo openssl req -new -sha256 \
  -key /etc/nginx/tls/web.lab.test.key \
  -out /var/lib/linux-web-lab/web.lab.test.csr \
  -subj '/CN=web.lab.test'
sudo chmod 644 /var/lib/linux-web-lab/web.lab.test.csr
```

Thư mục khóa mode 700 ngăn người dùng khác đọc khóa ngay từ lúc sinh. Khóa web không có passphrase để Nginx khởi động không cần nhập tay; bù lại phải bảo vệ quyền tệp và quyền quản trị server. Không đưa khóa này vào Git, client hoặc báo cáo.

CSR chứa public key và yêu cầu chứng chỉ, không chứa private key. SAN sẽ được CA chỉ định tường minh khi ký, không dựa riêng vào Common Name.

### 7.3. Sinh CA riêng trên máy quản trị

Thực hiện trong một terminal client dùng cho CA; giữ thư mục này trong các lệnh tiếp theo. Nếu thư mục đã có CA của lần trước, không ghi đè: dùng thư mục mới và cập nhật đường dẫn tương ứng.

```bash
CA_DIR="$HOME/.local/share/linux-web-lab-ca"
mkdir -p "$CA_DIR"
chmod 700 "$CA_DIR"
cd "$CA_DIR"
umask 077

openssl genpkey -algorithm RSA -aes-256-cbc \
  -pkeyopt rsa_keygen_bits:3072 -out lab-root-ca.key
openssl req -x509 -new -sha256 -days 365 \
  -key lab-root-ca.key -out lab-root-ca.crt \
  -subj '/CN=Linux Web Lab Root CA' \
  -addext 'basicConstraints=critical,CA:TRUE,pathlen:0' \
  -addext 'keyUsage=critical,keyCertSign,cRLSign' \
  -addext 'subjectKeyIdentifier=hash'
```

Đặt và giữ passphrase CA. **Không chuyển `lab-root-ca.key` lên server.** CA này chỉ dùng cho lab, không phải CA công khai và không tự được trình duyệt tin cậy. Chứng chỉ gốc là công khai; khóa riêng CA là bí mật có quyền cấp danh tính trong phạm vi lab.

Lấy CSR về client bằng SSH đã harden:

```bash
scp -i ~/.ssh/id_ed25519_linux_web_lab -o IdentitiesOnly=yes \
  labadmin@10.77.0.20:/var/lib/linux-web-lab/web.lab.test.csr .
openssl req -in web.lab.test.csr -noout -verify -text
```

Tạo extension của chứng chỉ máy chủ:

```bash
cat >web.lab.test.ext <<'TLSEXT'
basicConstraints=critical,CA:FALSE
keyUsage=critical,digitalSignature,keyEncipherment
extendedKeyUsage=serverAuth
subjectAltName=DNS:web.lab.test,IP:10.77.0.20
subjectKeyIdentifier=hash
authorityKeyIdentifier=keyid,issuer
TLSEXT

openssl x509 -req -in web.lab.test.csr \
  -CA lab-root-ca.crt -CAkey lab-root-ca.key -CAcreateserial \
  -out web.lab.test.crt -days 30 -sha256 -extfile web.lab.test.ext
openssl verify -CAfile lab-root-ca.crt -purpose sslserver \
  -verify_hostname web.lab.test web.lab.test.crt
openssl x509 -in web.lab.test.crt -noout -subject -issuer -dates -ext subjectAltName
```

Kỳ vọng xác minh `OK`, SAN có cả `DNS:web.lab.test` và IP đã chọn. Thời hạn 30 ngày là chủ ý của lab, không phải cơ chế tự gia hạn. Nếu đổi IP hoặc tên, phải cấp lại chứng chỉ với SAN mới, không bỏ kiểm tra danh tính.

Chuyển **chỉ chứng chỉ web** lên server:

```bash
scp -i ~/.ssh/id_ed25519_linux_web_lab -o IdentitiesOnly=yes \
  web.lab.test.crt labadmin@10.77.0.20:~/web.lab.test.crt
```

Tại console server:

```bash
sudo install -o root -g root -m 644 \
  /home/labadmin/web.lab.test.crt /etc/nginx/tls/web.lab.test.crt
```

Không cần gửi CA key hay cài CA root lên server để Nginx phục vụ chứng chỉ này. Với mô hình root ký trực tiếp leaf của bài, Nginx phục vụ chứng chỉ leaf; client giữ root để xác minh. Hệ thống có intermediate CA cần phục vụ chuỗi trung gian phù hợp.

Các tùy chọn cấp chứng chỉ và kiểm tra dựa trên tài liệu chính thức [OpenSSL req](https://docs.openssl.org/3.0/man1/openssl-req/), [OpenSSL x509](https://docs.openssl.org/3.0/man1/openssl-x509/) và [OpenSSL verify](https://docs.openssl.org/3.0/man1/openssl-verify/).

## 8. Cấu hình Nginx chỉ phục vụ HTTPS trong mạng lab

Tại console server, tạo nội dung tĩnh không cho Nginx worker ghi:

```bash
sudo install -d -o root -g root -m 755 /var/www/web.lab.test
printf '%s\n' '<!doctype html><html lang="vi"><meta charset="utf-8"><title>Linux lab</title><h1>Linux web lab: HTTPS OK</h1></html>' \
  | sudo tee /var/www/web.lab.test/index.html >/dev/null
sudo chmod 644 /var/www/web.lab.test/index.html
```

Tạo site mới, chỉ khi tệp đích chưa tồn tại:

```bash
sudo tee /etc/nginx/sites-available/web.lab.test >/dev/null <<'NGINX'
server {
    listen 10.77.0.20:443 ssl;
    server_name web.lab.test;

    root /var/www/web.lab.test;
    index index.html;

    ssl_certificate /etc/nginx/tls/web.lab.test.crt;
    ssl_certificate_key /etc/nginx/tls/web.lab.test.key;
    ssl_protocols TLSv1.2 TLSv1.3;

    access_log /var/log/nginx/web.lab.test.access.log;
    error_log /var/log/nginx/web.lab.test.error.log;

    location / {
        try_files $uri $uri/ =404;
    }
}
NGINX

sudo ln -s /etc/nginx/sites-available/web.lab.test /etc/nginx/sites-enabled/web.lab.test
```

Đã kiểm tra đây là VM mới và `/etc/nginx/sites-enabled/default` là symlink site mặc định của gói thì gỡ **liên kết**, không xóa file nguồn:

```bash
sudo unlink /etc/nginx/sites-enabled/default
sudo nginx -t
```

Nếu không có symlink đó, bỏ qua lệnh `unlink`; nếu là site khác hoặc file thường, dừng để xác minh. Khi `nginx -t` báo thành công, mới nạp cấu hình:

```bash
sudo systemctl enable --now nginx.service
sudo systemctl reload nginx.service
sudo systemctl status nginx.service --no-pager
sudo ss -lntp
```

Kỳ vọng Nginx lắng nghe `10.77.0.20:443`, không còn listener Nginx ở `:80`. SSH có thể lắng nghe trên nhiều địa chỉ theo mặc định, nhưng UFW chỉ nhận kết nối mới từ nguồn/giao diện được phép. Hai lớp bind và firewall khác nhau.

Không thêm redirect HTTP sang HTTPS vì redirect vẫn cần mở cổng 80. Bài chủ ý không mở 80 và không dùng HTTP-01/CA công khai. Cũng chưa bật HSTS để tránh lưu chính sách lâu dài trong một lab dùng CA riêng.

Cấu hình TLS tham chiếu [Nginx: Configuring HTTPS servers](https://nginx.org/en/docs/http/configuring_https_servers.html) và [ngx_http_ssl_module](https://nginx.org/en/docs/http/ngx_http_ssl_module.html).

## 9. Ma trận kiểm chứng cuối bài

Thực hiện từ các máy khách đã chỉ định, không chỉ chạy `curl localhost` ở server. Dùng kết nối mới cho mỗi phép thử, chỉ nhắm hai cổng dịch vụ và cổng HTTP của chính VM lab này, không quét mạng khác.

| Máy thực hiện | Phép thử | Kết quả mong muốn | Lớp được kiểm tra |
|---|---|---|---|
| `10.77.0.10` | SSH bằng đúng private key | Đăng nhập thành công | UFW + SSH public key |
| `10.77.0.10` | SSH không dùng public key | Bị từ chối xác thực | SSH, không phải firewall |
| `10.77.0.10` | HTTPS đúng tên và đúng CA | HTTP 200, đúng trang | UFW + Nginx + TLS |
| `10.77.0.10` | HTTPS đúng tên, không chỉ định CA lab | Lỗi tin cậy nếu máy chưa cài CA lab | TLS trust |
| `10.77.0.10` | HTTP cổng 80 | Không lấy được trang/redirect | Không mở HTTP |
| `10.77.0.30` | TCP 22 và TCP 443 | Không thiết lập kết nối | Giới hạn nguồn UFW |

### 9.1. SSH hợp lệ và SSH sai phương thức

Trên client được phép, lặp lại lệnh chỉ dùng public key ở mục 6.1. Sau đó thử kết nối mới không cho dùng khóa:

```bash
ssh -o PubkeyAuthentication=no \
  -o PreferredAuthentications=password,keyboard-interactive \
  -o NumberOfPasswordPrompts=0 \
  labadmin@10.77.0.20
```

Kỳ vọng bị từ chối, không có shell. Thông báo thường có `Permission denied (publickey)`. Đối chiếu thêm `sshd -T`: một lần thất bại do client thiếu khóa không tự chứng minh mọi cấu hình server đều đúng.

### 9.2. HTTPS có kiểm tra CA và hostname

Trên client được phép, dùng đường dẫn CA đã tạo; `--noproxy '*'` đảm bảo phép thử không đi qua proxy:

```bash
curl --noproxy '*' --connect-timeout 5 \
  --cacert "$HOME/.local/share/linux-web-lab-ca/lab-root-ca.crt" \
  --resolve web.lab.test:443:10.77.0.20 \
  --fail-with-body --show-error -i https://web.lab.test/
```

Kỳ vọng HTTP 200 và chuỗi `Linux web lab: HTTPS OK`. `--resolve` đổi nơi kết nối nhưng giữ URL hostname, SNI và hostname được xác minh là `web.lab.test`. Không dùng `curl -k`/`--insecure`: cách đó bỏ qua kiểm tra chứng chỉ và làm mất một tiêu chí của bài.

Kiểm tra thêm bằng OpenSSL trên client:

```bash
openssl s_client -connect 10.77.0.20:443 \
  -servername web.lab.test -verify_hostname web.lab.test \
  -CAfile "$HOME/.local/share/linux-web-lab-ca/lab-root-ca.crt" \
  -verify_return_error </dev/null
```

Đối chiếu chuỗi CA, phiên TLS thương lượng và `Verify return code: 0 (ok)`. Chỉ thấy một phiên TLS mã hóa là chưa đủ nếu xác minh thất bại. Tài liệu: [OpenSSL s_client](https://docs.openssl.org/3.0/man1/openssl-s_client/) và [curl manual](https://curl.se/docs/manpage.html).

Trên client sạch chưa cài CA lab, thử bỏ `--cacert` trong lệnh curl. Kỳ vọng lỗi CA không được tin cậy. Nếu máy đã tin CA này từ trước, phép thử đó không còn là kiểm tra âm hợp lệ; ghi rõ điều kiện thay vì kết luận sai.

### 9.3. Cổng không được mở và nguồn không được phép

Từ client được phép:

```bash
curl --noproxy '*' --connect-timeout 3 --max-time 5 http://10.77.0.20/
```

Không nhận được trang HTTP hoặc redirect. Tại server, dùng `ss -lntp` xác nhận không còn listener Nginx cổng 80; kết quả client một mình không cho biết là firewall chặn hay không có dịch vụ.

Trên máy kiểm tra `10.77.0.30`, có `netcat-openbsd`:

```bash
ip -br address
ip route get 10.77.0.20
nc -vz -w 3 10.77.0.20 22
nc -vz -w 3 10.77.0.20 443
```

Kỳ vọng hai kết nối không thành công, thường timeout do chính sách drop. Nếu thành công, chưa đạt yêu cầu: kiểm tra IP nguồn thực tế, adapter/gateway/NAT, rule rộng và phần mềm khác sửa firewall. Một timeout cũng có thể do sai route hoặc server tắt; phải đối chiếu phép thử thành công từ `10.77.0.10` và trạng thái server trước khi quy nguyên nhân cho UFW. Trong mô hình này, địa chỉ nguồn phải đến server nguyên vẹn, không bị NAT thành địa chỉ được phép.

### 9.4. Bằng chứng tại server

```bash
sudo ufw status verbose
sudo ufw status numbered
sudo /usr/sbin/sshd -t
sudo nginx -t
sudo ss -lntp
sudo journalctl -u ssh.service -u nginx.service --since '15 minutes ago' --no-pager
sudo tail -n 20 /var/log/nginx/web.lab.test.access.log
```

Nhật ký truy cập web phải phản ánh request hợp lệ. Muốn xem log gói bị chặn, có thể bật `sudo ufw logging low` rồi đối chiếu kernel log; log có giới hạn tần suất nên không phải gói nào cũng có một dòng. Không thay đổi rule để làm bài kiểm tra trông như thành công.

## 10. Chẩn đoán theo triệu chứng

| Triệu chứng | Khoanh vùng | Hành động ưu tiên |
|---|---|---|
| SSH timeout từ client được phép | Mạng/UFW trước xác thực | Xem IP, route, giao diện và rule tại console; dùng kết nối mới |
| SSH `Connection refused` | Không có listener hoặc bị reject | Xem `ss`, trạng thái `ssh.service`/`ssh.socket` và log |
| SSH `Permission denied (publickey)` với đúng key | Xác thực/tài khoản/quyền tệp | Dùng `ssh -vv`, kiểm tra public key, chủ sở hữu `.ssh`, `AllowUsers`, `sshd -T` |
| SSH bằng khóa được nhưng `sudo` lỗi | Quyền tài khoản, không phải TLS/UFW | Xem nhóm `sudo`, đăng nhập mới, xác minh mật khẩu tài khoản tại console |
| `nginx -t` không đọc được key | Đường dẫn/quyền/định dạng | Kiểm tra bằng `sudo`, giữ key root-only; không sửa thành mode 777 |
| Nginx báo key không khớp certificate | Leaf thuộc khóa khác | So sánh public key của leaf với key server; ký lại đúng CSR |
| HTTPS `unable to get local issuer certificate` | Trust/chain | Chỉ định đúng CA bằng `--cacert`, kiểm tra issuer và chuỗi |
| HTTPS hostname mismatch | SAN/URL không khớp | Dùng đúng URL/SNI hoặc cấp lại SAN; không dùng `-k` |
| Certificate not yet valid/expired | Thời gian/thời hạn | Xem `timedatectl`, `openssl x509 -dates`; chỉnh thời gian hoặc cấp lại |
| HTTPS 403/404 | Nội dung/quyền/root/location | Xem `error_log`, đường dẫn `root`, quyền đọc và `try_files` |
| Client bị cấm vẫn vào được | Rule hoặc đường đi gói ngoài giả định | Dừng đánh giá hoàn thành, xem nguồn thực tế và rule do phần mềm khác tạo |

Có thể so public key tại console server khi nghi leaf không khớp khóa:

```bash
sudo openssl x509 -in /etc/nginx/tls/web.lab.test.crt -pubkey -noout \
  | openssl pkey -pubin -outform DER | sha256sum
sudo openssl pkey -in /etc/nginx/tls/web.lab.test.key -pubout -outform DER \
  | sha256sum
```

Hai digest phải bằng nhau. Không xuất nội dung private key để so sánh. Dùng `ssh -vv` chỉ cho việc chẩn đoán và che thông tin nhận dạng cần thiết trước khi chia sẻ log.

## 11. Phục hồi mà không tự khóa mình ngoài hệ thống

Ưu tiên sửa qua **console hypervisor**, không qua phiên SSH duy nhất còn sống.

### Sai cấu hình SSH

Nếu lỗi xuất phát từ fragment vừa thêm, tại console chuyển fragment đó ra ngoài thư mục được include, dùng đúng thư mục backup đã ghi lại:

```bash
sudo mv /etc/ssh/sshd_config.d/00-lab-hardening.conf "$BACKUP/00-lab-hardening.conf.disabled"
sudo /usr/sbin/sshd -t
```

Chỉ reload khi kiểm tra thành công:

```bash
sudo systemctl reload ssh.service
```

Điều này trả về cấu hình trước fragment, có thể cho phép lại mật khẩu trong VM mới. Chỉ dùng tạm trong mạng cô lập, sửa nguyên nhân rồi áp dụng lại yêu cầu hardening và kiểm tra phiên mới. Không mở root SSH để chữa lỗi.

### Sai rule UFW

Tại console, xác minh IP/giao diện rồi bổ sung **rule nguồn cụ thể đúng** trước khi xóa rule sai. Khi xóa theo số, liệt kê lại sau mỗi lần xóa vì số thứ tự thay đổi. Không thêm `allow from any` để “thử cho nhanh”.

Chỉ khi thực sự cần để phục hồi, tại console và sau khi xác nhận VM vẫn hoàn toàn cô lập, có thể `sudo ufw disable` tạm thời. Đây không phải cách sửa mặc định; phải dựng lại hai rule đúng, bật lại UFW và kiểm tra từ cả hai client trước khi coi lab phục hồi. Không làm việc này trên mạng công cộng.

### Lỗi web/TLS

Giữ UFW, có thể `sudo systemctl stop nginx.service` trong lúc sửa. Kiểm tra khóa/chứng chỉ và cấu hình trước khi start/reload. Không giải quyết bằng cách mở HTTP 80, hạ kiểm tra TLS hoặc phát tán CA key. Nếu cấu hình đã lệch nhiều, khôi phục snapshot lab qua hypervisor và làm lại; bản sao `/etc/nginx` phục vụ đối chiếu, không chép đè mù toàn bộ cấu hình.

## 12. Bài nộp và tiêu chí tự đối chiếu

### Phần người học thực hiện

Nộp báo cáo ngắn gồm:

1. Sơ đồ lab, IP nguồn/đích, tên giao diện và xác nhận không có bridge/port forwarding công khai.
2. Fingerprint public key SSH và chứng chỉ web; không nộp khóa riêng hoặc passphrase.
3. Cấu hình SSH hiệu lực cho `labadmin`, kết quả `sshd -t`.
4. Hai rule UFW và kết quả thử từ hai client.
5. Site Nginx đã bật, kết quả `nginx -t`, listener và phép thử HTTPS không dùng `-k`.
6. SAN, issuer, thời hạn chứng chỉ; vị trí quản lý CA ở client, không có CA private key trên server.
7. Các lỗi đã gặp, lớp gây lỗi và thao tác phục hồi.

### Phần tự đối chiếu sau khi làm

Lab chỉ đạt khi đồng thời có:

- [ ] Console dự phòng đã được thử, snapshot và bản sao cấu hình có thể tìm lại.
- [ ] SSH mới bằng khóa vào được từ `10.77.0.10`; mật khẩu/tương tác bàn phím bị tắt; root SSH bị cấm trong cấu hình hiệu lực.
- [ ] UFW active, không có rule rộng hoặc rule cổng 80; 22/443 chỉ cho đúng nguồn/giao diện/đích.
- [ ] Nginx chỉ mở HTTPS trong cấu hình của bài, nội dung không cho worker ghi và private key root-only.
- [ ] TLS xác minh được cả CA và hostname, có SAN đúng và còn hạn.
- [ ] Client `10.77.0.30` không kết nối được 22/443 trong khi client được phép vẫn truy cập được.
- [ ] Không có khóa riêng trong log/báo cáo/Git và không có dịch vụ được đưa ra Internet.

Sau khi lưu bằng chứng và snapshot trạng thái đạt, có thể khởi động lại VM qua console rồi lặp lại kiểm tra SSH mới, HTTPS và UFW để xác nhận cấu hình tồn tại sau reboot. Không reboot chỉ để “thử sửa” khi chưa có đường phục hồi.

## 13. Vận hành sau lab và tài liệu tham khảo

CA riêng ngắn hạn giúp lab không cần phơi dịch vụ ra Internet. Đưa dịch vụ thật vào vận hành cần kế hoạch riêng cho tên miền, cấp/gia hạn chứng chỉ, quyền truy cập người dùng, sao lưu, cập nhật bảo mật, log và khôi phục. Không chuyển trực tiếp cấu hình host-only này sang production.

Khi kết thúc, tắt các VM không còn dùng; giữ hoặc hủy CA lab theo chính sách của bạn. Nếu từng tự cài root CA vào trust store ngoài các bước của bài, phải gỡ khi không còn dùng. Bài này chỉ truyền CA qua tùy chọn của curl/OpenSSL nên không thay trust store toàn hệ thống.

Tài liệu gốc để đối chiếu theo phiên bản gói đang dùng:

- [Ubuntu Server: OpenSSH server](https://documentation.ubuntu.com/server/how-to/security/openssh-server/): cài đặt, cấu hình và kiểm tra trước khi restart/reload.
- [Ubuntu Server: Firewall](https://documentation.ubuntu.com/server/how-to/security/firewalls/): quản lý UFW và quy tắc nguồn/cổng.
- [OpenSSH: sshd_config](https://man.openbsd.org/sshd_config): `AuthenticationMethods`, `PasswordAuthentication`, `KbdInteractiveAuthentication`, `PermitRootLogin`, `AllowUsers` và xử lý cấu hình.
- [Nginx: HTTPS servers](https://nginx.org/en/docs/http/configuring_https_servers.html), [SSL module](https://nginx.org/en/docs/http/ngx_http_ssl_module.html): certificate, private key và giao thức TLS.
- [OpenSSL 3.0 documentation](https://docs.openssl.org/3.0/): công cụ sinh khóa, CSR, ký và xác minh chứng chỉ phù hợp nền Ubuntu 24.04.
- [curl manual](https://curl.se/docs/manpage.html): `--cacert`, `--resolve`, proxy và lỗi xác minh.

Có thể tra thêm tài liệu theo đúng gói cài trên VM bằng `man sshd_config`, `man ufw` và `man nginx`. Kết quả mong muốn trong bài là tiêu chí để người học kiểm chứng, không phải biên bản một lần chạy thực tế.

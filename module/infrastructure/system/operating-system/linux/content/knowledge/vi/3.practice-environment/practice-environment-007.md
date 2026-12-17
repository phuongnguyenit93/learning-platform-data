# Tạo máy Ubuntu Server không giao diện và kết nối từ máy trạm

Ubuntu Server không cần desktop để quản trị: người học có thể cài hệ thống qua console rồi dùng SSH từ máy trạm để chạy lệnh, quản lý gói và đọc log. Một môi trường tốt phải xác định rõ **đang thao tác ở máy nào, kết nối đến đâu và dùng console nào để khôi phục khi mạng hoặc SSH gặp lỗi**.

Bài học thuộc chương Môi trường thực hành. Quy trình chính tạo một Ubuntu Server VM và kết nối từ chính máy trạm đang chạy VM. VirtualBox với NAT và chuyển tiếp cổng được dùng làm ví dụ cụ thể; phần cuối giải thích cách ánh xạ khi dùng một nền tảng hoặc máy trạm khác. Không cài môi trường đồ họa vào guest trong bài này.

## 1. Mục tiêu và mô hình lab

Sau bài học, người học cần có:

- Một VM Ubuntu Server khởi động từ đĩa ảo, có tài khoản quản trị thường dùng `sudo`.
- SSH server hoạt động trên guest và có một đường truy cập xác định từ máy trạm.
- Fingerprint host key đã được đối chiếu qua console trước khi tin cậy lần đầu.
- Khả năng đăng nhập, truyền tệp mẫu và kết nối lại sau reboot.
- Một ghi chép cấu hình đủ để người học tìm đúng VM và khôi phục truy cập.

### Mô hình chính

```text
Máy trạm / host
  SSH client -> 127.0.0.1:2222
                    |
          NAT port forwarding của VM
                    |
            Ubuntu Server guest :22
            tài khoản: labadmin
            hostname: ubuntu-lab-01
```

Trong mô hình này, máy trạm và host là cùng một máy. `127.0.0.1` trong lệnh trên host là loopback của host; nó không phải địa chỉ IP của guest.

| Thông số lab | Giá trị dùng trong ví dụ |
| --- | --- |
| Tên VM ở hypervisor | `ubuntu-server-lab` |
| Hostname bên trong Ubuntu | `ubuntu-lab-01` |
| Tài khoản guest | `labadmin` |
| Mạng VM | NAT thông thường trên adapter thứ nhất |
| Địa chỉ bind forwarding trên host | `127.0.0.1` |
| Cổng host | TCP `2222` |
| Cổng SSH guest | TCP `22` |
| Ảnh ví dụ | Ubuntu Server 24.04 LTS amd64 cho host x86_64 phù hợp |

Tên VM và hostname là hai giá trị khác nhau. Có thể đổi các giá trị mẫu nhưng phải ghi nhất quán. Không dùng ảnh amd64 trên host ARM chỉ vì cả hai đều 64-bit; cần ảnh và hypervisor hỗ trợ đúng kiến trúc.

## 2. Chuẩn bị trước khi tạo máy

### 2.1. Tài nguyên và công cụ

Cấu hình khởi đầu cho VM trong bài: **2 vCPU, 4 GiB RAM, đĩa ảo 30–40 GiB** trên host có đủ tài nguyên. Đây là cấu hình lab để làm việc thuận tiện, không phải mức tối thiểu chính thức cho mọi cách cài Server.

Cần chừa RAM cho host, trình duyệt và hypervisor; đĩa thật phải đủ cho đĩa ảo tăng, ISO và mốc khôi phục. Nếu không đủ, điều chỉnh môi trường dựa trên yêu cầu phiên bản và công việc, không cấp toàn bộ tài nguyên host cho VM.

Trước khi bắt đầu:

1. Hypervisor đã được cài và xác minh dùng được khả năng ảo hóa phù hợp.
2. Host có OpenSSH client hoặc một SSH client tương đương.
3. Có Ubuntu Server ISO từ nguồn chính thức, đúng phiên bản và kiến trúc.
4. Có chỗ lưu riêng cho VM cùng ghi chép lab.
5. Có thể mở console VM từ hypervisor; giữ đường truy cập này trong suốt lần thiết lập đầu tiên.

### 2.2. Tải và kiểm tra ảnh

Tải **server install image**, không nhầm Desktop ISO hoặc một root filesystem container. [Hướng dẫn cài Ubuntu Server](https://ubuntu.com/server/docs/installation/) chỉ ra loại ảnh và quy trình cài cơ bản.

Đối chiếu checksum của ISO với thông tin phát hành từ nguồn chính thức theo hướng dẫn của bản được chọn. Khi cần xác minh nguồn phát hành, cần cả kênh tin cậy và cơ chế kiểm tra chữ ký phù hợp; chỉ tính hash của tệp vừa tải chưa đủ để xác nhận người phát hành.

Ảnh cài đặt ISO khác cloud image: ISO đưa người học qua trình cài; cloud image thường được khởi tạo bằng quy trình riêng như metadata và cloud-init. Không dùng các bước cài tương tác dưới đây để suy rằng mọi cloud image đều có mật khẩu đăng nhập mặc định.

## 3. Tạo VM và mạng NAT

### 3.1. Tạo phần cứng ảo

Trong hypervisor:

1. Tạo VM tên `ubuntu-server-lab`.
2. Chọn kiểu Linux/Ubuntu và kiến trúc phù hợp.
3. Cấp RAM, vCPU và tạo **đĩa ảo mới dành riêng cho lab**.
4. Gắn Ubuntu Server ISO vào ổ quang ảo.
5. Đặt adapter mạng thứ nhất ở NAT, bảo đảm cáp ảo/kết nối adapter được bật.
6. Nếu wizard có cài tự động nhưng mục tiêu là học từng màn hình, chọn cách cài thủ công hoặc bỏ unattended installation theo giao diện phiên bản đó.

Không gắn trực tiếp ổ vật lý đang chứa dữ liệu cá nhân vào VM cho bài cài đặt. Bước chọn toàn bộ đĩa trong installer bên dưới chỉ được áp dụng cho đúng **đĩa ảo lab**.

### 3.2. Tạo quy tắc chuyển tiếp cổng

Trong phần NAT port forwarding của adapter thứ nhất, tạo:

| Trường | Giá trị |
| --- | --- |
| Name | `lab-ssh` |
| Protocol | TCP |
| Host IP | `127.0.0.1` |
| Host Port | `2222` |
| Guest IP | Để trống khi NAT thông thường của công cụ hỗ trợ tự chuyển tới guest; hoặc dùng đúng IP guest được yêu cầu |
| Guest Port | `22` |

Với VirtualBox, mô hình NAT có chức năng chuyển tiếp cổng; [tài liệu Virtual Networking](https://docs.oracle.com/en/virtualization/virtualbox/7.2/user/networkingdetails.html) mô tả trường hợp chuyển localhost:2222 tới guest:22.

Bind `127.0.0.1` phục vụ kết nối từ chính host. Để trống Host IP có thể khiến công cụ nghe trên nhiều interface host, mở phạm vi truy cập rộng hơn dự kiến. Bài này không cần quy tắc ở router Internet.

Nếu TCP 2222 đã được dùng, chọn một cổng host trống khác và sửa mọi lệnh client tương ứng. Hai VM không thể cùng chiếm một địa chỉ host và cổng host theo cùng giao thức.

### 3.3. Hiểu hai chiều kết nối

NAT giúp guest tạo kết nối ra ngoài qua host khi mạng host hoạt động và chính sách cho phép. Nó không tự tạo một địa chỉ guest mà mọi máy LAN truy cập trực tiếp được.

Một số hypervisor có mạng NAT kèm khả năng host truy cập IP guest trực tiếp; một số cấu hình NAT lại cần forwarding như ví dụ. Vì vậy, phải đọc mô hình của công cụ thay vì dùng một quy tắc NAT cho mọi sản phẩm.

## 4. Cài Ubuntu Server qua console

Tên và thứ tự màn hình có thể khác theo phiên bản installer; dùng [tài liệu Subiquity từng màn hình](https://canonical-subiquity.readthedocs-hosted.com/en/latest/tutorial/screen-by-screen.html) để đối chiếu.

### 4.1. Các lựa chọn ban đầu

- Chọn ngôn ngữ và layout bàn phím phù hợp. Thử những ký tự cần thiết vì mật khẩu sẽ nhập theo layout này.
- Nếu có lựa chọn Server thông thường và phiên bản giảm gói, chọn Server thông thường để thuận tiện tra cứu và chẩn đoán trong lab.
- Nếu installer có bản cập nhật, quyết định theo điều kiện mạng và tài liệu của phiên bản; giữ ghi chép về phiên bản ảnh ban đầu.
- Với mạng NAT đã chuẩn bị, để interface lấy địa chỉ bằng DHCP cho lần cài đầu tiên.
- Không nhập proxy hoặc mirror tùy ý nếu môi trường không yêu cầu.

Nếu không có mạng, có thể có những đường cài vẫn tiếp tục được, nhưng mục tiêu cuối bài cần SSH và khả năng lấy gói. Trước khi chuyển sang thao tác gói qua mạng, phải giải quyết đúng vấn đề kết nối.

### 4.2. Chọn đĩa đúng phạm vi

Trong màn hình lưu trữ, đối chiếu dung lượng với đĩa ảo vừa tạo. Chỉ chọn toàn bộ đĩa nếu đó là đĩa ảo dành riêng cho lab và không có dữ liệu phải giữ.

Đọc bản tóm tắt những phân vùng sẽ bị thay đổi trước khi xác nhận. Không chọn theo vị trí dòng đầu tiên nếu không nhận diện được đĩa. Nếu thấy thiết bị hoặc dung lượng không khớp cấu hình VM, quay lại kiểm tra phần cứng ảo.

Có thể dùng sơ đồ phân vùng do installer đề xuất khi phù hợp bài. Tùy chọn mã hóa đĩa có thể yêu cầu người dùng mở khóa qua console khi boot; cân nhắc đặc điểm đó nếu muốn VM khởi động không cần can thiệp. Không nhập passphrase riêng tư vào ghi chép công khai của lab.

### 4.3. Tạo danh tính hệ thống

Nhập:

- Hostname: `ubuntu-lab-01`.
- Username: `labadmin`.
- Mật khẩu riêng cho lab, không dùng lại mật khẩu của dịch vụ khác.

Tài khoản này dùng để đăng nhập thường và chạy thao tác quản trị qua `sudo`. Không cần cho phép đăng nhập SSH trực tiếp bằng root để hoàn thành bài.

### 4.4. Cài OpenSSH server ngay trong installer

Ở phần SSH setup, chọn cài **OpenSSH server**. Hai hướng hợp lệ:

- Đã chuẩn bị public key: đưa khóa công khai đúng người dùng vào bằng cơ chế installer hỗ trợ và xác nhận đúng fingerprint.
- Chưa có key: trong lab chỉ truy cập qua loopback forwarding, có thể giữ xác thực mật khẩu để hoàn tất lần kết nối đầu, rồi thiết lập key ở phần sau.

Không nhầm OpenSSH client với server: client cho phép máy đó kết nối đi, server cho phép nó nhận kết nối SSH.

Các snap hoặc gói bổ sung trong installer chỉ chọn khi bài yêu cầu; để nền hệ thống gọn và dễ nhận diện. Hoàn thành cài đặt, chờ tác vụ kết thúc, tháo ISO theo hướng dẫn và khởi động lại từ đĩa ảo.

## 5. Kiểm tra lần đầu từ console guest

Đăng nhập `labadmin` trên console của VM:

```bash
hostnamectl
cat /etc/os-release
uname -r
whoami
id
sudo -v
```

`sudo -v` kiểm tra quyền và có thể yêu cầu mật khẩu tài khoản. Mật khẩu Linux thường không hiện ký tự khi nhập; đó không phải lỗi bàn phím.

Tiếp theo:

```bash
ip -brief address
ip route
```

Ghi tên interface và địa chỉ mà DHCP cấp. Địa chỉ này có thể thay đổi sau khi dựng lại VM hoặc thay mạng; không dùng một IP mẫu như `10.0.2.15` làm giá trị đúng trên mọi công cụ.

Không sửa Netplan sang IP tĩnh chỉ để có đường SSH đầu tiên nếu DHCP và forwarding đã đáp ứng bài. Cấu hình địa chỉ bền vững là bước riêng cần hiểu subnet, gateway và backend mạng.

### Nếu quên chọn OpenSSH server

Trong console guest, khi kho và mạng đã hoạt động:

```bash
sudo apt update
sudo apt install openssh-server
```

Đọc kế hoạch giao dịch. Nếu công cụ cập nhật tự động đang giữ lock, chờ tác vụ hợp lệ kết thúc và kiểm tra trạng thái; không xóa tệp lock để ép chạy song song.

### Kiểm tra listener và trạng thái SSH

```bash
systemctl status ssh.service ssh.socket --no-pager
sudo ss -lntp 'sport = :22'
```

Ubuntu có thể dùng service trực tiếp hoặc socket activation tùy phiên bản/cấu hình. Có unit không tồn tại hoặc service chưa chạy thường trực chưa đủ để kết luận SSH không hoạt động; phải đối chiếu `ssh.socket` và listener.

Nếu không có listener, đọc log:

```bash
journalctl -b -u ssh.service -u ssh.socket --no-pager
sudo /usr/sbin/sshd -t
```

`sshd -t` kiểm tra cú pháp và một số điều kiện cấu hình, không chứng minh toàn bộ đường mạng hay xác thực đúng. Chỉ khởi động unit phù hợp mô hình đã được gói cấu hình, ví dụ `ssh.socket` nếu dùng socket activation hoặc `ssh.service` nếu dùng service trực tiếp; không thay đổi qua lại hai mô hình theo phỏng đoán.

[Tài liệu OpenSSH của Ubuntu](https://ubuntu.com/server/docs/service-openssh/) mô tả cài đặt, cấu hình và kiểm tra. Bài này giữ cổng guest 22 và chưa đổi cấu hình SSH để giảm số biến trong lần kết nối đầu.

## 6. Kiểm tra firewall trong đúng phạm vi

Trong guest:

```bash
sudo ufw status verbose
```

Nếu UFW chưa active, ghi nhận trạng thái; không cần bật firewall chỉ để làm bước kiểm tra kết nối này. Nếu đã active và mục tiêu lab cho phép SSH vào guest trên cổng 22, thêm rule phù hợp trước khi áp dụng hạn chế khác, ví dụ trong phạm vi VM NAT của bài:

```bash
sudo ufw allow 22/tcp
```

Cổng guest là **22**, không phải cổng host 2222. Với môi trường nhiều interface hoặc mạng rộng hơn, cần giới hạn nguồn/interface phù hợp thay vì dùng rule rộng của lab.

Ở host, không tắt toàn bộ firewall nếu TCP 2222 chưa kết nối được. Kiểm tra trước rule forwarding, địa chỉ bind và cổng có bị chiếm không. Mô hình loopback không yêu cầu mở SSH cho toàn LAN.

## 7. Xác minh SSH host key qua console

SSH cần phân biệt hai việc: **server chứng minh danh tính với client** và **người dùng chứng minh quyền đăng nhập với server**.

Trước lần kết nối từ máy trạm, trên console Ubuntu guest đọc fingerprint khóa host công khai, ví dụ Ed25519:

```bash
sudo ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub
```

Chỉ đọc tệp `.pub`; không sao chép private host key ra ngoài. Nếu hệ dùng thuật toán khác hoặc client chọn một host key khác, xem fingerprint của khóa công khai đúng loại được server cung cấp.

Ghi fingerprint trong hồ sơ lab. Khi client hỏi tin cậy lần đầu, so đúng thuật toán và chuỗi SHA256. Nếu không khớp, dừng việc chấp nhận và kiểm tra đang đến đúng VM hay không.

Một VM vừa tạo mới, một VM clone chưa được xử lý danh tính và một VM dựng lại có những yêu cầu quản lý host key khác nhau. Không chia sẻ private host key giữa các máy độc lập; không xóa bản ghi tin cậy cũ chỉ để bỏ qua một cảnh báo chưa được giải thích.

## 8. Kết nối từ máy trạm

### 8.1. Kiểm tra SSH client

Trên Windows PowerShell, Linux hoặc macOS có OpenSSH:

```bash
ssh -V
```

Lệnh có thể in thông tin phiên bản ra stderr nhưng vẫn hợp lệ. Nếu Windows chưa có client, cài **OpenSSH Client** theo tài liệu hoặc cơ chế quản trị của máy; không cần cài OpenSSH Server trên máy trạm chỉ để kết nối đến Ubuntu. [Tổng quan OpenSSH cho Windows](https://learn.microsoft.com/en-us/windows-server/administration/openssh/openssh-overview) phân biệt các thành phần này.

### 8.2. Kết nối tới forwarding đã tạo

Chạy **trên máy trạm/host**:

```bash
ssh -p 2222 labadmin@127.0.0.1
```

Không viết `ssh labadmin@127.0.0.1:2222`; tùy chọn cổng của SSH là `-p`. Không chạy lệnh loopback này từ một máy khác rồi mong tới được host đang giữ VM.

Ở lần đầu:

1. Đọc thuật toán và fingerprint host key được client hiển thị.
2. So với console guest.
3. Chỉ chấp nhận khi đúng danh tính.
4. Nhập mật khẩu guest hoặc passphrase của private key ở client theo phương thức đã chọn.

Sau đăng nhập, xác minh đang ở đúng guest:

```bash
hostname
whoami
pwd
printf '%s\n' "$SSH_CONNECTION"
```

Kết quả cần thấy hostname `ubuntu-lab-01` và tài khoản `labadmin`. Biến `SSH_CONNECTION` giúp nhìn địa chỉ/cổng của phiên trong góc nhìn SSH server; NAT có thể làm địa chỉ client được guest thấy khác địa chỉ vật lý của máy trạm.

Không chỉ nhìn dấu nhắc shell vì nó có thể được tùy chỉnh. Cửa sổ terminal vẫn nằm trên host nhưng lệnh sau đăng nhập đang chạy trong guest.

### 8.3. Dùng sudo thay cho đăng nhập root

```bash
sudo -v
sudo systemctl --failed --no-pager
```

Tài khoản thường giúp phân biệt thao tác hàng ngày và thao tác quản trị. Mã lỗi hoặc unit failed cần đọc theo ngữ cảnh; không tắt mọi service có trạng thái lạ để làm danh sách trống.

Thoát phiên bằng:

```bash
exit
```

Thoát SSH không tắt VM. Đóng cửa sổ console cũng không nhất thiết dừng VM; kiểm tra trạng thái trong hypervisor.

## 9. Thiết lập khóa người dùng từ máy trạm

Phần này thực hiện khi đăng nhập mật khẩu đã hoạt động hoặc đã có phương án đưa public key qua console. Private key phải được tạo và giữ ở **máy trạm**, không phải tạo trong guest rồi mang về như cách mặc định.

### 9.1. Tạo key riêng cho lab

Trước hết kiểm tra tên tệp chưa được dùng; nếu đã có khóa với tên đó, không ghi đè.

Trên Linux/macOS, tạo thư mục `.ssh` nếu chưa có và dùng tên riêng:

```bash
mkdir -p "$HOME/.ssh"
ssh-keygen -t ed25519 -f "$HOME/.ssh/id_ed25519_ubuntu_lab" -C 'ubuntu-lab'
```

Trên Windows PowerShell:

```powershell
New-Item -ItemType Directory -Path "$env:USERPROFILE\.ssh" -Force
ssh-keygen -t ed25519 -f "$env:USERPROFILE\.ssh\id_ed25519_ubuntu_lab" -C 'ubuntu-lab'
```

Đặt passphrase phù hợp để bảo vệ private key. Tệp không có `.pub` là private key; tệp `.pub` là public key được phép đưa vào guest. [Microsoft về xác thực khóa OpenSSH](https://learn.microsoft.com/en-us/windows-server/administration/openssh/openssh_keymanagement) giải thích vai trò private key cùng passphrase.

### 9.2. Đưa public key vào tài khoản guest

Nếu máy trạm Linux có `ssh-copy-id`:

```bash
ssh-copy-id -i "$HOME/.ssh/id_ed25519_ubuntu_lab.pub" -p 2222 labadmin@127.0.0.1
```

Nếu không có `ssh-copy-id`, có thể sao chép tệp công khai bằng SCP rồi thêm từ phiên guest đã xác minh.

Ví dụ trên Windows PowerShell:

```powershell
scp -P 2222 "$env:USERPROFILE\.ssh\id_ed25519_ubuntu_lab.pub" labadmin@127.0.0.1:ubuntu-lab-client.pub
```

Sau đó, trong guest dưới tài khoản `labadmin`:

```bash
mkdir -p "$HOME/.ssh"
chmod 700 "$HOME/.ssh"
cat "$HOME/ubuntu-lab-client.pub" >> "$HOME/.ssh/authorized_keys"
chmod 600 "$HOME/.ssh/authorized_keys"
```

Chỉ thêm public key đã xác minh đúng nguồn. Dùng `>>` để bổ sung mà không ghi đè các khóa đã có. Không chạy lại bước append nhiều lần nếu cùng khóa đã được thêm; có thể đọc `authorized_keys` hoặc fingerprint public key để kiểm tra trước.

Lưu ý `scp` dùng `-P` viết hoa, còn `ssh` dùng `-p` viết thường cho cổng.

### 9.3. Kiểm tra ở phiên thứ hai

Giữ phiên SSH hiện tại hoặc console để có đường phục hồi. Từ một terminal mới trên máy trạm, kết nối với key.

Linux/macOS:

```bash
ssh -p 2222 -i "$HOME/.ssh/id_ed25519_ubuntu_lab" labadmin@127.0.0.1
```

Windows PowerShell:

```powershell
ssh -p 2222 -i "$env:USERPROFILE\.ssh\id_ed25519_ubuntu_lab" labadmin@127.0.0.1
```

Nếu cần xác nhận không rơi về mật khẩu, thêm `-o PreferredAuthentications=publickey -o PasswordAuthentication=no` cho lần thử client. Các tùy chọn đó chỉ ảnh hưởng lần kết nối client, không thay cấu hình server.

Nhập passphrase của private key khác với nhập mật khẩu tài khoản guest. Không tắt xác thực mật khẩu ở server trước khi đã kiểm tra key bằng phiên mới và xác nhận vẫn có console khôi phục. Thay đổi chính sách SSH có thể làm trong bài quản trị truy cập riêng; không bắt buộc để hoàn thành bài lab loopback này.

## 10. Tạo hồ sơ kết nối dễ dùng

Trên máy trạm, có thể tạo hoặc bổ sung tệp cấu hình OpenSSH của **người dùng**:

- Linux/macOS: `~/.ssh/config`.
- Windows: `%USERPROFILE%\.ssh\config`.

Ví dụ:

```sshconfig
Host ubuntu-lab-01
    HostName 127.0.0.1
    Port 2222
    User labadmin
    IdentityFile ~/.ssh/id_ed25519_ubuntu_lab
    IdentitiesOnly yes
```

`Host ubuntu-lab-01` là alias của SSH client, không yêu cầu DNS phân giải tên đó. `HostName` chỉ rõ đích mạng thực. Nếu đã có cấu hình, bổ sung đúng một block cần dùng và không ghi đè các kết nối khác.

Kiểm tra cấu hình client được tính toán:

```bash
ssh -G ubuntu-lab-01
```

Sau đó kết nối:

```bash
ssh ubuntu-lab-01
```

Nếu không sử dụng key riêng, không giữ một `IdentityFile` trỏ tới tệp không tồn tại. Ghi thông số cần thiết vào hồ sơ lab; không ghi mật khẩu hoặc nội dung private key.

## 11. Thử truyền tệp và kết nối lại sau reboot

### 11.1. Tạo tệp mẫu trong guest

Trong phiên SSH guest:

```bash
mkdir -p "$HOME/lab-results"
printf '%s\n' 'Ubuntu Server SSH lab is ready' > "$HOME/lab-results/ready.txt"
cat "$HOME/lab-results/ready.txt"
```

Dùng tên mới trong thư mục lab; chuyển hướng `>` ghi đè tệp nếu tên đã tồn tại. Trên máy trạm có alias cấu hình ở phần trước:

```bash
scp ubuntu-lab-01:lab-results/ready.txt ./ready-from-ubuntu.txt
```

Lệnh SCP chạy ở máy trạm. Mở tệp tại máy trạm và kiểm tra nội dung. Không cần shared clipboard hay guest desktop tools để chuyển tệp theo kênh SSH này.

### 11.2. Chuẩn bị hệ thống và reboot có chủ đích

Có thể cập nhật nền mới cài theo quy trình gói của môi trường lab:

```bash
sudo apt update
sudo apt upgrade
```

Đọc các gói sẽ thay đổi, không dùng tùy chọn tự đồng ý chỉ để đi qua bước học. Đảm bảo giao dịch hoàn tất trước khi tắt hoặc reboot.

Khi đã lưu công việc và chỉ thao tác trên VM lab:

```bash
sudo reboot
```

Phiên SSH sẽ bị ngắt. Đợi VM boot xong qua console hoặc trạng thái nền tảng, rồi từ máy trạm chạy lại:

```bash
ssh ubuntu-lab-01
```

Sau đăng nhập, xác minh hostname, `uname -r` và quyền sudo. Mục tiêu là thấy máy khởi động được và SSH vẫn truy cập được, không chỉ một lần đăng nhập trước reboot.

Sau khi đạt trạng thái nền mong muốn, có thể tạo mốc khôi phục theo công cụ dùng cho lab. Snapshot nằm trên cùng thiết bị lưu trữ không thay backup độc lập; tệp host được chia sẻ hoặc dữ liệu ngoài VM cần được xét riêng.

## 12. Khi máy trạm không phải host hoặc không dùng NAT như ví dụ

| Mô hình | Cách kết nối | Điều cần kiểm tra |
| --- | --- | --- |
| NAT + loopback forwarding trong bài | Host → `127.0.0.1:2222` | Chỉ chính host truy cập quy tắc bind loopback |
| Host-only có mạng host–guest | Host → IP guest trên mạng host-only, thường cổng 22 | IP/subnet đúng, DHCP, không tự có Internet qua adapter này |
| Bridged | Máy trạm → IP guest trên LAN, cổng 22 | Chính sách LAN, Wi-Fi/bridge, DHCP và firewall |
| Một hypervisor có NAT route trực tiếp từ host | Host → IP guest theo cơ chế của công cụ | Không cần áp forwarding VirtualBox nếu công cụ có đường truy cập sẵn |
| Máy trạm ở máy vật lý khác | Đường mạng đã được thiết kế tới guest hoặc host forwarding | Không dùng `127.0.0.1` của máy trạm như địa chỉ của host ở xa |

Nếu cần máy trạm khác truy cập, phải thiết kế phạm vi mạng và nguồn được phép phù hợp. Không mở cổng router Internet chỉ để thực hành trong phòng học. Khi thêm adapter thứ hai, tránh tạo gateway mặc định không cần thiết; ghi rõ adapter nào phục vụ Internet và adapter nào phục vụ quản trị.

Đổi mô hình mạng có thể làm IP guest thay đổi. Cập nhật hồ sơ kết nối và kiểm tra lại danh tính máy, không chấp nhận host key khác chỉ vì mới đổi địa chỉ.

## 13. Chẩn đoán lỗi theo chuỗi kết nối

### 13.1. Chuỗi cần kiểm tra

```text
VM có đang chạy và guest đã boot?
   -> adapter/mạng và forwarding đúng?
   -> cổng đích tới được?
   -> SSH server lắng nghe?
   -> host key đúng máy?
   -> tài khoản/key và quyền truy cập hợp lệ?
```

Bắt đầu từ console nếu mất SSH. Không sửa đồng thời Netplan, cổng SSH và phương thức xác thực vì khó xác định thay đổi nào giải quyết hoặc gây thêm lỗi.

### 13.2. Các thông báo thường gặp

| Thông báo/hiện tượng | Ý nghĩa định hướng | Nơi kiểm tra |
| --- | --- | --- |
| `Connection refused` | Không có dịch vụ nhận tại đích/cổng hoặc có thành phần chủ động từ chối | VM chạy, host port forwarding và listener guest |
| Kết nối timeout | Không nhận phản hồi đúng thời hạn | Địa chỉ, tuyến, cổng, adapter và các lớp lọc |
| `Permission denied` | Đã tới bước xác thực nhưng phương thức/tài khoản chưa được chấp nhận | Username, key được gửi, mật khẩu, quyền `.ssh`, log SSH |
| Cảnh báo host key thay đổi | Danh tính khác bản ghi trước đó | Console VM, VM có dựng lại/clone hay đích forwarding đã đổi không |
| SSH tới nhầm máy | Cổng forwarding hoặc alias trỏ sai | Hostname sau đăng nhập, fingerprint và cấu hình hypervisor |
| Host 2222 không bind được | Cổng đã bị dùng hoặc cấu hình xung đột | Listener trên host và các VM khác |
| Reboot xong không lên | Boot, mã hóa, lỗi filesystem hoặc cấu hình | Console trước khi chẩn đoán SSH |

Trên Windows host có thể kiểm tra TCP loopback:

```powershell
Test-NetConnection -ComputerName 127.0.0.1 -Port 2222
```

TCP kết nối được chưa đủ chứng minh đúng SSH server; vẫn phải xác minh host key. ICMP ping thất bại cũng chưa đủ chứng minh SSH không dùng được, nhất là với mạng NAT và bộ lọc khác nhau.

Client OpenSSH có chế độ chi tiết:

```bash
ssh -v -p 2222 labadmin@127.0.0.1
```

Đọc xem lỗi xảy ra trước kết nối, khi xác minh host key hay ở bước xác thực. Khi chia sẻ log chẩn đoán, xem lại hostname, username và các đường dẫn nhạy cảm; không gửi private key hoặc mật khẩu.

### 13.3. Xử lý host key sau khi dựng lại VM

Nếu VM được cài lại có chủ đích, đọc fingerprint mới qua console và xác nhận đúng máy. Sau đó mới xóa **đúng bản ghi đích** trên máy trạm, ví dụ cho endpoint NAT:

```bash
ssh-keygen -R '[127.0.0.1]:2222'
```

Kết nối lại và đối chiếu khóa mới. Không xóa toàn bộ `known_hosts`, không dùng `StrictHostKeyChecking=no` như cách sửa chung. Nếu không có lý do hợp lệ cho việc khóa đổi, tiếp tục điều tra đích kết nối trước khi nhập thông tin xác thực.

## 14. Phiếu nghiệm thu môi trường

| Mục kiểm tra | Đạt khi |
| --- | --- |
| Hệ điều hành | Đúng Ubuntu Server và phiên bản đã chọn |
| Boot | Khởi động từ đĩa ảo, không quay lại installer |
| Danh tính | Hostname và tài khoản đúng hồ sơ lab |
| Quản trị | Tài khoản thường dùng `sudo` được theo yêu cầu |
| Đường truy cập | Có sơ đồ địa chỉ/cổng, biết adapter và mode mạng |
| SSH | Đăng nhập thành công từ máy trạm, đúng VM |
| Host key | Fingerprint được đối chiếu qua console |
| Khóa người dùng | Nếu dùng key, private key ở client, public key đúng tài khoản guest |
| Truyền tệp | Tệp mẫu ra máy trạm có nội dung đúng |
| Sau reboot | Kết nối lại được và xác minh trạng thái hệ thống |
| Khôi phục | Biết mở console, có hồ sơ và mốc nền phù hợp |

Không cần desktop, RDP hay shared clipboard để đạt các tiêu chí này. Kết nối SSH thành công một lần cũng chưa đủ nếu người học không biết endpoint và không thể truy cập lại sau boot.

## 15. Tự kiểm tra kiến thức

1. **Vì sao `127.0.0.1:2222` chạy từ host nhưng không dùng nguyên xi từ laptop khác?** Loopback thuộc chính máy đang chạy client; quy tắc bài này bind vào loopback host.
2. **Guest firewall cần xét cổng 22 hay 2222?** Trong mô hình này, guest nhận SSH ở cổng 22; 2222 là endpoint phía host.
3. **Cần OpenSSH Server trên máy trạm để đăng nhập guest không?** Không; máy trạm cần client, guest nhận kết nối cần server.
4. **Có thể bỏ xác minh fingerprint vì VM nằm trên máy mình không?** Không nên; cần xác nhận forwarding và client đang đến đúng máy, nhất là khi có nhiều VM hoặc VM được dựng lại.
5. **Host key có cùng vai trò với key của tài khoản `labadmin` không?** Không; host key định danh server, key người dùng phục vụ xác thực người đăng nhập.
6. **Thoát phiên SSH có tắt VM không?** Không; VM vẫn chạy trừ khi có thao tác hoặc chính sách tắt riêng.
7. **Vì sao cần console sau khi đã có SSH?** Console giúp điều tra và khôi phục khi boot, mạng hoặc cấu hình SSH gặp lỗi.

Môi trường hoàn chỉnh là một Server VM có danh tính, đường truy cập và phương án phục hồi rõ ràng. Đây là nền để tiếp tục các bài APT, Snap, kernel, Netplan và nâng cấp LTS mà người học biết chính xác mỗi lệnh đang thay đổi máy nào.
# Chẩn đoán SSH unreachable, timeout và lỗi xác minh host key

Ansible quản lý nhiều máy Linux/Unix chủ yếu qua SSH. Một playbook có thể đã chạy ổn định hàng tháng rồi đột nhiên báo `UNREACHABLE!`, `Connection timed out` hoặc `Host key verification failed`. Ba thông báo này không chỉ cùng một lỗi: một lỗi có thể xảy ra **trước khi hình thành kết nối TCP**, một lỗi nằm ở **thương lượng SSH/xác thực**, còn một lỗi có thể là **cảnh báo an ninh khi khóa định danh máy chủ thay đổi**. Sửa theo cảm tính — tăng timeout, tắt kiểm tra host key hoặc cấp quyền root — dễ che nguyên nhân thật và tạo rủi ro lớn hơn.

Bài học thuộc chương **Chẩn đoán** của lộ trình quản lý cấu hình hạ tầng bằng Ansible. Các kiến thức inventory, connection plugin, playbook, module, biến Jinja2, roles/collections, Vault, kiểm tra thay đổi và vận hành nhiều máy được áp dụng để xây dựng quy trình xác định nguyên nhân **theo từng lớp**, khôi phục kết nối một cách kiểm chứng và ngăn lỗi lặp lại.

> **Phạm vi:** Ví dụ sử dụng Ansible kết nối Linux/Unix qua `ansible.builtin.ssh`, với control node hoặc Execution Environment (EE) có OpenSSH client. Windows qua WinRM/PSRP và thiết bị mạng qua `network_cli`/NETCONF có đường chẩn đoán khác; không dùng mọi cài đặt SSH bên dưới như những quy tắc áp dụng cho các connection plugin khác.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt **unreachable**, **TCP connect timeout**, **SSH handshake timeout**, **authentication failure**, **host key mismatch** và lỗi **Python/become/module** sau khi SSH đã kết nối.
- Kiểm tra inventory, DNS, routing, firewall, TCP port, SSH daemon, key pair, jump host và trust store **theo thứ tự hợp lý**.
- Sử dụng `ansible-inventory`, `ansible -m ansible.builtin.ping -vvvv`, `ssh -vvv`, `ssh -G`, `ssh-keygen -F` và các phép đo mạng để thu thập bằng chứng.
- Giải thích cách Ansible nhận host key từ OpenSSH và vì sao **không được tắt host key checking** để «chữa» lỗi cảnh báo khóa thay đổi.
- Cấu hình timeout và bastion/ProxyJump có chủ đích, phân biệt khắc phục nguyên nhân với tăng thời gian chờ.
- Viết preflight playbook sử dụng `wait_for_connection`, hiểu những giới hạn của `block/rescue` khi host **unreachable**.
- Thiết kế checklist phòng ngừa, quy trình ứng cứu an toàn và cách lưu bằng chứng không làm lộ credential.

## 2. Hiểu chuỗi kết nối Ansible qua SSH

Khi Ansible chạy một task trên Linux host, nhiều bước phải thành công liên tiếp:

~~~text
 Control node / Ansible Execution Environment
                    |
                    v
          Chọn host từ inventory
                    |
                    v
     Resolve hostname, chọn IP + port
                    |
                    v
        TCP connect tới SSH service
                    |
                    v
        SSH handshake / key exchange
                    |
                    v
       Xác minh host key của server
                    |
                    v
       Xác thực user (public key, ...)
                    |
                    v
     Mở session/đường chạy module Ansible
                    |
                    v
         Python / become / module
                    |
                    v
       Kết quả task + kiểm tra trạng thái
~~~

Một lỗi ở bước trước sẽ ngăn các bước sau. Ví dụ, nếu TCP không kết nối được, thay private key của user không giải quyết gì; nếu host key thay đổi, việc SSH daemon đang lắng nghe cổng 22 không làm cảnh báo an ninh biến mất.

### 2.1. Thông số đầu vào thường quyết định đích kết nối

| Cấu hình | Vai trò | Rủi ro nếu sai |
| --- | --- | --- |
| `inventory_hostname` | Tên host trong inventory | Có thể không trùng DNS hostname thực |
| `ansible_host` | Địa chỉ/tên thực dùng để kết nối | Trỏ tới IP cũ hoặc host khác |
| `ansible_port` | Cổng SSH đích, thường là 22 | `Connection refused` hoặc timeout |
| `ansible_user` | Tài khoản xác thực trên host | `Permission denied` |
| `ansible_ssh_private_key_file` | File private key phù hợp | Không đọc được key, key không được chấp nhận |
| `ansible_connection` | Connection plugin, ví dụ `ansible.builtin.ssh` | Chọn sai plugin cho hệ điều hành |
| `ansible_ssh_common_args` | Tùy chọn SSH bổ sung, ví dụ ProxyJump | Đi nhầm bastion hoặc thêm option mâu thuẫn |
| `ansible_become` và các biến become | Quyền nâng trên host sau login | Lỗi `sudo`/privilege escalation |

**Lưu ý:** Ansible sử dụng kết quả tổng hợp của inventory, `group_vars`/`host_vars`, cấu hình, tham số lệnh và các biến có precedence khác nhau. Đừng suy ra từ một file `hosts.yml` rằng giá trị kết nối cuối cùng không bị override ở nơi khác.

## 3. Phân loại lỗi theo dấu hiệu

| Dấu hiệu thường thấy | Lớp nghi vấn đầu tiên | Chưa nên kết luận |
| --- | --- | --- |
| `UNREACHABLE!` | Ansible không thiết lập được kết nối để chạy task | Chưa chắc host tắt; có thể credential/host key |
| `Temporary failure in name resolution` / `Could not resolve hostname` | DNS/hostname trên môi trường điều khiển | Không phải lỗi `sudo` |
| `No route to host` / `Network is unreachable` | Routing, interface, ACL hoặc lỗi network trả về | Không khẳng định duy nhất router bị lỗi |
| `Connection timed out` | Kết nối TCP hoặc bước giao tiếp SSH không hoàn thành trong thời hạn | Không phải cứ tăng timeout là giải quyết |
| `Connection refused` | Đã tới địa chỉ và có phản hồi từ chối kết nối | Không chứng minh firewall hoàn toàn mở |
| `kex_exchange_identification` / `Connection reset` | SSH transport/sshd, thiết bị trung gian, giới hạn kết nối | Không mặc định khóa user sai |
| `REMOTE HOST IDENTIFICATION HAS CHANGED!` | Host key mới khác key đã tin cậy trước đó | Không tự coi đây là thay đổi máy hợp lệ |
| `Host key verification failed` | Không thể hoàn tất kiểm tra tin cậy host key | Cần đọc nguyên nhân trước đó trong SSH stderr |
| `Permission denied (publickey)` | Xác thực user/key/authorized_keys/SSH policy | Host đã phản hồi SSH; không giống TCP timeout |
| `sudo: a password is required` | `become` sau khi xác thực SSH | Không giải quyết bằng tăng `ConnectTimeout` |
| `/usr/bin/python: not found` / interpreter error | Module Python sau khi kết nối | Không phải lỗi host key hoặc TCP |

Thông điệp `UNREACHABLE!` là **trạng thái do Ansible báo** khi không thể thao tác kết nối như yêu cầu; nó không phải mã lỗi nguyên nhân gốc. Muốn chẩn đoán phải đọc phần `msg`, SSH stderr và output debug, đồng thời xác định lỗi phát sinh ở **control node, bastion hay managed node**.

### 3.1. Phân biệt `UNREACHABLE` và `FAILED`

- **UNREACHABLE:** không thiết lập/duy trì được kết nối cần thiết để chạy task; host thường bị loại khỏi lượt xử lý theo hành vi mặc định.
- **FAILED:** kết nối có thể đã thành công nhưng task/module, kiểm tra điều kiện, quyền hoặc ứng dụng thất bại.
- **SKIPPED:** task không chạy vì điều kiện/strategy; không được tính là bằng chứng host khỏe.

Một lỗi SSH credential cũng có thể thể hiện là unreachable từ góc nhìn Ansible. Ngược lại, khi `ansible.builtin.ping` kết nối SSH được nhưng thiếu Python, lỗi thuộc khả năng thực thi module trên host và cần đọc thông điệp thực tế thay vì chỉ nhìn màu trạng thái.

## 4. Chẩn đoán theo đúng điểm xuất phát

### 4.1. «Máy của tôi SSH được» chưa đủ

Một laptop có thể kết nối trực tiếp trong VPN, còn job AWX/Automation Controller lại chạy trong container ở execution node khác vùng mạng. Điều cần kiểm tra là **đúng môi trường thực thi kết nối tới host**:

~~~text
Laptop cá nhân
   | (VPN riêng)
   v
Target

AWX / Controller -> Execution Environment / Execution Node
                                |
                              Bastion?
                                |
                                v
                              Target
~~~

Hai tuyến này có thể khác nhau về DNS, firewall, routing, private key, known_hosts, ProxyJump, CA, SSH config và egress policy. Đọc Job details để biết execution node/EE, inventory và credential nào đã được dùng. Một phép thử trên laptop chỉ là bằng chứng từ **laptop**, không phải từ worker đang chạy job.

### 4.2. Đọc inventory ở dạng đã được Ansible phân giải

~~~bash
# Xem đúng tập host thuộc nhóm cần chẩn đoán
ansible-inventory -i inventories/staging/hosts.yml --graph

# Xác nhận tên host và nhóm trước khi thử task
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/check-connectivity.yml --list-hosts

# Đọc các biến host (chỉ thực hiện trong môi trường tin cậy)
ansible-inventory -i inventories/staging/hosts.yml \
  --host app01.example.invalid
~~~

**Cảnh báo:** `ansible-inventory --host` có thể in ra biến chứa mật khẩu hoặc dữ liệu nhạy cảm theo cách dự án tổ chức inventory. Chỉ dùng ở terminal/log được bảo vệ, tránh đưa output nguyên văn lên ticket công khai hoặc CI artifact. Khi hỗ trợ sự cố, ghi các trường không nhạy cảm như hostname, địa chỉ, cổng, connection plugin và nhóm host.

### 4.3. Inventory Linux SSH ví dụ

~~~yaml
# inventories/staging/hosts.yml
---
all:
  children:
    app_linux:
      hosts:
        app01.example.invalid:
          ansible_host: 192.0.2.41
        app02.example.invalid:
          ansible_host: 192.0.2.42
      vars:
        ansible_connection: ansible.builtin.ssh
        ansible_user: automation
        ansible_port: 22
        # Private key/credential được cấp bởi cơ chế an toàn của runner
~~~

Tên `.invalid` và dải `192.0.2.0/24` là ví dụ dành cho tài liệu, không thể kết nối thật. Với môi trường production, phải có địa chỉ được phê duyệt, tài khoản đúng, khóa SSH hợp lệ và vùng mạng được phép trước khi chạy phép thử.

## 5. Quy trình phân lớp: từ DNS tới SSH và Ansible

Thực hiện tuần tự để tránh thay nhiều biến cùng lúc.

### Bước 1 — Kiểm tra hostname và DNS

Trên máy hoặc container **đã xác định đúng là nơi tạo kết nối**:

~~~bash
# Phù hợp với môi trường Linux có getent
getent hosts app01.example.invalid

# Xem IP được resolve có khớp ansible_host/CMDB không
getent ahosts app01.example.invalid
~~~

Nếu `ansible_host` là IP literal, lỗi DNS tên inventory có thể không phải nguyên nhân của kết nối chính, nhưng DNS vẫn có thể ảnh hưởng ProxyJump hoặc tên dùng trong SSH config. Với tên có nhiều A/AAAA records, lưu ý Ansible/OpenSSH có thể chọn IPv4/IPv6 khác đường bạn kiểm tra thủ công.

**Đừng sửa `/etc/hosts` bừa bãi để ép kết nối** khi chưa đối chiếu nguồn sự thật: bạn có thể kết nối nhầm máy khác và làm phát sinh cảnh báo host key đúng đắn.

### Bước 2 — Kiểm tra route và TCP port

~~~bash
# Kiểm tra TCP 22 từ đúng controller/EE, không cần đăng nhập SSH
nc -vz -w 5 192.0.2.41 22

# Nếu có công cụ iproute2 trên Linux
ip route get 192.0.2.41
~~~

`nc` và `ip` là công cụ hệ điều hành, không phải Ansible module; có thể không được cài trong EE tối giản. Có thể dùng công cụ kiểm tra mạng tương đương được tổ chức cho phép. TCP connect thành công chỉ chứng minh có một dịch vụ/chính sách trả lời cổng đó, **không chứng minh SSH authentication hoặc host key đã đúng**.

Gợi ý đọc kết quả:

- **Timeout:** đường đi, security group, firewall, VPN, NAT hoặc host không phản hồi; gói có thể bị drop.
- **Refused:** địa chỉ đích có phản hồi từ chối, thường liên quan daemon chưa lắng nghe, port sai hoặc firewall gửi TCP reset.
- **No route:** không có đường đi phù hợp hoặc có ICMP/network error; kiểm tra route/VPN/bastion.

Nếu có thể truy cập console/out-of-band của host, xác minh SSH daemon, cổng lắng nghe, firewall máy đích và log. Đối với systemd trên Linux, các lệnh chỉ đọc thường gặp:

~~~bash
# Tên unit có thể là ssh hoặc sshd tùy bản phân phối
systemctl status sshd
systemctl status ssh

# Xem cổng TCP đang listen (có thể cần quyền phù hợp)
ss -lnt
~~~

Đây là thao tác **trên managed node qua console/kênh cứu hộ đã được cấp quyền**, không phải lệnh để chạy tự động trên mọi máy khi chính SSH đang unreachable. Không tự restart sshd hoặc chỉnh firewall production khi chưa đánh giá nguy cơ khóa đường quản trị còn lại.

### Bước 3 — Kiểm tra SSH transport và host key

~~~bash
# Đọc cấu hình OpenSSH cuối cùng sau các Host/Match (không kết nối)
ssh -G -p 22 automation@192.0.2.41

# Debug một kết nối có giới hạn timeout, không cố né xác minh host key
ssh -vvv -o ConnectTimeout=5 \
  -p 22 automation@192.0.2.41
~~~

Thông tin `-vvv` thường giúp nhìn các bước: DNS/đích, TCP, SSH banner, key exchange, host key check, phương thức xác thực và lỗi. Lưu kết quả đã được lọc thông tin nhạy cảm; log có thể chứa hostname nội bộ, đường dẫn key, username, cấu hình proxy và metadata môi trường.

`ssh -G` cho thấy cách OpenSSH diễn giải cấu hình client, **không bảo đảm** Ansible dùng đúng invocation như lệnh thủ công. Ansible có thể truyền tùy chọn khác qua inventory, connection plugin hoặc SSH args. Khi phân tích phải đối chiếu cả lệnh thực mà Ansible xây dựng qua debug.

### Bước 4 — Kiểm tra xác thực user

Nếu đã qua bước host key và được SSH server trả lỗi `Permission denied (publickey)`, xác minh:

- User có tồn tại và được phép SSH theo `sshd_config`, `AllowUsers`, `Match`, nhóm và chính sách tổ chức?
- Public key được đăng ký đúng trong `authorized_keys`, đúng owner/permissions và không bị policy từ chối?
- Private key thực sự hiện diện và đọc được trong **controller/EE** hoặc credential được Runner cấp?
- `ansible_user`, `ansible_ssh_private_key_file` và `IdentitiesOnly` có trỏ đúng danh tính dự kiến?
- Khóa có bị thu hồi, hết hạn theo cơ chế certificate hoặc không còn khớp tài khoản không?
- Bastion có dùng user/key khác với target không?

Một ví dụ thử có chủ đích khi tổ chức cho phép sử dụng private key file:

~~~bash
ssh -vvv -o ConnectTimeout=5 -o IdentitiesOnly=yes \
  -i /path/to/approved_key \
  automation@192.0.2.41
~~~

`/path/to/approved_key` là placeholder, không phải đường dẫn thật. Không gửi private key lên ticket, log hay chat; không dùng `sshpass` với mật khẩu plaintext để «thử nhanh» trên production. Chỉ khi được phép mới kiểm tra quyền file private key và nguồn cấp key trong EE/runner.

### Bước 5 — Đối chiếu với Ansible

~~~bash
# Mẫu phải thay bằng inventory/host lab thật
ansible -i inventories/staging/hosts.yml \
  app01.example.invalid -m ansible.builtin.ping -vvvv
~~~

`ansible.builtin.ping` không gửi ICMP echo như lệnh `ping` hệ điều hành; nó kiểm tra Ansible có kết nối và thực thi được module Python trên host Linux hay không. `-vvvv` tăng thông tin về kết nối/SSH command nhưng **cũng làm tăng log nhạy cảm**, do đó chạy trong môi trường bảo vệ và biên tập dữ liệu khi chia sẻ.

Nếu `ssh` thủ công hoạt động nhưng Ansible thất bại, so tiếp **user, key, port, SSH config, ProxyJump, ControlPath, shell, Python interpreter, privilege escalation và môi trường EE**. Đừng thay host key checking trước khi xác định sự khác nhau cụ thể.

## 6. Chẩn đoán SSH timeout

«Timeout» có thể diễn ra ở ít nhất ba thời điểm:

| Loại chờ | Dấu hiệu | Ưu tiên kiểm tra |
| --- | --- | --- |
| **TCP connect timeout** | `connect to host ... port 22: Connection timed out` | Route, security group, firewall, VPN, IP/port, bastion |
| **SSH banner/kex/auth chậm** | TCP thông nhưng SSH handshake hoặc auth không hoàn thành | SSH daemon load, `MaxStartups`, AAA/DNS, proxy, policy |
| **Module/task timeout** | Đăng nhập được nhưng task/command chạy lâu | Module, process, package manager, remote CPU/I/O, task-level timeout |

### 6.1. Không nhầm timeout kết nối với thời gian chạy task

Ansible SSH connection plugin có tham số timeout điều khiển các phần chờ kết nối/SSH. Với nhiều bản ansible-core, có thể cấu hình qua `timeout` trong `[defaults]` hoặc biến kết nối `ansible_ssh_timeout`/`ansible_timeout` theo plugin. **Kiểm tra tài liệu đúng plugin và version** trước khi dùng trong production.

~~~ini
# ansible.cfg - ví dụ để kiểm thử thời gian chờ kết nối
[defaults]
timeout = 20
~~~

Hoặc dùng biến host/group sau khi xác nhận plugin hỗ trợ:

~~~yaml
ansible_connection: ansible.builtin.ssh
ansible_port: 22
ansible_ssh_timeout: 20
~~~

**Tăng timeout chỉ phù hợp khi bằng chứng cho thấy đường kết nối có độ trễ hợp lệ.** Nếu firewall drop kết nối, tăng từ 10 lên 60 giây sẽ làm playbook chờ lâu hơn mà không giúp thành công. Timeout của module `uri`, `wait_for`, task dài hoặc `async/poll` là vấn đề khác với connect timeout.

### 6.2. Số host và timeout gây ảnh hưởng dây chuyền

Một inventory 200 host có 15 host mất SSH có thể khiến tổng thời gian kéo dài vì worker phải chờ timeout và retry. Hãy phân loại host theo subnet/vùng mạng, tìm mẫu chung thay vì tăng `forks` hoặc lặp kết nối trên toàn bộ hệ thống. Đồng thời giữ chính sách dừng/rollout phù hợp: host unreachable bị bỏ qua trong một lần triển khai không phải «tối ưu» thành công.

### 6.3. SSH daemon từ chối vì quá nhiều phiên

Khi nhiều job cùng mở SSH, `sshd` hoặc bastion có thể hạn chế phiên/kết nối chưa xác thực, ví dụ qua cấu hình `MaxStartups`, giới hạn tài nguyên hoặc security control. Dấu hiệu có thể là kết nối bị reset hoặc đóng sớm, không nhất thiết một thông báo timeout cố định.

Đánh giá load, log SSH trên host/bastion, số phiên Ansible và thời điểm lỗi. **Giảm concurrency hoặc phân nhóm kết nối có thể đúng hơn tăng timeout**, nhưng cần đo và kiểm chứng. Không nới chính sách bảo mật máy chủ để đạt tốc độ chạy nếu chưa đánh giá rủi ro.

## 7. Host key là gì và vì sao phải xác minh?

Host key là khóa định danh mật mã của **SSH server**, dùng để giúp client nhận biết mình đang giao tiếp với host dự kiến. Nó **khác** private/public key của user dùng để **đăng nhập**.

~~~text
        Client (Ansible/OpenSSH)             SSH Server
                 |                               |
                 |--- Kết nối SSH -------------->|
                 |<-- Public host key -----------|
                 |                               |
    So với known_hosts / trusted source          |
                 |                               |
             Tin cậy?                            |
          /             \                         |
       Không             Có                        |
         |                |                        |
  Dừng / xác minh         |--- User authentication ->|
  fingerprint             |                         |
~~~

Các thuật toán host key có thể gồm Ed25519, ECDSA hoặc RSA tùy platform và policy; **host key fingerprint** là biểu diễn ngắn của public key, thường hiển thị với SHA256. Host key thay đổi có thể là sự kiện hợp lệ (reimage, thay thiết bị, rotate khóa) **hoặc** dấu hiệu kết nối tới máy không đúng/đường truyền bị giả mạo.

### 7.1. Hai tình huống rất khác nhau

**Host chưa từng được tin cậy:** OpenSSH có thể cần xác nhận key lần đầu; trong pipeline không có terminal tương tác, job thường không thể hỏi người dùng. Cần quy trình **cấp phát và xác minh host key từ nguồn đáng tin** trước khi triển khai không tương tác.

**Host key đã lưu nhưng không khớp:** thông báo `REMOTE HOST IDENTIFICATION HAS CHANGED!` hoặc `Host key verification failed` có thể chỉ ra IP/DNS đã được tái sử dụng hoặc máy đã reimage. Đây là **cảnh báo nghiêm trọng cần xác minh**, không phải lỗi có thể bỏ qua chỉ vì host có vẻ hoạt động.

### 7.2. Quy trình an toàn khi thấy host key thay đổi

1. **Dừng thay đổi** đối với host này; không ghi đè cấu hình hoặc tự động chấp nhận key mới.
2. Xác nhận **đúng hostname/IP và đường đi** từ inventory, DNS, VPN, proxy/bastion.
3. Kiểm tra có sự kiện reimage, thay VM, đổi thiết bị, rotate SSH host keys hoặc thay ánh xạ DNS/IP được phê duyệt không.
4. Lấy **fingerprint của host key mới qua kênh tin cậy độc lập**: console/OOB, CMDB hoặc hệ thống provisioning có xác thực; người quản trị host đối chiếu từ chính máy đích qua phương pháp đáng tin.
5. So sánh với key mà OpenSSH thấy. Nếu khớp và sự kiện thay đổi hợp lệ, cập nhật **đúng entry known_hosts** trên control node/EE/runner hoặc nguồn trust store tập trung.
6. Chạy lại phép thử SSH/Ansible từ đúng môi trường; lưu bằng chứng và change ID.

**Không làm:** không tắt `StrictHostKeyChecking`, không đặt `host_key_checking = False`, không xóa toàn bộ `~/.ssh/known_hosts` và không tự động tin vào key mới chỉ vì lệnh `ssh-keyscan` trả về.

### 7.3. Kiểm tra known_hosts và fingerprint

~~~bash
# Kiểm tra entry cho hostname hoặc IP đã lưu trên nơi thực thi
ssh-keygen -F app01.example.invalid
ssh-keygen -F 192.0.2.41

# Nếu dùng port không mặc định, OpenSSH biểu diễn host:port như sau
ssh-keygen -F "[app01.example.invalid]:2222"

# Đọc fingerprint từ một file public key đã được xác minh trước
ssh-keygen -lf /path/to/verified_ssh_host_ed25519_key.pub -E sha256
~~~

Đường dẫn `verified_...pub` chỉ là ví dụ. **File public key này phải đến từ nguồn độc lập đáng tin**, không chỉ là bản vừa lấy qua đúng đường SSH đang bị nghi ngờ. Nếu host key trong known_hosts đã được hash, `ssh-keygen -F` vẫn hỗ trợ tra cứu theo định danh phù hợp.

Để xóa **một entry cũ đã được xác nhận cần thay** (chỉ sau khi fingerprint mới được xác minh):

~~~bash
# Cẩn thận: chỉ thực hiện sau quy trình xác minh host identity
ssh-keygen -R app01.example.invalid

# Với port 2222, trỏ đúng định danh host:port
ssh-keygen -R "[app01.example.invalid]:2222"
~~~

`ssh-keygen -R` chỉ **loại bỏ mục tin cậy cũ**; nó **không xác minh** hoặc tự an toàn hóa key mới. Sau đó cần thêm public host key đã được xác nhận bằng cơ chế phù hợp rồi thử lại. Nếu OpenSSH ghi known_hosts tại vị trí khác qua `UserKnownHostsFile` hoặc file do EE mount vào, phải quản đúng nơi đó; thay file trên laptop có thể không ảnh hưởng job trong Controller.

### 7.4. `ssh-keyscan` có giới hạn gì?

`ssh-keyscan` có thể **thu thập** public host keys từ một endpoint mà không cần đăng nhập:

~~~bash
# Thu thập để đối chiếu, KHÔNG tự coi là nguồn xác thực danh tính
ssh-keyscan -p 22 app01.example.invalid
~~~

Nhưng dữ liệu lấy ngay trên đường kết nối đang nghi ngờ có thể bị thay thế bởi thiết bị hoặc kẻ tấn công trung gian. Vì vậy không nên nối trực tiếp output `ssh-keyscan` vào known_hosts rồi tự tuyên bố an toàn. Cần đối chiếu fingerprint với nguồn tin cậy độc lập trước khi đưa key vào trust store.

### 7.5. Ansible `known_hosts` module

Trên môi trường Linux/Unix điều khiển bằng Ansible, có thể quản lý entry tin cậy như một tài nguyên cấu hình:

~~~yaml
# Minh họa: host key được cấp từ inventory/provisioning tin cậy
- name: Cấp host key đã xác minh cho runner
  hosts: localhost
  gather_facts: false
  tasks:
    - name: Ghi entry SSH host key đã được xác nhận
      ansible.builtin.known_hosts:
        path: "{{ trusted_known_hosts_path }}"
        name: "{{ verified_target_name }}"
        key: "{{ verified_known_hosts_line }}"
        state: present
~~~

Các biến phải chứa giá trị đã kiểm chứng và `verified_known_hosts_line` phải có format known_hosts đầy đủ tương ứng `name`. Người vận hành cần bảo vệ tính toàn vẹn nguồn dữ liệu, đường dẫn file và quyền ghi. **Không được coi việc chạy module này với giá trị lấy từ nguồn chưa kiểm chứng là giải quyết vấn đề host identity.**

## 8. Host key checking khi chạy trong AWX/Automation Controller và EE

Khi dùng AWX/Automation Controller, đường đi tới host có thể là:

~~~text
Controller / Gateway
        |
  Chọn Job Template
        |
        v
Execution Node + Execution Environment
        |
   SSH Client + config + key trust
        |
   Bastion (nếu có)
        |
        v
Managed Node
~~~

Nếu việc kiểm tra host key trong pipeline thất bại nhưng laptop hoạt động, hãy kiểm tra **nơi job chạy thực tế**, bao gồm:

- SSH client và bản OpenSSH trong EE.
- Known_hosts file(s) mà SSH client sử dụng, ví dụ `UserKnownHostsFile` và `GlobalKnownHostsFile`, cùng cách mount/cấp dữ liệu vào EE.
- User/credential được Runner cấp tại thời điểm chạy; kiểm tra quyền đọc private key nhưng không in key.
- SSH config có được đưa vào môi trường thực thi hay không, và `ProxyJump`/`ProxyCommand` có bị override không.
- Job có chạy trên execution node khác, nơi DNS/routing/known_hosts khác không.
- Host key của **bastion** và **target** có được kiểm tra riêng đầy đủ không.

AWX/Controller không tự làm cho một khóa host không rõ nguồn trở nên đáng tin. Trong production nên có cách cung cấp host identity phù hợp với provisioning/IAM và EE, không dùng chính sách tắt xác minh khóa đại trà.

## 9. Bastion/ProxyJump: có thể lỗi ở hai điểm SSH khác nhau

Ví dụ một môi trường chỉ cho phép SSH đến target thông qua bastion:

~~~text
Control node  -->  Bastion  -->  Target
192.0.2.10        198.51.100.10   10.20.0.15
~~~

Địa chỉ trên chỉ là ví dụ. Kết nối từ controller trực tiếp đến `10.20.0.15:22` có thể timeout theo thiết kế mạng; phép thử phù hợp là qua bastion.

### 9.1. Thử thủ công qua jump host

~~~bash
# Có thể phải có user/key khác cho bastion và target
ssh -J jumpuser@bastion.example.invalid \
  -o ConnectTimeout=5 automation@10.20.0.15
~~~

Với `ProxyJump`, OpenSSH phải xử lý kết nối tới bastion rồi đi tới target. Xác minh host key cho cả hai đầu theo chính sách thích hợp. Nếu bastion thay host key, Ansible có thể báo lỗi trước khi kết nối đến target; nếu bastion thiếu đường route đến target, laptop ping target không chứng minh workflow này hoạt động.

### 9.2. Cấu hình Ansible bằng SSH args

~~~yaml
# Ví dụ biến nhóm, điều chỉnh theo kết nối được phê duyệt
ansible_connection: ansible.builtin.ssh
ansible_user: automation
ansible_ssh_common_args: >-
  -o ProxyJump=jumpuser@bastion.example.invalid
~~~

`ansible_ssh_common_args` truyền thêm tùy chọn đến OpenSSH, không tự tạo tunnel hay cấp key cho bastion. Khi cần ProxyCommand/SSH config phức tạp, kiểm tra biểu diễn cuối cùng bằng `-vvvv` và `ssh -G` ở nơi thực thi. Những tham số nhiều dấu nháy cần cẩn thận với YAML, shell quoting và khác biệt hệ điều hành.

## 10. Preflight playbook: kiểm tra khả năng kết nối mà không đổi cấu hình

Trong một playbook quản lý nhiều host, nên kiểm tra đường kết nối trước các task có tác động, nhất là sau reboot hoặc lúc môi trường vừa được provision.

~~~yaml
# playbooks/check-connectivity.yml
---
- name: Preflight SSH đến Linux hosts
  hosts: app_linux
  gather_facts: false
  serial: 5

  tasks:
    - name: Chờ SSH và khả năng chạy Ansible module sẵn sàng
      ansible.builtin.wait_for_connection:
        connect_timeout: 5
        sleep: 3
        timeout: 60

    - name: Xác minh có thể chạy module Python
      ansible.builtin.ping:
      changed_when: false
~~~

**Ý nghĩa:**

- `gather_facts: false` giúp không chạy `setup` trước bước preflight, tránh nhầm lỗi facts với điểm bắt đầu kết nối.
- `wait_for_connection` thử khả năng kết nối và ping/module theo cơ chế connection plugin trong giới hạn thời gian, phù hợp khi host đang khởi động lại hoặc kết nối có thể hội tụ.
- `ansible.builtin.ping` xác nhận Ansible thực thi được module trên host Linux có Python phù hợp, **không phải ICMP echo**.
- `serial: 5` xử lý theo batch tối đa năm host, tránh tạo quá nhiều kết nối đồng thời khi có nhiều host.

Chạy mẫu (chỉ thay đường dẫn và inventory sau khi có môi trường thử nghiệm hợp lệ):

~~~bash
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/check-connectivity.yml --list-hosts

ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/check-connectivity.yml --syntax-check

ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/check-connectivity.yml
~~~

`wait_for_connection` **không chữa** DNS sai, host key mismatch hoặc key user bị từ chối. Retry có giới hạn là phù hợp với quá trình reboot/hội tụ; nếu lỗi ổn định, nó chỉ kéo dài thời gian chờ và nên thay bằng điều tra nguyên nhân.

### 10.1. Kiểm tra TCP cổng SSH từ controller riêng biệt

Nếu mục tiêu là biết TCP/22 có mở từ runner nhưng chưa muốn chạy Python module, có thể thực hiện một task **ủy quyền sang controller**:

~~~yaml
- name: Kiểm tra TCP SSH từ controller trước khi chạy module
  ansible.builtin.wait_for:
    host: "{{ ansible_host | default(inventory_hostname) }}"
    port: "{{ ansible_port | default(22) }}"
    state: started
    timeout: 5
  delegate_to: localhost
  become: false
~~~

Đây là **task snippet** để đặt trong một play phù hợp, không phải playbook độc lập. Khi dùng bastion và target không thể truy cập trực tiếp từ controller, probe này **có thể thất bại theo thiết kế**; hãy đo từ đúng điểm mạng hoặc dùng phép thử qua ProxyJump tương ứng. TCP port open cũng **không xác minh** host key hay credentials.

### 10.2. Vì sao `rescue` chưa chắc cứu được host unreachable?

~~~yaml
tasks:
  - name: Cấu hình an toàn khi đã có kết nối
    block:
      - name: Kiểm tra kết nối trước thao tác
        ansible.builtin.ping:

      - name: Thực hiện task quản lý được phép
        ansible.builtin.debug:
          msg: "Chỉ là ví dụ, chưa sửa hệ thống"

    rescue:
      - name: Báo lỗi task thông thường
        ansible.builtin.debug:
          msg: "Task thất bại và rescue được kích hoạt"
~~~

Trong Ansible, `rescue` thường xử lý những task trả trạng thái `failed`, **không mặc định xử lý unreachable như một lỗi task có thể phục hồi từ host**. Nếu SSH đã mất, ngay cả một task rollback cũng không có đường thực thi trên máy đích. `ignore_unreachable` chỉ làm thay đổi chính sách xử lý host unreachable; nó **không khôi phục đường mạng** và có thể che việc host bị bỏ sót.

Với những thay đổi có nguy cơ cắt SSH (firewall, routing, sshd, AAA), cần sẵn đường console/OOB, timer rollback/cơ chế áp dụng có xác nhận phù hợp nền tảng và rollout theo batch. Không xem một block/rescue là biện pháp bảo đảm không mất kết nối.

## 11. Tình huống đặc biệt: SSH thành công nhưng Ansible `ping` vẫn lỗi

Nếu lệnh `ssh automation@host` đăng nhập thành công, nhưng `ansible -m ansible.builtin.ping` thất bại, phân loại tiếp:

| Triệu chứng | Hướng điều tra |
| --- | --- |
| `python not found` / interpreter discovery | Python trên managed node, `ansible_python_interpreter`, distro/image tối giản |
| `Permission denied` khi ghi tệp tạm | Remote temp dir, user, filesystem/quota, SELinux và quyền |
| `sudo: a password is required` | `become`, sudoers, credential become, policy password |
| Command chạy khác shell/path | Shell plugin, login shell, environment, PATH |
| Chạy được một task rồi `Connection reset` | SSH server load, NAT/firewall state, multiplexing/ControlPersist |
| Module lỗi sau reboot | Host chưa sẵn sàng, service đang khởi tạo, interpreter chưa hoạt động |

### 11.1. Cấu hình interpreter là lớp sau SSH

~~~yaml
# Chỉ dùng khi đã biết chính xác interpreter trên Linux target
ansible_python_interpreter: /usr/bin/python3
~~~

Đừng điền biến này chỉ vì thấy `UNREACHABLE!` hoặc timeout; Python không tham gia trước khi SSH connection và session cần thiết được thiết lập. Ngược lại, một host chỉ có `/usr/bin/python3` có thể cần khai báo rõ nếu interpreter discovery không tìm được do image đặc biệt.

### 11.2. `become` khác SSH authentication

Ansible có thể login thành công bằng user `automation` nhưng bị từ chối `sudo` khi task yêu cầu quyền root. Đây là vấn đề quyền sau kết nối, không phải xác minh host key.

~~~yaml
# Minh họa cấu hình privilege escalation trong inventory được kiểm soát
ansible_user: automation
ansible_become: true
ansible_become_method: sudo
~~~

`become_password` nếu cần phải lấy từ nguồn bí mật phù hợp (Vault, credential của runner...), không ghi plaintext vào Git. Không cấp root hoặc `NOPASSWD: ALL` hàng loạt chỉ để giải quyết một lỗi chẩn đoán chưa rõ nguyên nhân.

## 12. Decision tree xử lý nhanh

~~~text
Ansible báo UNREACHABLE / SSH failure
                 |
                 v
Đúng host, port, user, EE/runner chưa?
         /                     \
       Chưa                    Rồi
        |                       |
        v                       v
 Sửa inventory         DNS resolve đúng?
                                |
                        +-------+-------+
                        |               |
                       Không            Có
                        |               |
                        v               v
                  Sửa DNS/host      TCP port thông?
                                      /      \
                                    Không     Có
                                     |        |
                                     v        v
                                Route/FW/     SSH handshake/
                                VPN/bastion   host key?
                                               |
                                       +-------+-------+
                                       |               |
                                  Host key lỗi      Host key OK
                                       |               |
                                       v               v
                                  Dừng, xác minh    User auth OK?
                                  fingerprint        /       \
                                                 Không        Có
                                                   |           |
                                                   v           v
                                             Kiểm tra key/   Module/
                                             user/AAA       Python/become
                                                   |           |
                                                   v           v
                                            Sửa chính sách  Hậu kiểm
                                            đúng nguyên nhân / task
~~~

**Khi nhiều host cùng mất kết nối:** trước tiên xét yếu tố chung như DNS resolver, bastion, firewall zone, routing, SSH CA/rotation, EE image, credential store và thay đổi policy. Một lỗi xảy ra đồng thời trên mọi host ít có khả năng do từng file `authorized_keys` riêng lẻ tình cờ hỏng cùng lúc, dù vẫn phải xác minh bằng chứng.

## 13. Ví dụ phân tích log theo nguyên nhân

### 13.1. Lỗi 1: TCP timeout

~~~text
fatal: [app01]: UNREACHABLE! =>
  msg: "ssh: connect to host 192.0.2.41 port 22: Connection timed out"
~~~

Kết luận hợp lý: Ansible chưa thiết lập được kết nối cần thiết; ưu tiên kiểm tra đường TCP từ runner, IP/port, security group, VPN, route và bastion. **Chưa có bằng chứng** private key user sai; đừng rotate key trước khi thử TCP.

### 13.2. Lỗi 2: Host key thay đổi

~~~text
WARNING: REMOTE HOST IDENTIFICATION HAS CHANGED!
Host key verification failed.
~~~

Kết luận hợp lý: OpenSSH thấy khác biệt host identity so với dữ liệu tin cậy. **Dừng thay đổi** và đối chiếu CMDB/provisioning/console, fingerprint và đúng host/port. Chỉ sau đó cập nhật mục known_hosts liên quan. Đừng tắt kiểm tra.

### 13.3. Lỗi 3: Public key user bị từ chối

~~~text
Permission denied (publickey).
~~~

Kết luận hợp lý: SSH server đã tiến tới giai đoạn authentication nhưng chưa chấp nhận phương thức/khóa của user. Kiểm tra `ansible_user`, private key được runner cấp, `authorized_keys`, SSH certificates và policy. Đừng thay `ansible_port` khi không có bằng chứng port sai.

### 13.4. Lỗi 4: SSH thành công, `sudo` thất bại

~~~text
sudo: a password is required
~~~

Kết luận hợp lý: xác thực SSH không phải nguyên nhân chính; task cần `become` nhưng sudo credentials hoặc policy chưa đủ. Kiểm tra quyền tác vụ, không gỡ bỏ `become` nếu task thật sự yêu cầu root.

### 13.5. Lỗi 5: Job AWX fail, laptop OK

~~~text
Laptop: ssh app01 => OK
Controller Job: Host key verification failed
~~~

Kết luận hợp lý: chưa chứng minh host key bị đổi. Có thể runner dùng một known_hosts khác, đích DNS khác hoặc đi qua bastion khác. Xác định execution node/EE, SSH config, target host/IP và trust store thực tế; sau đó áp dụng quy trình xác minh host key như mục 7.

## 14. Chạy song song nhiều host: tối ưu vẫn phải an toàn

Khi Ansible kết nối hàng chục/hàng trăm máy, lỗi SSH có thể xuất hiện theo **nhóm**:

- Cùng subnet: nghi ACL, route hoặc bastion của vùng đó.
- Chỉ host mới provision: nghi host key enrollment, `authorized_keys`, Python hoặc cloud-init chưa xong.
- Chỉ host sau reboot: nghi sshd chưa sẵn sàng hoặc IP/DNS thay đổi.
- Chỉ CI/AWX: nghi EE, Secret manager, trust store hoặc topology runner.
- Chỉ khi `forks` cao: nghi SSH/AAA rate limit, bastion capacity, tài nguyên hệ thống.

Phương án giảm rủi ro:

~~~yaml
# Một playbook thay đổi mẫu dùng batch
- name: Thực hiện preflight trước khi cấu hình theo batch
  hosts: app_linux
  gather_facts: false
  serial: 5
  any_errors_fatal: true

  pre_tasks:
    - name: Chờ và xác nhận kết nối SSH
      ansible.builtin.wait_for_connection:
        connect_timeout: 5
        timeout: 60

  tasks:
    - name: Chỉ báo rằng host đã qua preflight
      ansible.builtin.debug:
        msg: "Preflight SSH đã đạt trên {{ inventory_hostname }}"
~~~

Mẫu này **chưa sửa cấu hình**, dùng để minh họa gate trước một playbook thực. `serial: 5` giảm số host trong batch nhưng **không thay thế** thông tin topology/HA, và `any_errors_fatal` có phạm vi/hành vi phụ thuộc cách Ansible phân loại lỗi. Phải xác minh playbook không bỏ qua unreachable trong pipeline; đừng coi job thành công khi nhiều host đích không tham gia.

## 15. Bảo vệ bí mật và nhật ký trong khi chẩn đoán

Chẩn đoán SSH thường cần log debug, nhưng log có thể tiết lộ:

- Hostname, IP private, user name, bastion và topology.
- Tên key file, đường dẫn trust store, SSH options.
- Inventory variables hoặc prompt chứa token.
- Nội dung `debug`, stdout/stderr module hoặc command nếu playbook in dữ liệu nhạy cảm.
- Callback output từ Runner/Controller được lưu và chia sẻ ngoài ý muốn.

Biện pháp:

1. Chỉ bật `-vvvv` cho host/sự cố cụ thể, trong môi trường được phép; giảm verbosity sau khi thu đủ thông tin.
2. Không in private key, passphrase, Vault password hay thông tin xác thực vào ticket/log.
3. Dùng Ansible Vault/secret manager hoặc credential facility của Controller; không thêm `ansible_password` plaintext vào inventory để thử nhanh.
4. Dùng `no_log: true` cho task chứa dữ liệu nhạy cảm, nhưng hiểu rằng một số lỗi kết nối/debug ở tầng SSH vẫn có thể có metadata cần lọc.
5. Lưu fingerprint **public host key** và nguồn xác minh (không lưu secret) để đối chiếu khi thay thiết bị.
6. Xác định ai có quyền đọc job logs, artifact và kết quả inventory trong CI/CD.

**Cảnh báo:** dùng `ANSIBLE_HOST_KEY_CHECKING=False` hoặc `host_key_checking = False` có thể khiến kết nối qua mà không xác thực host identity, mở ra rủi ro giả mạo server/man-in-the-middle. Chỉ sự thuận tiện khi debug không phải cơ sở để vô hiệu hóa lớp bảo vệ này.

## 16. Runbook khôi phục kết nối an toàn

Khi production báo unreachable/timeout/host key error, đi theo chuỗi:

| Bước | Người vận hành làm gì | Bằng chứng cần lưu |
| --- | --- | --- |
| **1. Khoanh vùng** | Dừng rollout trên host/batch lỗi, xác định host/port/EE/time | Job ID, host list, timestamp, inventory revision |
| **2. Phân loại** | Đọc message đầy đủ, phân biệt DNS/TCP/SSH host key/auth/module | Dòng lỗi đã che secret |
| **3. Kiểm tra đích** | Đối chiếu CMDB, DNS, `ansible_host`, port, bastion | Host identity, IP, route dự kiến |
| **4. Kiểm tra mạng** | Probe TCP từ đúng runner/network; kiểm tra log bastion/firewall | Probe result, ACL/route change record |
| **5. Xử lý host key** | Nếu mismatch, dừng và xác minh qua kênh độc lập | Fingerprint cũ/mới, nguồn tin cậy, change ID |
| **6. Xử lý auth/privilege** | Kiểm tra account/key/AAA hoặc `sudo` tương ứng lớp lỗi | User, quyền cần, không ghi secret |
| **7. Sửa có kiểm soát** | Chỉ chỉnh nguyên nhân đã xác minh, qua thay đổi được duyệt | Diff và bản ghi hành động |
| **8. Thử lại** | `ssh`/`ansible.builtin.ping` trên một host trước, rồi cả batch | Connection result, host count |
| **9. Hậu kiểm** | Test chức năng dịch vụ và kết quả cấu hình sau khi khôi phục | Service/port/API health, logs |
| **10. Phòng tái diễn** | Cập nhật provisioning, inventory, trust store, monitor | Ticket khép lại, owner, runbook |

Nếu host bị mất sau khi bạn vừa thay firewall hoặc SSH daemon, **đừng tiếp tục gửi thay đổi vào hàng loạt máy khác**. Dùng console/OOB hoặc rollback bản địa đã chuẩn bị, xác minh đường quản trị rồi mới phục hồi triển khai.

## 17. Tình huống thực tế: host key lỗi sau khi thay VM

Một đội DevOps quản lý 40 server Linux qua AWX. Họ triển khai bản cấu hình mới lên staging rồi production theo `serial: 5`. Sau khi đội hạ tầng thay một VM, job production báo:

~~~text
app-prod-07: UNREACHABLE!
WARNING: REMOTE HOST IDENTIFICATION HAS CHANGED!
~~~

**Cách xử lý sai:** đặt `host_key_checking = False` trong cấu hình chung để bỏ qua lỗi, sau đó chạy lại toàn bộ 40 server.

**Cách xử lý đúng:**

1. Dừng batch chứa `app-prod-07`, xác định lần thay VM thực sự được phê duyệt.
2. Đối chiếu IP/DNS, cloud instance ID, template và trạng thái provisioning từ nguồn đáng tin.
3. Lấy fingerprint host key mới qua console/OOB hoặc workflow provisioning có xác thực, không chỉ qua `ssh-keyscan`.
4. Xác nhận known_hosts của **execution node/EE** đang giữ key cũ; cập nhật đúng entry theo cơ chế trust store tổ chức.
5. Dùng Ansible kiểm tra trên chính host đó, xác nhận đúng user, key và khả năng chạy module.
6. Kiểm tra service quan trọng trên VM mới; sau đó triển khai canary/batch theo kế hoạch và lưu evidence.

Nếu sau khi đổi VM, fingerprint mới **không khớp** với nguồn provisioning tin cậy, coi đây là sự cố cần điều tra an ninh thay vì sửa known_hosts để lệnh chạy được. Điều quan trọng không phải làm mất thông báo lỗi mà là **khôi phục một kết nối đến đúng host được xác thực**.

## 18. Những sai lầm cần tránh

1. **Tăng timeout cho mọi lỗi.** Không tác dụng khi user key sai hoặc host key mismatch; khiến thời gian chờ kéo dài.
2. **Tắt host key checking.** Che cảnh báo giả mạo và làm yếu SSH trust model.
3. **Xóa toàn bộ known_hosts.** Mất lịch sử định danh của nhiều host, gây lỗi mới và tạo vùng tin cậy không được kiểm chứng.
4. **Lấy `ssh-keyscan` làm bằng chứng danh tính.** Key được thu trên đường kết nối cần xác minh chưa phải nguồn tin cậy.
5. **Chỉ thử trên laptop.** Không phản ánh DNS, mạng, credential và trust store của EE/Runner.
6. **Thay private key khi TCP timeout.** Sai lớp nguyên nhân; tốn thời gian và có thể làm nhiều host khác mất quyền.
7. **Gộp lỗi SSH với `sudo`/Python.** Chọn sai lớp xử lý và cấp quyền không cần thiết.
8. **Chạy lại toàn bộ inventory sau một lỗi.** Có thể lặp tác động ngoài ý muốn; cần khoanh vùng và đánh giá batch.
9. **Bật `-vvvv` rồi đăng log công khai.** Tiết lộ cấu trúc mạng và dữ liệu nhạy cảm.
10. **Bỏ qua unreachable để pipeline xanh.** Bỏ sót host nhưng vẫn tuyên bố cấu hình đã nhất quán.

## 19. Bài tập thực hành

1. **Lập bảng phân loại:** cho mười thông điệp gồm `Connection refused`, `timed out`, `Host key verification failed`, `Permission denied (publickey)`, `sudo: password required` và `python not found`. Xác định lớp lỗi, lệnh kiểm tra an toàn và những gì chưa thể kết luận.
2. **Inventory và verbose:** dùng hai Linux VM lab, tạo inventory `app_linux`; chạy `ansible-inventory --graph`, `--list-hosts` và `ansible -m ping -vvvv`, lọc các phần log có thể lộ user/IP trước khi lưu.
3. **Cổng sai:** đổi `ansible_port` của một VM lab thành một cổng không có listener. So kết quả `nc`, `ssh -vvv` và Ansible; giải thích `refused` với `timeout`.
4. **Host key trong lab:** thay một SSH host key trên VM thử nghiệm **qua console có quyền**, quan sát cảnh báo OpenSSH và thực hành quy trình xác minh fingerprint qua kênh độc lập trước khi cập nhật known_hosts. Không thử thay khóa production.
5. **User key sai:** gán một private key thử nghiệm không khớp authorized_keys trên VM lab, xác nhận thông điệp authentication failure; phân biệt với host key verification.
6. **Bastion:** thiết kế lab với jump host; viết `ansible_ssh_common_args` và mô tả cách kiểm tra riêng host key bastion và target. Thử trường hợp target không thể truy cập trực tiếp nhưng qua bastion thành công.
7. **Reboot và preflight:** trên VM lab, thử `wait_for_connection` sau reboot; đặt timeout/retry hợp lý và chứng minh nó không chữa DNS sai hoặc host key mismatch.
8. **AWX/Controller:** giả định laptop SSH được nhưng EE không; liệt kê tối thiểu tám điểm khác biệt cần kiểm tra (DNS, subnet, firewall, known_hosts, key, ProxyJump, image, user, SSH config...).
9. **Giải quyết theo batch:** với một inventory 20 host có 3 host unreachable, thiết kế runbook dừng rollout và khôi phục an toàn mà không bỏ sót host.
10. **Bảo mật logs:** lấy một log `ssh -vvv` giả định, xác định thông tin nào được phép ghi vào ticket và thông tin nào cần che/không thu thập.

## 20. Câu hỏi tự kiểm tra

**Hỏi:** `UNREACHABLE!` có luôn nghĩa máy đích tắt nguồn không?

**Đáp:** Không. Nó có thể do DNS, route, TCP port, SSH host key, xác thực user, bastion, proxy hoặc lỗi thiết lập connection. Phải đọc message nguyên nhân và kiểm tra theo lớp.

**Hỏi:** Có thể coi `ssh-keyscan` là cách sửa an toàn khi host key thay đổi không?

**Đáp:** Không. Nó thu thập public key trên đường kết nối nhưng **không tự xác minh** server identity. Cần đối chiếu fingerprint từ nguồn độc lập đáng tin trước khi cập nhật trust store.

**Hỏi:** TCP port 22 mở có chứng minh Ansible sẽ chạy module được không?

**Đáp:** Không. Sau TCP còn SSH handshake, host key verification, user authentication, session và Python/module hoặc become. Cần kiểm tra từng bước.

**Hỏi:** Vì sao `ssh` trên laptop thành công mà Job AWX báo host key failed?

**Đáp:** EE/execution node có thể dùng known_hosts, DNS, SSH config, bastion và credential khác laptop. Phải kiểm tra đúng điểm thực thi và trust store của job.

**Hỏi:** Khi `Permission denied (publickey)` xảy ra, nên tăng `ansible_ssh_timeout` hay kiểm tra gì?

**Đáp:** Nên kiểm tra `ansible_user`, private/public key, `authorized_keys` và SSH authentication policy. Đây là lỗi xác thực, không phải dấu hiệu chủ yếu của TCP timeout.

**Hỏi:** `ansible.builtin.ping` khác ping hệ điều hành thế nào?

**Đáp:** Ansible ping kiểm tra khả năng chạy module trên managed host, thường cần kết nối SSH và Python với Linux; nó **không** gửi ICMP echo.

**Hỏi:** Có thể dựa vào `block/rescue` để tự rollback nếu một thay đổi firewall làm mất SSH không?

**Đáp:** Không chắc. Host unreachable thường không đi theo nhánh rescue như lỗi task thông thường; Ansible cũng không thể gửi lệnh rollback khi không còn kênh quản trị. Cần OOB/console hoặc cơ chế khôi phục bản địa đã chuẩn bị.

**Hỏi:** Khi nào tăng connect timeout là hợp lý?

**Đáp:** Khi đã đo được kết nối có độ trễ/handshake chậm hợp lệ và nguồn chậm được hiểu rõ. Tăng timeout không giúp khi IP sai, firewall drop vĩnh viễn hoặc host key không khớp.

**Ghi nhớ:** Hãy xử lý lỗi SSH của Ansible **theo lớp và từ đúng execution environment**: xác nhận inventory và DNS, kiểm tra route/TCP, phân tích SSH transport và host key, kiểm tra user authentication, rồi mới tới Python/become/module. Với **host key mismatch, xác minh fingerprint qua kênh độc lập trước khi sửa known_hosts**; không tắt xác minh để khiến pipeline xanh. Một hệ thống vận hành nhiều máy an toàn cần preflight, giới hạn batch, nguồn tin cậy cho host identity, kiểm tra hậu phục hồi và nhật ký không rò rỉ secret.

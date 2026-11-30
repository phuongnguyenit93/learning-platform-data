# Đăng nhập bằng SSH key và quản trị kết nối an toàn trên Alibaba Cloud ECS

> **Chương:** Máy chủ ảo ECS
>
> **Module:** `CLOUD_PROVIDERS_ALIBABA`
>
> **Bối cảnh học tập:** Xây dựng và vận hành ứng dụng trên Alibaba Cloud, từ tài khoản, phân quyền, VPC, ECS, OSS, cơ sở dữ liệu đến container, serverless và sự kiện; thực hành hạ tầng an toàn, mở rộng được, có giám sát và kiểm soát chi phí.

Một kỹ sư cần truy cập máy chủ Linux ECS để kiểm tra ứng dụng Spring Boot, đọc nhật ký hệ thống hoặc xử lý sự cố. Cách đơn giản nhất đôi khi là mở TCP/22 ra Internet và nhập mật khẩu `root`, nhưng đó là một điểm rủi ro lớn: máy bị dò quét liên tục, mật khẩu có thể bị lộ, khó quy trách nhiệm cho từng người và dễ làm gián đoạn vận hành khi thay tài khoản.

**SSH key pair** cho phép xác thực bằng mật mã khóa công khai, tránh truyền hoặc lưu mật khẩu đăng nhập của người dùng trên nhiều máy chủ. Tuy nhiên **SSH key không tự biến một kết nối thành an toàn**: cần kiểm soát đường mạng, xác minh danh tính *máy chủ* qua host key, phân quyền user trong Linux, vòng đời khóa, quyền RAM và nhật ký vận hành. Khi không cần mở cổng 22, Alibaba Cloud còn cung cấp **Session Manager/Workbench** để quản trị ECS mà không cần public IP.

Bài viết tập trung vào **Linux ECS**; Windows có cơ chế đăng nhập mặc định qua RDP và không thể áp dụng trực tiếp thao tác quản lý ECS key pair từ console như Linux. Các ví dụ dùng IP và tên giả định, không phải thông tin xác thực hoạt động.

## 1. Kết quả học tập

Sau bài này, người học có thể:

1. Phân biệt **SSH user key pair**, **SSH server host key**, **key passphrase**, **ECS key pair resource**, RAM role và security group.
2. Tạo hoặc nhập một SSH key pair cho ECS Linux, quản lý private key an toàn và biết khi nào việc gắn key yêu cầu khởi động lại.
3. Dùng OpenSSH trên Windows/macOS/Linux để đăng nhập đúng user, đúng endpoint và xác minh fingerprint.
4. Thiết kế kết nối **SSH trực tiếp giới hạn nguồn**, **SSH qua VPN/bastion**, hoặc **Workbench/Session Manager không mở public SSH**.
5. Cấu hình và kiểm tra `authorized_keys`, quyền file, `sshd_config`, SSH client `config` và `ssh-agent` đúng phạm vi.
6. Xử lý các lỗi `Permission denied (publickey)`, `Connection timed out`, `Connection refused`, `Host key verification failed` và khóa thất lạc.
7. Áp dụng nguyên tắc least privilege, quản lý khóa theo vòng đời, MFA, auditing, rollback và kiểm soát chi phí.

## 2. SSH thực sự xác thực những gì?

SSH bảo vệ phiên quản trị bằng mã hóa và xác thực. Có **hai nhóm khóa** độc lập thường bị nhầm:

| Đối tượng | Khóa nằm ở đâu? | Mục đích | Rủi ro nếu nhầm |
|---|---|---|---|
| **User private key** | Máy cá nhân hoặc thiết bị quản lý khóa an toàn | Chứng minh client được phép đăng nhập | Lộ private key có thể cho người khác đóng giả user |
| **User public key** | `~/.ssh/authorized_keys` của tài khoản Linux đích, hoặc do ECS quản lý key pair | Server xác minh chữ ký khi user đăng nhập | Xóa nhầm public key có thể làm mất khả năng đăng nhập |
| **Server host private key** | Trên ECS, thường dưới `/etc/ssh/ssh_host_*_key` | Chứng minh server là đúng máy mà client định kết nối | Nếu bị đánh cắp, máy khác có thể giả danh server |
| **Server host public key/fingerprint** | ECS phát cho client; fingerprint có thể xem từ nguồn được xác minh | Client xác nhận server, ngăn man-in-the-middle | Bấm đồng ý fingerprint mới một cách mù quáng có thể gặp máy giả |
| **Passphrase** | Người sở hữu private key biết, hoặc hệ quản lý khóa xử lý | Mã hóa private key tại nơi lưu | Không thay thế MFA và quản lý quyền truy cập |

Luồng đơn giản:

```mermaid
sequenceDiagram
    actor Dev as Kỹ sư dùng OpenSSH
    participant ECS as SSHD trên Linux ECS
    participant Auth as authorized_keys
    Dev->>ECS: TCP/22 + SSH handshake
    ECS-->>Dev: Server host public key
    Dev->>Dev: So sánh fingerprint với nguồn tin cậy
    Dev->>ECS: Đề xuất user + user public key
    ECS->>Auth: Kiểm public key được cấp cho user?
    Auth-->>ECS: Có hoặc không
    ECS->>Dev: Challenge/dữ liệu cần ký trong SSH protocol
    Dev->>Dev: Ký bằng user private key cục bộ
    Dev->>ECS: Chữ ký xác thực
    ECS-->>Dev: Session được phép hoặc từ chối
```

Trong quá trình này, **private key của user không cần được copy lên ECS**. Server lưu public key, còn private key ở máy client. Khi sử dụng SSH agent, client có thể nhờ agent thực hiện thao tác ký mà ứng dụng SSH không cần đọc lại passphrase ở mỗi lần kết nối.

**Lưu ý:** `~/.ssh/known_hosts` ở máy client lưu **host key** của máy chủ, không lưu user public key. `authorized_keys` trên ECS lưu **user public key** có quyền đăng nhập, không chứa fingerprint host key để client xác minh.

## 3. Ba ranh giới bảo mật trước khi SSH thành công

Để một phiên SSH hoạt động đúng và an toàn, phải đồng thời xét **mạng**, **danh tính**, và **quyền trong hệ điều hành**:

| Kiểm soát | Câu hỏi cần trả lời | Ví dụ |
|---|---|---|
| **Network reachability** | Máy client có route đến private/public IP ECS và TCP port SSH không? | VPN, EIP, security group, NACL, host firewall |
| **Server authenticity** | Client có chắc đang nói chuyện với đúng ECS? | Kiểm SHA256 fingerprint của SSH host key |
| **User authentication** | Server có chấp nhận user public key tương ứng private key? | `authorized_keys`, cấu hình key pair, `PubkeyAuthentication` |
| **OS authorization** | User sau đăng nhập được làm những gì? | Tài khoản `ecs-user`, `sudo` giới hạn, quyền file |
| **Cloud authorization** | Ai được đổi key pair, mở security group, mở Session Manager? | RAM policy, MFA, ActionTrail |
| **Session audit** | Ai kết nối, lúc nào, đã làm gì? | `sshd`/journald, Bastionhost, Session Manager record |

Một RAM user có quyền tạo ECS hoặc liên kết key pair **không tự động** có tài khoản Linux để đăng nhập, và một private SSH key hợp lệ **không tự cấp quyền** chỉnh RAM/VPC/OSS. Đây là hai miền phân quyền khác nhau.

### 3.1. Tại sao SSH key không thay thế hạn chế TCP/22?

Nếu security group cấp `0.0.0.0/0:22`, mọi địa chỉ IPv4 trên Internet đều có thể thử bắt tay với SSH daemon. Dù user authentication dùng key, hạ tầng vẫn chịu dò quét, lỗ hổng `sshd` nếu tồn tại và sự cố cấu hình. Do đó ưu tiên **đóng SSH inbound công khai** và dùng Session Manager, VPN hoặc Bastionhost; nếu lab bắt buộc SSH công khai, chỉ allow đúng IP nguồn.

Với IPv6, cần kiểm soát tương tự nguồn `::/0`; chặn IPv4 không có nghĩa đã chặn toàn bộ Internet nếu ECS có IPv6 public.

## 4. Chọn phương thức kết nối ECS phù hợp

Alibaba Cloud cung cấp nhiều cách truy cập ECS. Tên tính năng và quyền RAM có thể khác theo phiên bản console, nên kiểm tra ở Region/tài khoản cụ thể.

| Phương thức | Cần public IP trên ECS? | Cần inbound TCP/22 trên ECS? | Khi nào dùng |
|---|---|---|---|
| **OpenSSH/Xshell trực tiếp từ Internet** | Có public IP/EIP và mạng cho phép | Có, chỉ từ nguồn được phép | Lab/ngữ cảnh cụ thể có nhu cầu SSH trực tiếp |
| **OpenSSH qua VPN/Express Connect** | Không | Có từ dải IP quản trị riêng | Đội vận hành đã có kết nối riêng vào VPC |
| **OpenSSH qua Bastionhost/jump host** | ECS đích không cần public IP | Chỉ từ bastion/nguồn private thích hợp | Nhiều máy, nhiều operator, cần kiểm soát truy cập tập trung |
| **Workbench bằng SSH** | Có thể không cần | Có từ nguồn Workbench theo kiểu kết nối hỗ trợ | Kết nối nhanh bằng browser, cần kiểm SG và quyền RAM |
| **Workbench password-free** | Không cần | Không cần nếu dùng Session Manager; phương án dự phòng có thể dùng temporary SSH key | Công việc quản trị không muốn quản lý password/key lâu dài |
| **Session Manager** | **Không** | **Không** | Lựa chọn ưu tiên khi có Cloud Assistant Agent/permission |
| **VNC từ ECS console** | Không | Không dựa trên `sshd`/port 22 | Khôi phục khi SSH/config/network hỏng; bảo vệ bằng RAM và MFA |

**Session Manager** là tính năng dựa trên Cloud Assistant và WebSocket Secure, dùng RAM authentication và không cần nhận kết nối inbound 22. ECS cần Agent chạy bình thường và đường outbound tới Cloud Assistant service. Session Manager có thể ghi session khi bật tính năng chuyển/lưu record; không mặc định có đủ lịch sử lệnh chi tiết nếu chưa cấu hình.

Workbench là công cụ kết nối browser, **không phải một cách xác thực duy nhất**: có phương thức SSH key, password, hoặc password-free; phương thức password-free thường ưu tiên Session Manager, khi không có sẽ dùng temporary key theo khả năng phiên bản.

### 4.1. Kiến trúc được khuyến nghị cho ứng dụng Spring Boot

```mermaid
flowchart TD
    User["Khách hàng Internet"] --> ALB["Internet-facing ALB :443"]
    ALB --> API["ECS Spring Boot trong private vSwitch\nChỉ nghe cổng API nội bộ"]
    Admin["Kỹ sư vận hành + RAM/MFA"] --> SM["ECS Session Manager\nhoặc Bastionhost/VPN"]
    SM --> API
    API --> RDS["RDS private endpoint"]
    API --> OSS["OSS qua internal endpoint + RAM role"]
    InternetSSH["Internet tùy ý :22"] -.->|"Bị chặn tại SG"| API
```

Trong kiến trúc này, người dùng Internet chỉ chạm điểm vào ALB, **không SSH trực tiếp** đến ECS ứng dụng. Đường quản trị tách biệt đường phục vụ người dùng. Khi cần xem log Spring Boot, đội vận hành đi qua Session Manager hoặc đường private do tổ chức quản lý.

## 5. Chuẩn bị khóa: tạo, tải và bảo vệ private key

### 5.1. Khóa do ECS console tạo

Đối với Linux ECS:

1. Mở **ECS console → Network & Security → Key Pairs** (hoặc trang **Key Pairs** theo bố cục hiện tại), chọn đúng Region.
2. Chọn **Create Key Pair → Auto-create** và đặt tên dễ hiểu, ví dụ `lab-ecs-ssh-2026`.
3. Sau khi tạo, browser tải file private key `lab-ecs-ssh-2026.pem` về máy quản trị.
4. Chuyển file đến nơi lưu an toàn, đặt quyền chỉ chủ sở hữu đọc; không upload file vào ECS/OSS/Git/chat/ticket.
5. Ghi tên key pair, Region, người sở hữu, mục đích và thời điểm xoay khóa trong sổ quản lý của tổ chức.

Khóa private được cấp khi tạo cặp khóa từ ECS console phải được bảo quản ngay. **Không giả định có thể tải lại private key từ Alibaba Cloud bất kỳ lúc nào.** Nếu mất private key, cần khôi phục bằng key mới/đường quản trị dự phòng, không thể suy ra lại private key từ public key.

Alibaba Cloud auto-created ECS key pair thường là **RSA 2048-bit**. Với máy client/sshd mới, thuật toán khác cũng có thể hỗ trợ theo OpenSSH, nhưng **dịch vụ import key pair của ECS chỉ hỗ trợ các dạng key trong danh sách chính thức**; không mặc định ED25519 có thể import vào ECS console chỉ vì OpenSSH phía client hỗ trợ.

### 5.2. Tạo key cục bộ rồi import **public key**

Nếu tổ chức muốn quản lý private key ngay trên máy client hoặc HSM, có thể tự tạo RSA key bằng OpenSSH:

```bash
# Chạy ở máy quản trị, KHÔNG chạy trên ECS đích
ssh-keygen -t rsa -b 3072 -a 64 \
  -f ~/.ssh/lab-ecs-rsa \
  -C "lab-ecs-admin-2026"
```

Nhập **passphrase mạnh** khi `ssh-keygen` yêu cầu. Kết quả:

- `~/.ssh/lab-ecs-rsa`: **private key** — không gửi cho server hay đăng lên kho mã nguồn.
- `~/.ssh/lab-ecs-rsa.pub`: **public key** — có thể import vào ECS console hoặc thêm vào `authorized_keys`.
- `-a 64`: tăng số vòng KDF cho định dạng private key OpenSSH, khiến thử đoán passphrase tốn tài nguyên hơn.

Nếu client OpenSSH hoặc quy trình import trong tổ chức không hỗ trợ định dạng này, sử dụng cách tạo key mà Alibaba Cloud tài liệu xác nhận; không làm giảm chất lượng bảo vệ private key một cách vô thức.

Để xem fingerprint của user **public key** (khác host key):

```bash
ssh-keygen -lf ~/.ssh/lab-ecs-rsa.pub -E sha256
```

Kiểm tra nội dung public key (chỉ public key được chia sẻ có kiểm soát):

```bash
cat ~/.ssh/lab-ecs-rsa.pub
```

Vào trang **Key Pairs → Create Key Pair → Import Existing Public Key**, dán phần public key theo định dạng hỗ trợ; không dán phần bắt đầu bằng `-----BEGIN OPENSSH PRIVATE KEY-----`.

### 5.3. Tư duy vòng đời khóa

Mỗi người vận hành nên có khóa riêng hoặc cơ chế quản trị danh tính tập trung. Không chia sẻ chung một file private key cho cả nhóm. Quy trình nên có:

- **Owner:** ai giữ khóa và được phép dùng cho môi trường nào.
- **Lifecycle:** tạo → cấp quyền → sử dụng → rà soát → xoay → thu hồi.
- **Protection:** passphrase, ổ đĩa mã hóa, key store hoặc hardware-backed key phù hợp.
- **Rotation:** tạo key mới, kiểm tra đăng nhập mới, rồi xóa public key cũ; không làm ngược.
- **Revocation:** khi nhân viên rời nhóm hoặc key lộ, thu hồi quyền máy chủ, cloud và đường quản trị liên quan.
- **Backup/recovery:** chỉ dự phòng theo quy định tổ chức; có emergency access độc lập để tránh khóa vĩnh viễn.

**Không đưa private SSH key vào `user-data`, Docker image, CI/CD environment bình thường hoặc secret store mở rộng quyền truy cập.** Với workload ECS gọi OSS/RDS API, dùng **instance RAM role** và STS thay vì lấy SSH key làm credential gọi dịch vụ.

## 6. Gắn key pair cho Linux ECS

### 6.1. Tạo instance mới với key pair

1. Chọn Region/VPC/vSwitch, image Linux và Security Group.
2. Chọn logon method **Key Pair**, key pair đúng Region.
3. Ưu tiên account `ecs-user` không phải root nếu image/luồng tạo hỗ trợ.
4. Không mở port 22 cho Internet nếu dùng Session Manager; nếu thực hành SSH trực tiếp, hạn chế source CIDR.
5. Tạo instance, chờ `Running`/health bình thường, đối chiếu thông tin đăng nhập và private IP/public IP theo phương thức định sử dụng.

**Key pair resource phải cùng Region với ECS**. Chọn đúng tên key pair, đúng tài khoản/Region trước khi tạo instance. Hành vi gắn key có thể ảnh hưởng password-based SSH authentication, nên cần biết đường quản trị dự phòng.

### 6.2. Gắn hoặc thay key trên instance đang tồn tại

Trong **ECS console → Instances**, chọn instance Linux → thao tác **Bind Key Pair** (hoặc Attach/Replace theo giao diện), chọn đúng key.

**Điểm quan trọng:** gắn/thay key pair bằng ECS console/API trên instance đã chạy **yêu cầu restart** để thay đổi có hiệu lực. Restart có thể làm gián đoạn Spring Boot, kết nối database và traffic; cần lịch bảo trì, health check, phương án rollback và chụp snapshot khi phù hợp. Khi instance ở trạng thái `Stopped`, việc start sau gắn key sẽ áp dụng cấu hình mới.

- ECS console quản lý **tối đa một key pair gắn với một instance** theo cơ chế attach/bind.
- **Gắn key mới sẽ thay thế key pair được gắn trước** theo cơ chế console/API, không mặc định cộng dồn các public key.
- API `AttachKeyPair` có thể áp dụng nhiều instance và **thành công một phần**; HTTP 200 không đảm bảo mọi instance đã gắn. Kiểm `FailCount`/`Results` và trạng thái từng instance.
- Theo tài liệu API, thao tác attach có thể **vô hiệu hóa đăng nhập bằng mật khẩu** qua cơ chế ECS quản lý; cần chuẩn bị phương án truy cập an toàn trước khi thực hiện.

Với yêu cầu cấp thêm **nhiều người dùng/khóa** mà không restart, sử dụng phương án thêm public key vào `authorized_keys` của user Linux đích qua đường quản trị đang hoạt động, thay vì lặp thao tác console có nguy cơ thay thế khóa.

### 6.3. Gắn public key thủ công cho user riêng

Khi đã có một phiên quản trị hợp lệ qua Session Manager/Workbench hoặc SSH, người quản trị có thể cấp khóa cho account Linux riêng, ví dụ `deploy`. Thao tác trên ECS:

```bash
# Chạy trên ECS bằng người có quyền quản trị, chỉ trong lab được phép
sudo useradd -m deploy

# Tạo thư mục .ssh với owner/quyền đúng
sudo install -d -m 700 -o deploy -g deploy /home/deploy/.ssh

# Tạo file authorized_keys; giữ ownership đúng
sudo install -m 600 -o deploy -g deploy /dev/null \
  /home/deploy/.ssh/authorized_keys
```

Sau đó mở file bằng trình soạn thảo phù hợp và thêm **một dòng public key** nhận từ người được cấp quyền. Không copy private key lên máy. Kiểm tra:

```bash
sudo chown -R deploy:deploy /home/deploy/.ssh
sudo chmod 700 /home/deploy/.ssh
sudo chmod 600 /home/deploy/.ssh/authorized_keys
sudo ls -ld /home/deploy /home/deploy/.ssh
sudo ls -l /home/deploy/.ssh/authorized_keys
```

Nếu user `deploy` đã tồn tại hoặc `authorized_keys` đã có nội dung, **không chạy thao tác tạo file rỗng `install ... /dev/null` lên file cũ**; phải nối thêm dòng một cách có kiểm soát để không xóa key đang hoạt động. Ví dụ trên chỉ dành cho user lab **mới hoàn toàn**. Tên group mặc định có thể khác nếu image Linux không tự tạo group cùng tên; kiểm lại `id deploy` trước khi dùng `chown`.

Đường `/home/deploy` cũng không được có quyền ghi không phù hợp theo yêu cầu kiểm tra của `sshd`. Trước khi xóa public key cũ, hãy mở phiên mới bằng key mới và xác nhận hoạt động.

## 7. Thiết kế đường mạng cho SSH an toàn

### 7.1. Lab kết nối SSH trực tiếp với public IP

Để thực hành OpenSSH trực tiếp, ECS Linux có EIP/public IP, có route Internet và SSH daemon lắng nghe cổng 22. Thiết lập Security Group:

| Trường | Giá trị ví dụ | Giải thích |
|---|---|---|
| Direction | Inbound | Cho phép từ client vào ECS |
| Action | Allow | Cấp quyền có điều kiện |
| Protocol | TCP | SSH dùng TCP |
| Port range | 22/22 | Hoặc cổng SSH thực tế nếu đổi |
| Source | `198.51.100.24/32` | **Địa chỉ IPv4 công khai của máy quản trị** (giả định tài liệu) |
| Destination | ECS/ENI trong security group | Chỉ áp dụng instance được gắn SG |

**Không dùng `198.51.100.24/32` nguyên xi** khi cấu hình: nó thuộc dải tài liệu. Hãy xác định IP public thực của máy quản trị qua một phương thức tin cậy rồi nhập `<YOUR_PUBLIC_IP>/32`. Với VPN, source có thể là IP egress của VPN, không phải IP Wi‑Fi trước NAT.

Không dùng inbound `0.0.0.0/0` hoặc `::/0` chỉ để thử cho dễ. Một kết nối chỉ thành công nếu cả Security Group, NACL, network route, public IP và host firewall cho phép.

### 7.2. Production: private ECS, không gắn EIP

Với ứng dụng Spring Boot ở private vSwitch:

1. Để ECS ứng dụng **không có public IP/EIP**.
2. Dùng **Session Manager** nếu Cloud Assistant Agent/permissions phù hợp.
3. Hoặc dùng **VPN/Express Connect** đưa máy quản trị vào mạng riêng và mở TCP/22 chỉ từ CIDR quản trị.
4. Hoặc dùng **Bastionhost**/jump host với xác thực riêng, giới hạn SSH đến target ECS chỉ từ bastion SG/IP.
5. Không cho môi trường development tự động có quyền SSH vào production; tách RAM identity, SG, VPC và đường kiểm toán.
6. Theo dõi NAT egress và route riêng cho máy chủ khi cần cập nhật package, không gắn EIP chỉ vì cần outbound.

**Lưu ý Workbench:** khi Workbench dùng SSH, Security Group có thể cần allow nguồn IP của máy chủ Workbench theo mô hình public/private. Dải IP của Workbench có thể thay đổi theo tài liệu và Region; **không tự tạo rule rộng `0.0.0.0/0`**. Nếu dùng Workbench password-free qua Session Manager, yêu cầu inbound SSH không áp dụng, nhưng Cloud Assistant cần outbound kết nối dịch vụ.

## 8. SSH từ máy client: Windows, macOS và Linux

### 8.1. Kiểm soát file private key

Trên Linux/macOS, lưu key tại `~/.ssh/lab-ecs-rsa` và đặt quyền:

```bash
chmod 700 ~/.ssh
chmod 600 ~/.ssh/lab-ecs-rsa
```

Nếu key từ ECS console là file `.pem`, dùng tên thực như `~/.ssh/lab-ecs-ssh-2026.pem`. Trên Windows 10/11, OpenSSH có sẵn trong nhiều bản cài; lưu private key dưới `C:\Users\<username>\.ssh\` và hạn chế ACL NTFS để tài khoản khác không đọc được. Không chạy `chmod` bằng cách giả định nó có tác dụng với ACL NTFS trong PowerShell.

### 8.2. SSH bằng key từ CLI

Ví dụ từ Linux/macOS hoặc Windows PowerShell có OpenSSH:

```bash
ssh -i ~/.ssh/lab-ecs-rsa \
  -o IdentitiesOnly=yes \
  -o StrictHostKeyChecking=ask \
  ecs-user@<ECS_PUBLIC_IP>
```

- `-i`: private key của user được gắn với ECS/user.
- `IdentitiesOnly=yes`: tránh client tự thử hàng loạt key từ agent, gây `Too many authentication failures`.
- `StrictHostKeyChecking=ask`: yêu cầu xác nhận host key mới (không phải tắt kiểm tra).
- `ecs-user`: chỉ đúng nếu image được tạo với user `ecs-user`; có image mặc định `root` hoặc user riêng. **Ưu tiên non-root**.
- `<ECS_PUBLIC_IP>`: thay IP thật, chỉ dùng trực tiếp từ Internet nếu instance được cấp public address và SG cho phép.

Nếu kết nối qua VPN/bastion, thay bằng private IP/hostname và đường kết nối phù hợp. Không dùng public IP giả `203.0.113.10` như địa chỉ dịch vụ đang chạy.

Khi kết nối lần đầu, SSH sẽ hiển thị fingerprint của **server host key**. **Chỉ nhập `yes` sau khi đã đối chiếu fingerprint qua nguồn độc lập đáng tin cậy**, chẳng hạn ECS Instance System Logs hoặc kênh console quản trị theo quy trình.

### 8.3. Xác minh host key fingerprint

Một ví dụ lời nhắc của OpenSSH:

```text
The authenticity of host '203.0.113.10' can't be established.
ED25519 key fingerprint is SHA256:... (example only)
Are you sure you want to continue connecting (yes/no/[fingerprint])?
```

Để xác minh:

1. Mở **ECS console → Instances**, chọn instance đúng Region/ID.
2. Sử dụng **Obtain Instance System Logs**, tìm khu vực `BEGIN SSH HOST KEY FINGERPRINTS` nếu image ghi thông tin này trong boot logs.
3. So sánh **đúng thuật toán + SHA256 fingerprint** với dòng SSH client hiển thị.
4. Nếu hệ thống không ghi log fingerprint, nhờ người vận hành có **kênh truy cập độc lập đã tin cậy** chạy `ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub -E sha256` (hoặc host key algorithm tương ứng).
5. Nếu không thể xác minh, **không tự đồng ý**; xác định nguồn tin cậy trước.

**Phân biệt:** fingerprint `ssh-keygen -lf ~/.ssh/lab-ecs-rsa.pub` là fingerprint của **user key**; fingerprint từ `/etc/ssh/ssh_host_*.pub` là của **server host key**. Hai giá trị bình thường phải khác nhau.

Khi client báo `WARNING: REMOTE HOST IDENTIFICATION HAS CHANGED!`, có thể instance đã rebuild/reimage hoặc IP đã được gán lại, **nhưng cũng có thể gặp MITM**. Không tắt `StrictHostKeyChecking`, không xóa toàn bộ `known_hosts` theo phản xạ. Xác minh thay đổi hợp lệ qua console/log và quản trị viên; chỉ sau đó mới cập nhật riêng entry cũ, ví dụ:

```bash
# Chỉ dùng SAU KHI xác minh host key mới qua kênh tin cậy
ssh-keygen -R <ECS_PUBLIC_IP>
```

Đừng coi `ssh-keyscan` lấy key qua cùng đường mạng chưa kiểm chứng là bằng chứng danh tính độc lập.

### 8.4. SSH client config để giảm nhập nhầm

Tạo `~/.ssh/config` trên Linux/macOS, hoặc `C:\Users\<username>\.ssh\config` trên Windows:

```sshconfig
Host lab-ecs
    HostName 203.0.113.10
    User ecs-user
    Port 22
    IdentityFile ~/.ssh/lab-ecs-rsa
    IdentitiesOnly yes
    StrictHostKeyChecking ask
    ForwardAgent no
```

Sau khi thay HostName bằng IP/hostname thực, dùng:

```bash
ssh lab-ecs
```

**Không** đặt `StrictHostKeyChecking no` hoặc `UserKnownHostsFile /dev/null` trong config để bỏ qua cảnh báo. `ForwardAgent no` giảm rủi ro sử dụng agent từ máy đích; chỉ bật forwarding nếu có nhu cầu rõ, đã hiểu rằng remote root/user có thể sử dụng agent socket để yêu cầu ký trong thời gian session còn mở.

### 8.5. ssh-agent và passphrase

Để tránh nhập passphrase nhiều lần, người dùng có thể dùng SSH agent của hệ điều hành:

```bash
ssh-add ~/.ssh/lab-ecs-rsa
ssh-add -l
```

Agent giữ khóa đã giải mã trong session được bảo vệ để ký yêu cầu; **không gửi passphrase cho ECS**. Đừng nhầm agent với một cơ chế MFA. Với khóa thuộc production, đặt thời hạn cache hoặc dùng hardware-backed keys khi tương thích.

## 9. Tăng cường cấu hình OpenSSH trên ECS

Chỉ thực hiện khi đã có **phiên quản trị dự phòng** và quyền sửa cấu hình Linux. Tùy Linux distribution, file có thể là `/etc/ssh/sshd_config` hoặc file drop-in tại `/etc/ssh/sshd_config.d/*.conf`; cần biết thứ tự ưu tiên cấu hình thực tế.

### 9.1. Những tùy chọn cần hiểu

| Tùy chọn | Tác dụng | Định hướng |
|---|---|---|
| `PubkeyAuthentication yes` | Cho phép user SSH key | Bật cho tài khoản dùng key |
| `PasswordAuthentication no` | Tắt SSH bằng password | Chỉ sau khi key login và recovery đã xác minh |
| `PermitRootLogin no` | Không cho SSH trực tiếp bằng root | Dùng non-root + sudo có kiểm soát |
| `AllowUsers` hoặc `AllowGroups` | Giới hạn user/group được SSH | Áp dụng sau khi kiểm không khóa người cần thiết |
| `X11Forwarding no` | Không cho X11 forwarding | Nếu không có ứng dụng GUI cần X11 |
| `AllowTcpForwarding no` | Ngăn SSH TCP port forwarding | Khi workload không yêu cầu forwarding |
| `AllowAgentForwarding no` | Không cho forward SSH agent tới máy đích | Giảm bề mặt sử dụng agent |
| `PermitEmptyPasswords no` | Cấm mật khẩu rỗng | Luôn nên duy trì |
| `ClientAliveInterval` / `ClientAliveCountMax` | Kiểm soát phiên không phản hồi | Tùy mục tiêu vận hành |

Ví dụ **mẫu định hướng**, không copy máy móc lên instance đang chạy:

```text
PubkeyAuthentication yes
PasswordAuthentication no
PermitRootLogin no
PermitEmptyPasswords no
X11Forwarding no
AllowAgentForwarding no
# Chỉ tắt port forwarding nếu không cần tunnel quản trị:
# AllowTcpForwarding no
```

Trước khi reload SSH, kiểm toàn bộ cấu hình hiệu lực:

```bash
# Kiểm tra cú pháp, không tự ý áp cấu hình mới
sudo sshd -t

# Xem những giá trị cấu hình hiệu lực liên quan
sudo sshd -T | grep -E '^(pubkeyauthentication|passwordauthentication|permitrootlogin|allowagentforwarding)'
```

Sau khi `sshd -t` thành công, kiểm service name và reload một cách có kiểm soát (`sudo systemctl reload sshd` trên một số distro, `sudo systemctl reload ssh` trên distro khác). **Giữ nguyên phiên đang dùng**, mở **phiên thứ hai** với key để xác nhận đăng nhập mới trước khi đóng phiên cũ. Nếu service không khởi động lại được, sử dụng Session Manager/VNC để sửa.

Không chuyển `PasswordAuthentication no` trước khi xác nhận ít nhất một key hợp lệ cho user mục tiêu và đường recovery thật sự hoạt động.

### 9.2. Không dùng root làm tài khoản vận hành thường ngày

Trên Alibaba Cloud, Linux image mặc định có thể dùng `root` hoặc `ecs-user` tùy image/thiết lập lúc tạo. Dùng account cá nhân/role vận hành để hạn chế blast radius. Cấu hình `sudo` chỉ cho command cần thiết; việc có SSH key vào `ecs-user` không nên tự động biến user đó thành root vĩnh viễn.

Theo dõi `sudo` và nhật ký đăng nhập; kết nối bằng account dùng chung làm khó quy trách nhiệm, dù mọi người dùng các private key khác nhau nếu không gắn danh tính vào log.

## 10. Workbench và Session Manager: không cần SSH inbound công khai

### 10.1. Session Manager cho ECS private

**Session Manager** (Cloud Assistant) kết nối ECS không public IP và không cần mở inbound TCP/22. Client truy cập Session Manager bằng quyền RAM; Cloud Assistant Agent trên ECS chủ động mở WebSocket Secure tới service. Điều kiện:

1. ECS `Running` và Cloud Assistant Agent đã cài/hoạt động bình thường.
2. Tính năng Session Manager được bật ở account/Region theo quy định.
3. RAM identity có `ecs:StartTerminalSession` trên instance được phép; console có thể cần thêm `ecs:DescribeCloudAssistantStatus` và `ecs:DescribeUserBusinessBehavior`.
4. Security Group outbound/route cho phép Agent kết nối Cloud Assistant service, điển hình TCP/443 tới địa chỉ nội bộ dịch vụ theo Region. Với advanced SG mặc định deny outbound, phải cấp rule thích hợp.
5. Người vận hành có xác thực RAM/MFA, quota session và policy audit phù hợp.

Cách dùng: **ECS console → Instances → chọn instance → Connect → Session Manager → Secret-free login** (nhãn có thể khác tùy giao diện).

**Vì sao không cần inbound?** Agent chủ động thiết lập kết nối ra dịch vụ, rồi yêu cầu quản trị được chuyển qua kênh đã xác thực. Tuy nhiên **không phải không cần network**: Agent vẫn cần DNS, đường ra và outbound port tới dịch vụ; một SG chặn mọi outbound có thể làm Session Manager lỗi.

Trong Linux, Session Manager thường đăng nhập dưới `ecs-assist-user`, quyền mặc định là user thường. Cần `sudo` theo policy nếu nhiệm vụ đòi hỏi. Không mặc định mọi session sẽ được ghi lại đầy đủ; muốn audit lệnh phải bật **Session Operation Record Delivery** hoặc chức năng tương ứng.

### 10.2. Workbench và temporary key

Workbench hỗ trợ browser SSH, password và **password-free login**. Theo hướng dẫn hiện hành, phương án password-free ưu tiên **Session Manager** nếu có, nếu không có thể dùng **temporary SSH key pair**. Đây là cách tránh phân phối file key lâu dài nhưng vẫn cần kiểm điều kiện Agent/network và RAM.

Workbench SSH thông thường có thể yêu cầu thêm nguồn IP Workbench vào Security Group. Trước khi chấp nhận gợi ý tự động thêm rule, xem **đúng CIDR/port** sẽ được mở; không chấp nhận `0.0.0.0/0` chỉ để thử kết nối.

### 10.3. VNC: phương án khôi phục khi SSH hỏng

VNC do ECS console cung cấp có thể truy cập thiết bị ở mức console khi `sshd` không chạy hoặc Security Group chặn TCP/22. Cần RAM permission và quy trình xác thực liên quan. Vì VNC có thể mở ra một đường truy cập quản trị đặc biệt, chỉ cấp quyền cho người hỗ trợ khẩn cấp, ghi log và thu hồi sau sự cố.

VNC không tự giải quyết việc người vận hành mất tất cả quyền cloud/RAM. Thiết kế emergency access phải bao gồm RAM/MFA recovery và quyền ECS console thích hợp.

### 10.4. Bastionhost cho đội vận hành nhiều ECS

Đối với tổ chức cần kiểm soát truy cập nhiều hệ thống, **Alibaba Cloud Bastionhost** cung cấp điểm vào quản trị tập trung, phân quyền theo user/asset, kiểm soát quyền và audit hoạt động SSH/RDP. Sử dụng Bastionhost khi cần:

- Quy định ai được kết nối đến từng ECS/nhóm máy.
- Phân quyền người vận hành thay vì phát cùng private key `root`.
- Kiểm toán lệnh/session để đáp ứng quy trình nội bộ hoặc yêu cầu tuân thủ.
- Hạn chế SG của ECS chỉ nhận SSH từ Bastionhost/đường private.

Bastionhost là một dịch vụ riêng với khả năng tính phí và cấu hình network/IAM; **không** bắt buộc cho mọi lab nhỏ. Khi hệ thống ít máy và Session Manager đáp ứng đủ nhu cầu, có thể giảm chi phí/bề mặt public bằng việc không vận hành một jump server.

## 11. Phân quyền RAM và hoạt động SSH khác nhau

**RAM policy** quản lý hành động trên tài nguyên Alibaba Cloud như tạo/gắn key pair, sửa Security Group, mở session; **Linux permissions** quản lý hành vi bên trong ECS. Một kỹ sư chỉ cần điều tra log không nên có quyền xóa ECS, attach disk, mở SG `0.0.0.0/0` hoặc bind key cho mọi máy.

Ví dụ policy giới hạn **mở Session Manager** đến một ECS đã xác định (các Action Describe có thể cần `Resource: "*"` theo bảng cấp quyền hiện hành):

```json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": "ecs:StartTerminalSession",
      "Resource": "acs:ecs:*:1234567890123456:instance/i-example12345"
    },
    {
      "Effect": "Allow",
      "Action": [
        "ecs:DescribeCloudAssistantStatus",
        "ecs:DescribeUserBusinessBehavior"
      ],
      "Resource": "*"
    }
  ]
}
```

**Phải thay** Account ID/instance ID giả định và kiểm lại RAM authorization reference cho Region/API hiện tại. Đối với session manager, `ecs:ModifyCloudAssistantSettings` chỉ cấp cho người chịu trách nhiệm bật/tắt tính năng; không thêm vào role vận hành hàng ngày nếu account đã bật.

Rà soát riêng quyền `ecs:AttachKeyPair`/`ecs:DetachKeyPair`, `ecs:AuthorizeSecurityGroup`, `ecs:RebootInstance`, `ecs:InvokeCommand` và `ecs:RunCommand`. Một operator có quyền Cloud Assistant thực thi lệnh có thể thay đổi hệ điều hành mà không cần SSH, nên phải giới hạn thật kỹ.

Đừng nhầm **instance RAM role** dùng cấp STS credential cho workload gọi OSS/API với **SSH user key pair** dùng đăng nhập Linux. Đây là hai loại danh tính/quyền khác nhau dù cùng nằm trên ECS.

## 12. Lab thực hành A — SSH key tới ECS Linux có public IP

**Mục tiêu:** tạo/nhập key pair, SSH được từ một máy client, chứng minh kết nối từ nguồn khác bị từ chối và xác minh host key. Chỉ thực hành trên ECS lab do bạn được phép quản lý; không thay SSH/Security Group của production.

### 12.1. Chuẩn bị

- Một Linux ECS hoạt động, có public IP/EIP tạm cho lab; nếu hệ thống không được phép gắn public IP, **bỏ phần A và dùng Lab B**.
- RAM identity có quyền tạo key pair, gắn key, xem thông tin instance/Security Group nhưng chỉ trong phạm vi lab.
- OpenSSH client trên máy cá nhân; nếu dùng Windows, mở PowerShell/Windows Terminal.
- Security Group chỉ mở TCP/22 từ `<YOUR_PUBLIC_IP>/32`.
- Backup/snapshot hoặc phương án khôi phục khi thao tác trên instance đã chạy.
- Ghi lại Region, instance ID, username thực, IP public và tên key pair nhưng **không ghi private key/passphrase** vào biên bản.

### 12.2. Thực hiện

1. Tạo key pair RSA cục bộ hoặc dùng ECS console tạo `lab-ecs-ssh-2026`. Không lưu khóa private lên server.
2. Gắn key pair lúc tạo ECS hoặc dùng **Bind Key Pair** với instance Linux đang tồn tại và **restart theo lịch**.
3. Kiểm tra ECS đã `Running` và health bình thường sau restart.
4. Trong SG, chỉ allow inbound TCP/22 từ IP công khai của máy client.
5. Kiểm SHA256 fingerprint của **server host key** qua ECS Instance System Logs hoặc kênh độc lập.
6. Thực hiện `ssh -i ... ecs-user@<ECS_PUBLIC_IP>` từ máy client (thay đúng username).
7. Sau đăng nhập, chạy `whoami`, `hostname`, `id` và xác nhận đó là instance mong đợi.
8. Đăng xuất, thử lại với key sai hoặc nguồn chưa được SG cho phép theo ma trận dưới đây.
9. Gỡ EIP/rule public không cần thiết sau lab, giữ snapshot hoặc xóa tài nguyên theo chính sách chi phí.

### 12.3. Kiểm tra quyền

```bash
# Trên máy client: chặn người dùng khác đọc private key
chmod 600 ~/.ssh/lab-ecs-rsa

# Xem public key fingerprint (không phải host fingerprint)
ssh-keygen -lf ~/.ssh/lab-ecs-rsa.pub -E sha256

# Kết nối và in identity OS (thay username/IP thực)
ssh -i ~/.ssh/lab-ecs-rsa -o IdentitiesOnly=yes \
  ecs-user@<ECS_PUBLIC_IP> 'whoami; hostname; id'
```

Lệnh trên chỉ minh họa; username `ecs-user` phải tồn tại trên image. Không chạy trên máy không được phép đăng nhập.

### 12.4. Ma trận ALLOW/DENY

| ID | Điều kiện | Kết quả mong đợi |
|---|---|---|
| S1 | Key đúng + user đúng + IP nguồn trong SG + host key xác minh | **ALLOW** SSH |
| S2 | Key sai, user đúng | **DENY** (publickey) |
| S3 | Key đúng, user không tồn tại | **DENY** |
| S4 | Key đúng, nguồn IP không nằm trong SG | **DENY/timeout** |
| S5 | Key đúng, port SSH bị host firewall chặn | **DENY/timeout** |
| S6 | Server host fingerprint không khớp `known_hosts` | Client **chặn/hiển thị cảnh báo**, cần điều tra |
| S7 | User có thể đăng nhập nhưng không thuộc sudoers | SSH **ALLOW**, lệnh `sudo` bị từ chối |
| S8 | Key mới đã gắn nhưng instance chưa restart theo cơ chế console | Chưa mặc định có thể dùng key mới |
| S9 | Thêm public key thủ công đúng `authorized_keys`/permission | Đăng nhập bằng key mới **ALLOW** sau khi cập nhật đúng |

**Không thực hiện “kiểm thử DENY” bằng cách vô hiệu hóa quyền duy nhất của người đang quản trị máy production**. Với tình huống S5/S8, chuẩn bị Session Manager/VNC trước khi chỉnh.

## 13. Lab thực hành B — Quản trị ECS private bằng Session Manager

**Mục tiêu:** truy cập máy ứng dụng không có EIP và không mở TCP/22 inbound.

1. Tạo ECS Linux trong private vSwitch/VPC, không cấp EIP/public IP.
2. Kiểm Security Group **không có inbound TCP/22 từ Internet**.
3. Kiểm Cloud Assistant Agent đã cài và hoạt động; với SG outbound hạn chế, cấp đúng kết nối dịch vụ Agent (DNS, TCP/443).
4. Bật Session Manager theo quyền quản trị của account nếu chưa bật.
5. Gắn RAM policy `ecs:StartTerminalSession` cho đúng instance và các quyền Describe cần thiết.
6. Từ **ECS console → Instances → Connect → Session Manager**, chọn password-free.
7. Sau đăng nhập xác định `whoami`, `hostname`, kiểm tra runtime/log ứng dụng theo quyền của user.
8. Bật lưu nhật ký session nếu tổ chức yêu cầu; kiểm tra nơi lưu và quyền truy cập nhật ký.
9. Xác minh từ máy Internet không thể truy cập trực tiếp TCP/22 của ECS vì máy không có public endpoint.
10. Dọn các kết nối/phiên thử nghiệm và rà soát các quyền RAM đã cấp.

**Lưu ý:** Session Manager không bắt buộc key pair khi truy cập; mục tiêu lab là học cách **quản trị kết nối an toàn** với phương án hạn chế public SSH. Việc kết nối thành công không chứng minh IAM user có quyền xem mọi dữ liệu trên máy; kiểm tra chính xác OS user và quyền `sudo`.

### 13.1. Ghi biên bản lab B

```text
Region / Instance ID: [giá trị lab được phép ghi]
ECS network: private IP, không EIP
SG inbound TCP/22: không có từ Internet
Cloud Assistant Agent: Normal
RAM StartTerminalSession: Allow instance cụ thể
Session Manager: connected
User trên Linux: ecs-assist-user hoặc user theo cấu hình thực tế
sudo access: theo policy, không mặc định root
Session logging: bật/tắt theo yêu cầu; nếu bật, nơi lưu và thời gian retention
Internet direct SSH attempt: không có public route/endpoint
```

Không lưu token RAM, session URL/WebSocket credentials, mật khẩu, private key hoặc log chứa dữ liệu khách hàng trong biên bản.

## 14. Troubleshooting SSH theo tầng

Luôn bắt đầu với câu hỏi: **kết nối không tới được SSH daemon, hay đã tới nhưng xác thực bị từ chối?** Chẩn đoán sai tầng dễ dẫn tới mở firewall quá rộng hoặc đổi key không cần thiết.

| Triệu chứng | Tầng | Nguyên nhân thường gặp | Kiểm chứng phù hợp |
|---|---|---|---|
| `Connection timed out` | Network | Không có public IP/route, SG/NACL/host firewall chặn, IP client đổi | Kiểm VPC, public/private IP, SG nguồn và TCP port |
| `Connection refused` | Transport/OS | Port không có service lắng nghe, `sshd` down hoặc port khác | `ss -ltnp`, service status, firewall |
| `Permission denied (publickey)` | Authentication | Key khác, user sai, chưa bind/restart, `authorized_keys` sai | `ssh -vvv`, key fingerprint, user, server logs |
| `UNPROTECTED PRIVATE KEY FILE` | Client file permission | Private key cho user khác đọc | `chmod 600` hoặc sửa Windows ACL |
| `Host key verification failed` | Server identity | Host key đổi, IP dùng lại, MITM, `known_hosts` cũ | **Xác minh host fingerprint ngoài băng**, rồi mới cập nhật |
| `Too many authentication failures` | Client/agent | Agent tự gửi quá nhiều key | `IdentitiesOnly=yes`, chỉ định `-i` |
| `No route to host` | Network | Chưa có VPN/route tới private IP hoặc gateway/security chặn | Route hai phía, VPC peering/CEN, kiểm CIDR |
| SSH thành công nhưng `sudo` bị deny | Authorization | User không được cấp sudo | Kiểm user/groups/sudoers và policy |
| Workbench timeout | Workbench/SG | Port SSH không mở cho nguồn Workbench hoặc SSH daemon/firewall lỗi | Xem phương thức SSH hay Session Manager thực tế |
| Session Manager không kết nối | Agent/Cloud/RAM | Agent không Normal, outbound 443/DNS chặn, feature chưa bật, thiếu RAM | Kiểm Cloud Assistant status, RAM permissions, SG egress |
| Bật key mới nhưng không đăng nhập | ECS binding | Chưa restart; key pair mới thay key cũ | Kiểm trạng thái AttachKeyPair và restart theo kế hoạch |
| VNC thành công, SSH thất bại | SSH/network | Config sshd, authorized_keys, SG hoặc host firewall | Kiểm file/log trên máy mà không mở công khai |
| Kết nối ngắt giữa chừng | Network/session | Idle timeout, NAT/VPN, keepalive, bảo trì ECS | Đối chiếu log, đường VPN, cấu hình keepalive |

### 14.1. Lệnh kiểm tra trên client

```bash
# Hiển thị chi tiết SSH handshake/authentication, KHÔNG in private key
ssh -vvv -i ~/.ssh/lab-ecs-rsa -o IdentitiesOnly=yes \
  ecs-user@<ECS_PUBLIC_IP>

# Trên Linux/macOS, thử TCP port qua công cụ phù hợp
nc -vz -w 3 <ECS_PUBLIC_IP> 22

# Xem fingerprint của user public key
ssh-keygen -lf ~/.ssh/lab-ecs-rsa.pub -E sha256
```

### 14.2. Lệnh kiểm tra trên ECS (qua kênh quản trị hợp lệ)

```bash
# Chỉ đọc trạng thái; không sửa cấu hình trên máy đang chạy nếu chưa có kế hoạch
sudo systemctl status sshd
sudo ss -ltnp | grep ':22'

# Nếu distro dùng service name ssh thay vì sshd:
sudo systemctl status ssh

# Kiểm cú pháp SSH daemon
sudo sshd -t

# Đọc log theo distro / cấu hình journal
sudo journalctl -u sshd -n 100 --no-pager
sudo journalctl -u ssh -n 100 --no-pager
```

Một lệnh `systemctl status` báo unit không tồn tại có thể chỉ do khác tên service. Trên Ubuntu hay dùng `ssh`, nhiều hệ RHEL/Alibaba Linux hay dùng `sshd`. Tham khảo log `/var/log/auth.log` hoặc `/var/log/secure` nếu distro dùng file thay vì journald.

**Không dùng `chmod -R 777 ~/.ssh`** hay tắt `StrictModes` để “chữa” lỗi key; điều đó làm lộ authorized keys hoặc phá bảo vệ SSH.

## 15. Xoay key, thu hồi quyền và ứng cứu sự cố

### 15.1. Thay private key định kỳ hoặc khi nhân sự thay đổi

Một lần rotation nên theo thứ tự:

1. Chuẩn bị đường quản trị dự phòng (Session Manager/VNC) và snapshot/rollback khi thích hợp.
2. Tạo **key pair mới** với owner, expiry và passphrase rõ ràng.
3. Thêm **public key mới** bằng cơ chế thích hợp; nếu bind ECS console cần restart và lưu ý key cũ có thể bị thay thế.
4. Kiểm chứng login bằng **key mới trong một phiên độc lập**, đồng thời xác minh host fingerprint.
5. Thu hồi **public key cũ** khỏi mọi `authorized_keys`/ECS binding tương ứng.
6. Xóa private key cũ khỏi các máy/agent/secret store được phép quản lý, không chỉ xóa một bản trên laptop.
7. Rà soát access log và ghi lại thay đổi trong hệ thống quản lý.
8. Thu hồi SG rule/cổng hoặc RAM quyền tạm cấp trong lúc rotation nếu không còn cần.

Khi dùng phương án **manual authorized_keys** với nhiều người, xóa đúng dòng key cần thu hồi; **không xóa toàn bộ file** khi còn key hợp lệ khác.

### 15.2. Mất private key nhưng không có dấu hiệu lộ

Không thể tái tạo private key từ public key. Dùng đường quản trị dự phòng như Session Manager/Workbench password-free, VNC hoặc quyền ECS phù hợp để thêm key mới, kiểm đăng nhập rồi xóa key cũ. Nếu thay key qua console/API, tính tới restart và khả năng password SSH bị ảnh hưởng. Tái tạo ECS có thể là phương án cuối khi hạ tầng immutable và có backup hợp lệ.

### 15.3. Nghi ngờ private key bị đánh cắp

1. Kích hoạt quy trình ứng phó sự cố, xác định owner, máy chủ và môi trường bị ảnh hưởng.
2. **Thu hồi public key** đó khỏi `authorized_keys` của mọi user/host tương ứng; nếu quản lý qua console, thay/bỏ binding phù hợp và áp dụng theo yêu cầu restart.
3. Tạm thu hẹp đường SSH inbound hoặc ngắt quyền truy cập của người dùng/thiết bị bị ảnh hưởng.
4. Xoay secrets/token mà người xâm nhập có thể đã đọc trên ECS, đặc biệt RAM credential, OSS secrets, DB credentials.
5. Phân tích `sshd` logs, ActionTrail, Bastionhost/session logs và hoạt động đáng ngờ trên máy.
6. Kiểm tra persistence: public keys lạ, systemd services, cron, users mới, network egress và thay đổi binary.
7. Khôi phục từ image/backup tin cậy nếu tính toàn vẹn máy bị nghi ngờ; không chỉ đổi key rồi coi server sạch.
8. Báo cáo và cải thiện biện pháp phòng ngừa: không dùng shared keys, MFA, Session Manager và quản trị theo quyền tối thiểu.

**Thu hồi user public key chỉ chặn các lần xác thực SSH mới**; những phiên đã đăng nhập hoặc tiến trình do kẻ tấn công tạo có thể còn hoạt động. Phải đánh giá và kết thúc session, điều tra máy trước khi kết luận sự cố đã được xử lý.

## 16. Quan sát, kiểm toán và chi phí

| Công cụ | Dấu vết có thể quan sát | Giới hạn cần hiểu |
|---|---|---|
| **Linux sshd logs** | User, IP nguồn, thời gian đăng nhập, lý do authentication fail | Không tự ghi đầy đủ lệnh người dùng làm sau đăng nhập |
| **ActionTrail** | Thao tác API quản trị ECS, SG, key pair, RAM theo cấu hình | Không phải bản ghi từng câu lệnh SSH bên trong OS |
| **Session Manager records** | Nội dung phiên khi tính năng ghi/giao bản ghi được bật | Cần bật, cấu hình lưu trữ, quyền đọc và retention |
| **Bastionhost** | Session/command audit và quản lý user–asset theo gói tính năng | Phát sinh cấu hình, quyền và phí dịch vụ riêng |
| **CloudMonitor / Security Center** | Chỉ số host, báo động hành vi bất thường, baseline/agent phù hợp | Không thay thế log SSH, điều tra sự cố và policy |
| **VPC Flow Logs** | Metadata lưu lượng ENI (khi được hỗ trợ) | Không ghi nội dung command vì SSH đã mã hóa |

Đề xuất giám sát:

- Số lần SSH auth thất bại bất thường theo thời gian và IP.
- Thay đổi key pair binding, `authorized_keys`, SG inbound TCP/22, OS user/sudoer.
- Đăng nhập ngoài giờ, từ nguồn mới hoặc dưới account `root`.
- Cloud Assistant/Session Manager kết nối lỗi và máy không còn đường recovery.
- Tỷ lệ các ECS có EIP và mở inbound SSH công khai, theo tag/prod/dev.
- Chi phí EIP/public bandwidth, VPN/Express Connect, Bastionhost, lưu trữ log và snapshots.

**SSH key authentication tự nó không có phí riêng**, nhưng ECS, EIP, băng thông, VPN, Bastionhost, monitoring và lưu log có thể phát sinh phí. Session Manager là dịch vụ không thu phí sử dụng theo thông tin hiện hành; tính năng giao/lưu bản ghi có thể khiến dịch vụ lưu trữ log phát sinh phí. Kiểm bảng giá và Region chính thức khi lập dự toán.

## 17. Bài tập tổng hợp: vận hành hai môi trường

**Tình huống:** nhóm phát triển deploy Spring Boot lên hai ECS ở VPC: một máy thử nghiệm có EIP tạm và một máy production chỉ có IP riêng, sau Internet-facing ALB. Kỹ sư cần đọc log, deploy service và ứng cứu khi SSH bị khóa. Đội bảo mật yêu cầu mỗi người có danh tính riêng và không mở TCP/22 công khai cho production.

**Nhiệm vụ:**

1. Vẽ hai đường kết nối: **lab client → SSH key → ECS test** và **RAM/MFA → Session Manager → private ECS prod**.
2. Tạo SSH key RSA tương thích ECS, import **public key**, giữ private key trên máy quản trị với passphrase và file permission đúng.
3. Gắn key pair ECS test, nêu lúc nào cần restart; kiểm host fingerprint từ nguồn độc lập trước khi SSH lần đầu.
4. Giới hạn SG lab `22/tcp` từ đúng địa chỉ client; xác nhận inbound từ nguồn khác bị từ chối.
5. Dùng non-root user và xác minh `sudo` chỉ được cấp theo nhiệm vụ; không chia sẻ private key `root`.
6. Dùng ECS production không public IP; bật Session Manager với Cloud Assistant Agent/RAM quyền thích hợp.
7. Kiểm thử một thay đổi `sshd_config` trong lab: chạy `sshd -t` trước reload, duy trì session cũ và mở session mới trước khi đóng.
8. Xây quy trình rotation: thêm key mới → kiểm login mới → thu hồi key cũ → ghi change/audit.
9. Mô phỏng lỗi `Host key verification failed`: không xóa `known_hosts` vội, kiểm fingerprint và giải thích khả năng MITM.
10. Lập bảng lựa chọn đường recovery khi SSH key bị mất hoặc `sshd` ngừng hoạt động.
11. Đề xuất chính sách RAM và OS audit cho operator chỉ cần đọc log; không cho phép thay SG/key pair ngoài phạm vi.
12. Ghi biên bản đầy đủ các test, mã lỗi, logs và tài nguyên phát sinh phí; dọn EIP/rule tạm sau lab.

**Ma trận kết quả tối thiểu:**

| Test | Kỳ vọng |
|---|---|
| L1: Key + user đúng, SG chỉ IP client | **ALLOW** |
| L2: Key sai | **DENY** |
| L3: Từ nguồn ngoài allowlist | **DENY** |
| L4: Host fingerprint thay chưa xác minh | Client cảnh báo và dừng |
| L5: Thay key console nhưng chưa restart | Key mới chưa nhất thiết có hiệu lực |
| L6: Session Manager vào ECS private, không inbound 22 | **ALLOW** nếu RAM/Agent/outbound đủ |
| L7: RAM user thiếu `ecs:StartTerminalSession` | **DENY** |
| L8: SSH login được nhưng `sudo` thiếu quyền | **DENY** riêng cho lệnh sudo |
| L9: Private key bị lộ, thu hồi public key và kết thúc session | Không thể đăng nhập mới bằng key cũ |
| L10: Khóa lỗi khiến SSH không vào | Có phương án VNC/Session Manager khôi phục |

**Tiêu chí đạt:** phân biệt user key với host key; không đưa private key lên ECS; SG không mở SSH cho mọi Internet; hiểu restart khi ECS bind key; xác minh host fingerprint; production có lối quản trị private hoặc session-based; có cách thu hồi và kiểm toán.

### Câu hỏi tự kiểm tra

1. **Một private key có cần upload lên ECS để SSH login không?** Không. ECS chỉ cần user public key; private key ở máy client.
2. **`known_hosts` và `authorized_keys` chứa cùng một loại khóa?** Không. `known_hosts` lưu host keys, `authorized_keys` lưu public keys của user được phép.
3. **Gắn key pair mới bằng ECS console vào instance đang chạy có hiệu lực tức thời?** Không; cơ chế quản lý ECS yêu cầu restart/start để áp dụng.
4. **Có `ecs:StartTerminalSession` thì RAM user tự có root trên Linux?** Không. Quyền RAM và OS user/sudo là hai lớp khác nhau.
5. **Không cấp public IP cho ECS thì có thể quản trị không?** Có, bằng Session Manager/Workbench password-free hoặc VPN/Bastionhost.
6. **Tại sao không bỏ `StrictHostKeyChecking`?** Vì sẽ bỏ kiểm tra danh tính máy chủ và tăng rủi ro bị MITM.
7. **Nếu SSH được nhưng `sudo` bị từ chối, có phải lỗi SG?** Không; đó là OS authorization.
8. **Khi key của nhân viên bị lộ, chỉ xóa private key ở laptop là đủ?** Không. Cần thu hồi public key trên hosts, xử lý phiên/secret và điều tra.
9. **Gắn hai key pair qua ECS console để hai nhân viên cùng vào một instance có được không?** Console chỉ gắn tối đa một managed key pair; có thể quản lý nhiều public keys/user thủ công hoặc dùng giải pháp quản trị danh tính phù hợp.
10. **Thay SSH port 22 sang 2222 có đủ bảo mật?** Không; chủ yếu giảm nhiễu dò quét, vẫn cần SG, key, host verification và OS hardening.

## 18. Tài liệu chính thức Alibaba Cloud

Các tài liệu sau dùng để đối chiếu thao tác theo Region/console và phiên bản hiện hành; đặc biệt cần xem ngày cập nhật trước khi áp dụng production:

1. [ECS — Instance logon credentials and key pairs](https://www.alibabacloud.com/help/en/ecs/user-guide/instance-logon-credential-management): tạo/import, attach/restart, quản lý nhiều key, user Linux và key pair limits.
2. [ECS — Connect to a Linux instance with OpenSSH or Xshell](https://www.alibabacloud.com/help/en/ecs/user-guide/connect-to-a-linux-instance-by-using-an-ssh-key-pair): OpenSSH client trên Windows/macOS, key file, SG 22, host fingerprint.
3. [ECS — Choose a connection method](https://www.alibabacloud.com/help/en/ecs/user-guide/connect-to-instance): Workbench, Session Manager, VNC, private vs public connection.
4. [ECS — Log on using Workbench](https://www.alibabacloud.com/help/en/ecs/user-guide/connect-to-a-linux-instance-by-using-a-password-or-key): password-free, SSH key, network và yêu cầu đăng nhập.
5. [ECS — Session Manager overview](https://www.alibabacloud.com/help/en/ecs/user-guide/connect-to-an-instance-by-using-session-manager-2/): WebSocket Secure, Cloud Assistant Agent, RAM policies, no inbound SSH.
6. [ECS — Connect with Session Manager console](https://www.alibabacloud.com/help/en/ecs/user-guide/connect-to-an-instance-by-using-session-manager-1): điều kiện Agent/network/RAM và bước thao tác.
7. [ECS — Configure network permissions for Cloud Assistant Agent](https://www.alibabacloud.com/help/en/ecs/user-guide/configure-network-permissions-for-the-cloud-assistant-agent): egress TCP 443/DNS và endpoint theo Region.
8. [ECS API — AttachKeyPair](https://www.alibabacloud.com/help/en/ecs/developer-reference/api-ecs-2014-05-26-attachkeypair): key replacement, password behavior, restart, partial success và error inspection.
9. [ECS — Troubleshoot SSH connections to Linux instances](https://www.alibabacloud.com/help/en/ecs/troubleshooting-guidelines-when-you-cannot-remotely-log-on-to-a-linux-instance-through-ssh): SG, sshd, permissions, auth logs và host key.
10. [ECS — Incorrect SSH permissions](https://www.alibabacloud.com/help/en/ecs/failed-to-remotely-connect-to-a-linux-instance-due-to-an-ssh-access-exception): khắc phục ownership/mode sai, recovery cần backup.
11. [ECS — Operating system security](https://www.alibabacloud.com/help/en/ecs/user-guide/operating-system-security/): secure login, key pair, Session Manager và hardening.
12. [ECS — Bastionhost for operation auditing](https://www.alibabacloud.com/help/en/ecs/user-guide/use-the-bastion-machine-for-operation-and-maintenance-to-meet-the-requirements-of-equal-protection-2-0): tập trung user–asset, permission và audit.

**Ghi nhớ:** một kết nối quản trị an toàn cần **đúng nguồn mạng, đúng server host key, đúng user credential, đúng quyền trong OS và có khả năng kiểm toán/thu hồi**. Với ECS production không cần nhận SSH từ Internet, ưu tiên Session Manager hoặc kết nối private được kiểm soát; chỉ dùng SSH key trực tiếp khi có nhu cầu rõ, có fingerprint verification và vòng đời khóa đủ chặt chẽ.

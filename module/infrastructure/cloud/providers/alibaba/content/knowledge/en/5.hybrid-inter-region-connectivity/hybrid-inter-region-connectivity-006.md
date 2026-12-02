# SSL VPN cho truy cập quản trị từ xa trên Alibaba Cloud

Trong module **CLOUD_PROVIDERS_ALIBABA**, người học tìm hiểu cách xây dựng và vận hành ứng dụng trên Alibaba Cloud, từ tài khoản, phân quyền, VPC, ECS, OSS và cơ sở dữ liệu đến container, serverless và tích hợp sự kiện. Một hạ tầng an toàn cần cho phép đội vận hành quản trị từ xa mà vẫn **hạn chế công khai SSH, RDP hoặc các cổng nội bộ trên Internet**. Bài học trong chương **Kết nối lai và liên vùng** này trình bày cách sử dụng **SSL-VPN của Alibaba Cloud VPN Gateway** để kết nối máy nhân viên đến địa chỉ riêng trong VPC.

**Tình huống:** một kỹ sư đang làm việc tại nhà cần SSH vào ECS `10.20.1.10` để kiểm tra ứng dụng, nhưng ECS không có public IP. Kỹ sư dùng client OpenVPN và chứng chỉ do SSL-VPN cấp, tạo đường hầm mã hóa đến VPN Gateway, rồi truy cập private IP theo những tuyến và quyền đã được cho phép.

> **Phạm vi bài:** giải pháp SSL-VPN ở cấp mạng cho người quản trị/thiết bị đầu cuối. Đường hầm VPN **không thay thế** RAM, xác thực SSH/RDP, quyền trong hệ điều hành, security group và việc kiểm soát tài khoản người dùng.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt kết nối **client-to-site SSL-VPN** với **site-to-site IPsec-VPN**, bastion host và truy cập trực tiếp qua public IP.
- Giải thích vai trò của **VPN Gateway**, **SSL server**, **SSL client certificate**, **OpenVPN client**, **Local Network**, **Client CIDR Block** và đường đi hai chiều.
- Lập sơ đồ truy cập máy quản trị từ Internet vào ECS private, nêu chính xác IP nguồn mà security group của ECS nhìn thấy.
- Chọn CIDR client **không chồng lấn** với VPC, mạng của người dùng hoặc mạng đã định tuyến; tính đủ dung lượng CIDR cho số phiên đồng thời.
- Thiết lập SSL-VPN qua console và kiểm tra từ trạng thái tunnel đến kết nối dịch vụ SSH/RDP.
- Bổ sung kiểm soát truy cập theo nhóm người dùng, chứng chỉ, **two-factor authentication (2FA)**, nhật ký, xử lý khi thu hồi credential và giới hạn băng thông.
- Nhận diện các nguyên nhân lỗi TLS handshake, xung đột route, security group, DNS, custom route table và cổng ứng dụng.

## 2. SSL-VPN là gì và giải quyết bài toán nào?

**SSL-VPN** của Alibaba Cloud là giải pháp dùng **OpenVPN** để tạo kết nối mã hóa giữa một thiết bị có Internet và tài nguyên trong VPC. Thiết bị đầu cuối có thể là máy Windows, Linux, macOS hoặc Android, với phần mềm client tương thích và cấu hình/chứng chỉ được cấp từ SSL server.

Điểm nổi bật trong tình huống quản trị từ xa:

- Máy nhân viên **chủ động khởi tạo** tunnel tới địa chỉ public của VPN Gateway, nên không yêu cầu Internet tại nhà có public IPv4 cố định.
- ECS được quản trị vẫn giữ **private IP**; không cần gắn EIP trực tiếp hoặc cho phép SSH/RDP từ `0.0.0.0/0`.
- SSL-VPN định tuyến lưu lượng đến các **Local Network** được cấu hình, còn security group và firewall tiếp tục kiểm soát cổng được phép.
- Có thể xác thực bằng chứng chỉ client; với yêu cầu cao hơn, bật **2FA tích hợp IDaaS EIAM** theo điều kiện hỗ trợ.
- Các phiên đồng thời và băng thông phụ thuộc cấu hình VPN Gateway; không giả định có thể kết nối vô hạn.

### 2.1. So sánh các cách quản trị từ xa

| Cách truy cập | Phù hợp với | Đường đi và bảo mật | Giới hạn cần nhớ |
| --- | --- | --- | --- |
| **SSL-VPN (client-to-site)** | Nhân viên dùng laptop cần kết nối tới private IP trong VPC | Client tạo tunnel mã hóa đến VPN Gateway; ECS không cần public IP | Cần client, chứng chỉ/2FA, route, giới hạn phiên và quản trị vòng đời credential |
| **IPsec-VPN (site-to-site)** | Mạng văn phòng/IDC cần kết nối thường trực với VPC | Thiết bị VPN mạng ↔ VPN Gateway; nhiều thiết bị dùng chung đường đi site-to-site | Phải cấu hình peer, IKE/IPsec, route, CIDR và thiết bị tại site |
| **EIP trực tiếp trên ECS** | Lab đơn giản hoặc dịch vụ chủ động công khai | Client kết nối public IP ECS | Mở bề mặt tấn công, phải quản lý cổng, SG, firewall, identity |
| **Bastion host / managed bastion** | Kiểm soát, ghi nhận và cấp quyền phiên quản trị theo chính sách | Truy cập qua cổng quản trị tập trung | Có thể bổ sung cùng SSL-VPN; không mặc định thay thế luồng VPN |
| **VPC peering / CEN** | Kết nối hai hay nhiều mạng VPC | Định tuyến private liên VPC/Region theo cấu hình | Không xác thực máy nhân viên ngoài Internet như SSL-VPN |

**Lưu ý về phạm vi địa lý:** tài liệu Alibaba Cloud quy định VPN Gateway tuân thủ chính sách kết nối và chỉ hỗ trợ những kết nối **không thuộc loại cross-border bị hạn chế**. Khi thiết kế cho nhân viên và hạ tầng ở các quốc gia khác nhau, phải kiểm tra điều kiện pháp lý, tuyến kết nối và phạm vi sản phẩm hỗ trợ. Không mặc định rằng cứ có Internet là có thể tạo một tunnel xuyên biên giới ở mọi vị trí.

## 3. Kiến trúc và các thành phần của SSL-VPN

### 3.1. Sơ đồ kết nối

~~~mermaid
flowchart LR
    Laptop["Laptop quản trị\nMạng tại nhà: 192.168.50.23\nIP tunnel: 10.240.240.x"] -->|"Internet: OpenVPN TLS\nTCP/1194 (ví dụ mặc định)"| Gateway["VPN Gateway\nPublic IP của gateway"]
    Gateway --> Server["SSL server\nLocal Network: 10.20.0.0/16\nClient Pool: 10.240.240.0/26"]
    subgraph VPC["VPC 10.20.0.0/16"]
        Server --> ECS["ECS private 10.20.1.10\nSSH 22"]
        Server --> RDS["RDS private\nchỉ mở cho ứng dụng"]
    end
    SG["Security group:\ncho SSH từ 10.240.240.0/26"] -.-> ECS
    SG2["Security group / whitelist DB:\nkhông mở cho pool VPN"] -.-> RDS
~~~

Ở máy nhân viên có **hai loại IP khác nhau**:

- `192.168.50.23`: địa chỉ private của mạng tại nhà; máy sử dụng IP này để giao tiếp với router Wi-Fi cục bộ.
- `10.240.240.x`: địa chỉ **VPN virtual client** được cấp từ **Client CIDR Block** sau khi tunnel thiết lập. Các tài nguyên trong VPC thường nhìn thấy địa chỉ này làm **IP nguồn** của gói tin từ người dùng VPN.
- **Public IP phía nhân viên** (do ISP/NAT cung cấp): dùng để thiết lập phiên OpenVPN với public IP của VPN Gateway, **không phải** IP nên nhập làm nguồn cho security group để cho phép truy cập SSH qua tunnel.

Ví dụ, để laptop dùng SSH tới `10.20.1.10`, cần cho phép **TCP/22 từ `10.240.240.0/26`** trên security group và firewall của ECS, đồng thời người quản trị phải có khóa SSH/tài khoản OS hợp lệ.

### 3.2. Vai trò của từng thành phần

| Thành phần | Phạm vi/chức năng | Sai lầm dễ gặp |
| --- | --- | --- |
| **VPC** | Mạng riêng theo Region, chứa vSwitch, ECS và các hệ thống cần quản trị | Cho rằng bật VPN là tự mở mọi cổng trong VPC |
| **VPN Gateway** | Điểm vào/ra tunnel, liên kết với VPC, có public IP để client quay số đến | Gắn EIP cho tất cả ECS dù đã có tunnel tới VPC |
| **SSL server** | Cấu hình các Local Network được phép định tuyến, client pool, giao thức/cổng, mã hóa, 2FA | Nhầm Client CIDR với dải IP nhà nhân viên |
| **SSL client certificate** | Chứng chỉ và khóa dùng xác thực client, gắn với một SSL server | Chia sẻ cùng một chứng chỉ/khóa cho mọi nhân viên |
| **OpenVPN client** | Ứng dụng trên laptop dùng `config.ovpn` và certificate/key để tạo tunnel | Tự chỉnh `remote`, `proto` hoặc certificate mà không khớp server |
| **Client CIDR Block** | Pool cấp IP virtual cho kết nối VPN | Chọn CIDR trùng với VPC, Wi-Fi ở nhà, mạng công ty hoặc mạng đã route |
| **Local Network** | Các CIDR đích client được phép truy cập qua tunnel | Cấu hình quá rộng trong khi chỉ cần subnet quản trị |
| **Route table** | Định tuyến lưu lượng đi và về giữa client pool và tài nguyên VPC | Thiếu route quay về khi vSwitch dùng custom route table |
| **Security group / ACL / OS firewall** | Quyết định giao thức/cổng nào có thể tới workload | Mở SSH từ Internet thay vì chỉ từ Client CIDR |

### 3.3. Xác thực, định tuyến và phân quyền là những lớp riêng

Có thể chia một lần truy cập thành ba giai đoạn:

1. **Thiết lập tunnel:** client liên hệ public IP VPN Gateway đúng `Protocol` và `Port`; OpenVPN chứng minh sở hữu chứng chỉ/khóa; nếu bật 2FA, người dùng còn phải vượt qua xác thực tại IDaaS EIAM.
2. **Định tuyến:** hệ thống cấp virtual IP từ Client CIDR Block và đưa lưu lượng tới Local Network đã cấu hình, đồng thời thiết lập đường phản hồi từ VPC về client.
3. **Truy cập dịch vụ:** security group, ACL, OS firewall và chính sách của ứng dụng xác định người dùng có dùng được `SSH:22`, `RDP:3389` hoặc API nội bộ hay không.

**Một client kết nối VPN thành công chỉ chứng minh tunnel hoạt động.** Nó không chứng minh người đó có quyền vào mọi ECS/RDS hay tài khoản Alibaba Cloud khác.

## 4. Thiết kế IP, tuyến và dung lượng trước khi cấu hình

### 4.1. Bài toán CIDR không chồng lấn

Giả sử triển khai mẫu trong một Region được phép:

| Mạng | CIDR minh họa | Vai trò |
| --- | --- | --- |
| VPC | `10.20.0.0/16` | Toàn bộ tài nguyên mạng riêng |
| vSwitch quản trị | `10.20.1.0/24` | ECS `10.20.1.10` cần SSH |
| vSwitch ứng dụng | `10.20.2.0/24` | Backend nội bộ |
| Mạng Wi-Fi ở nhà nhân viên | `192.168.50.0/24` | Mạng vật lý của laptop |
| **Client CIDR Block** | **`10.240.240.0/26`** | Địa chỉ ảo cấp cho client SSL-VPN |
| **Local Network** | **`10.20.1.0/24`** | Chỉ đưa subnet quản trị vào tunnel (nếu phù hợp yêu cầu) |

**Client CIDR Block** không được trùng hoặc chồng lấn với **Local Network**, CIDR VPC hay bất kỳ mạng nào đã được định tuyến trên máy client. Nếu nhà nhân viên sử dụng `10.20.1.0/24` tại Wi-Fi, máy có thể ưu tiên một route cục bộ và không đến được ECS private trong VPC.

Cũng cần tránh chồng lấn với những dải ở VPN doanh nghiệp, VPC khác, mạng đối tác và kết nối CEN/Express Connect. **Local Network** có thể là một CIDR của VPC hoặc vSwitch, hoặc những mạng có đường kết nối tới VPC được dịch vụ hỗ trợ. Không tự động suy ra rằng mọi mạng từ xa đều truy cập được chỉ vì đã thêm CIDR vào SSL server.

### 4.2. Tính kích thước pool theo số kết nối

Alibaba Cloud SSL-VPN cấp tài nguyên địa chỉ theo các **nhóm /30**, tức khoảng **bốn địa chỉ IPv4 cho mỗi kết nối đồng thời**. Khi tạo SSL server, số địa chỉ khả dụng trong Client CIDR Block phải **ít nhất bằng bốn lần** giới hạn kết nối đồng thời mà VPN Gateway được cấu hình hỗ trợ.

Ví dụ:

| Giới hạn kết nối đồng thời | IP pool cần có tối thiểu | CIDR ví dụ phù hợp |
| ---: | ---: | --- |
| 5 | 20 | `10.240.240.0/27`: 32 địa chỉ |
| 10 | 40 | `10.240.240.0/26`: 64 địa chỉ |
| 20 | 80 | `10.240.240.0/25`: 128 địa chỉ |
| 50 | 200 | `10.240.240.0/24`: 256 địa chỉ |
| 100 | 400 | `10.240.240.0/23`: 512 địa chỉ |

Công thức kiểm tra sơ bộ:

\[
2^{32-p} \ge 4 \times N
\]

Trong đó `p` là độ dài prefix của Client CIDR và `N` là **số kết nối đồng thời được cấu hình**, không phải số nhân viên có tài khoản. Tài liệu hiện hành yêu cầu prefix của Client CIDR Block trong khoảng **/16 đến /29** và cấm một số dải đặc biệt (ví dụ loopback, link-local và CGNAT). Luôn kiểm tra điều kiện của Region và giới hạn sản phẩm khi tạo.

**Lưu ý:** không dùng cách tính số host thông thường “trừ 2” để thay cho quy tắc **4 IP/connection** của sản phẩm. Nếu một gateway được cấu hình 50 connections, pool `/26` với 64 địa chỉ sẽ **không đủ** dù chỉ có vài nhân viên đang online.

### 4.3. Đường trả về (return route)

Trong các cấu hình SSL-VPN của Alibaba Cloud, khi tạo SSL server, hệ thống thường **tự thêm route tới Client CIDR Block vào VPC route table hệ thống**. Nếu vSwitch của ECS được gắn với một **custom route table**, route quay về Client CIDR có thể **không tự được thêm**. Khi đó quản trị viên phải kiểm tra và thêm route có:

- **Destination CIDR:** `10.240.240.0/26` (client pool).
- **Next hop:** VPN Gateway liên quan.
- **Route table:** custom route table đang được vSwitch/tài nguyên đích sử dụng.

Không tạo route thủ công trùng lặp hoặc ghi đè route hệ thống đang do VPN Gateway quản lý. Chỉ bổ sung tại custom route table khi cần, rồi xác minh bằng đường đi thực tế.

### 4.4. Split tunnel và full tunnel

Nếu SSL server khai báo Local Network `10.20.1.0/24`, các client cần route đến subnet đó qua tunnel. Trong **split-tunnel**, các địa chỉ Internet không thuộc đường mạng này tiếp tục đi qua kết nối Internet thông thường của máy nhân viên. Trong **full-tunnel**, nhiều hoặc toàn bộ lưu lượng, gồm Internet, được định tuyến qua gateway theo cấu hình.

**Không tự giả định full-tunnel được bật** chỉ vì VPN đã kết nối. Full-tunnel có thể cần các route, NAT/egress và chính sách DNS bổ sung, đồng thời tăng lưu lượng, chi phí và rủi ro gián đoạn kết nối cá nhân. Trong bài thực hành quản trị ECS private, chỉ cần route đúng các subnet cần quản trị và xác minh tuyến thực tế mà OpenVPN đã cài.

## 5. Thực hành: triển khai SSL-VPN để SSH vào một ECS private

### 5.1. Chuẩn bị môi trường

Mục tiêu bài tập: từ một laptop có Internet, SSH đến ECS Linux `10.20.1.10` qua VPN; ECS **không gắn public IP/EIP**.

Điều kiện trước khi bắt đầu:

- Tài khoản Alibaba Cloud có quyền tạo/quản lý **VPN Gateway**, **SSL server**, **SSL client certificate**, đọc thông tin VPC/vSwitch và chỉnh security group theo phạm vi được giao.
- Một VPC với CIDR `10.20.0.0/16`, vSwitch chứa ECS `10.20.1.10`, ECS đang chạy SSH và có thông tin xác thực hệ điều hành phù hợp.
- Một laptop có OpenVPN client tương thích; có quyền cài phần mềm và lưu chứng chỉ trong kho tệp được bảo vệ.
- Kế hoạch Region và vị trí client thỏa điều kiện cung cấp dịch vụ/kết nối theo quy định; không chọn tuyến cross-border bị hạn chế.
- Ngân sách dự kiến cho VPN Gateway, kết nối đồng thời và lưu lượng; giới hạn băng thông phù hợp.

Các CIDR và IP private nêu trong bài chỉ là **ví dụ thực hành**. Kiểm tra CIDR thật trước khi tạo; tuyệt đối không đưa private key thực lên repository hoặc nhật ký hỗ trợ.

### 5.2. Bước 1 — Tạo VPN Gateway

Trong Alibaba Cloud Console:

1. Mở **VPN Gateway** và chọn đúng **Region** chứa VPC.
2. Tạo VPN Gateway, chọn VPC và vSwitch theo khả năng hỗ trợ của sản phẩm. Với Region có nhiều Zone, chuẩn bị hai vSwitch ở hai Zone theo hướng dẫn hiện hành để cải thiện tính sẵn sàng của gateway.
3. **Enable SSL-VPN**; chỉ bật IPsec-VPN nếu thật sự có nhu cầu site-to-site.
4. Chọn **Maximum Bandwidth** và **SSL-VPN Connections** theo số người dùng đồng thời cần phục vụ. Ví dụ lab cho `10` kết nối.
5. Cho phép tạo **service-linked role** của VPN Gateway nếu dịch vụ yêu cầu.
6. Hoàn tất tạo, kiểm tra VPN Gateway đạt trạng thái **Normal** và ghi nhận public IP được hệ thống cấp cho gateway.

VPN Gateway có địa chỉ public dành cho việc thiết lập tunnel. **Không cần mua riêng EIP và gắn EIP vào từng ECS** để quản trị qua SSL-VPN.

### 5.3. Bước 2 — Tạo SSL server

Tại **VPN → SSL Servers → Create SSL Server**, chọn VPN Gateway vừa tạo, cấu hình:

| Trường | Giá trị minh họa | Mục đích |
| --- | --- | --- |
| Name | `admin-ssl-server` | Dễ truy vết trong vận hành |
| VPN Gateway | Gateway của VPC `10.20.0.0/16` | Điểm kết thúc tunnel |
| **Local Network** | `10.20.1.0/24` | Chỉ cần truy cập subnet ECS quản trị |
| **Client CIDR Block** | `10.240.240.0/26` | 64 địa chỉ, đủ cho cấu hình 10 connections |
| Protocol | `TCP` (giá trị mặc định hiện hành) | Cơ chế vận chuyển OpenVPN; có thể chọn UDP nếu phù hợp |
| Port | `1194` (mặc định hiện hành) | Port công khai VPN Gateway nhận kết nối OpenVPN |
| Encryption | Theo khả năng client/server đã kiểm tra | Ưu tiên phương án mã hóa mạnh, tương thích |
| Two-factor Authentication | Khuyến nghị bật trong môi trường quản trị production nếu có IDaaS EIAM phù hợp | Bổ sung lớp xác thực theo danh tính |

Có thể khai báo **nhiều Local Network** khi cần, nhưng nên giới hạn theo mạng quản trị thay vì mặc định mở toàn bộ VPC. Tài liệu SSL server hiện hành hỗ trợ tối đa **năm** Local Network trên một server; phải kiểm tra giới hạn của sản phẩm khi thực hiện.

**Protocol và Port cần khớp client.** Không nên dựa vào hướng dẫn cũ mặc định UDP/1194: Alibaba Cloud cho phép TCP hoặc UDP, và tài liệu ngày 24/08/2026 ghi **TCP là mặc định**, port là `1194`. Nếu đổi protocol hoặc cấu hình quan trọng, phải cập nhật lại gói cấu hình/chứng chỉ client theo yêu cầu dịch vụ.

### 5.4. Bước 3 — Tạo SSL client certificate

Tại **VPN → SSL Clients**, chọn Region và SSL server `admin-ssl-server`, tạo SSL client certificate riêng cho một người hoặc một thiết bị quản trị, ví dụ `admin-laptop-01`.

Tải bộ cấu hình về máy client. Gói SSL client từ Alibaba Cloud thông thường gồm:

~~~text
ssl-client-package/
├── ca.crt                  # Chứng chỉ CA
├── <client-id>.crt         # Chứng chỉ của client
├── <client-id>.key         # Khóa riêng client: bảo vệ nghiêm ngặt
└── config.ovpn             # Cấu hình OpenVPN
~~~

**Không công khai `<client-id>.key`**. Không gửi file khóa qua email/chat nhóm, không đưa vào Git, ticket công khai, container image hay log. Hãy quản lý kho khóa theo danh tính thiết bị/người dùng và chính sách bảo mật.

**Điểm vận hành cần biết:** một SSL client certificate có thể được sử dụng trên **nhiều client đồng thời**; số kết nối bị giới hạn bởi cấu hình VPN Gateway, không phải do số chứng chỉ. Vì vậy **không dùng một chứng chỉ chung** nếu cần truy vết và thu hồi theo người dùng. Alibaba Cloud cho biết khi **xóa một SSL client certificate**, các client đang kết nối tới SSL server có thể đều bị ngắt và phải kết nối lại, kể cả client dùng chứng chỉ khác. Cần thông báo/điều phối việc thu hồi trong môi trường production.

### 5.5. Bước 4 — Cài và kết nối OpenVPN từ máy quản trị

Trên Windows hoặc macOS, cài OpenVPN client tương thích, nhập `config.ovpn` và các chứng chỉ/khóa từ gói tải về, rồi chọn **Connect**. Trên Linux có thể dùng ví dụ:

~~~bash
# Ví dụ trên Ubuntu/Debian; thực hiện trên máy laptop có quyền quản trị.
sudo apt-get update
sudo apt-get install -y openvpn

# Đặt toàn bộ nội dung gói client vào thư mục chỉ người quản trị đọc được.
sudo install -d -m 700 /etc/openvpn/alibaba-admin

# Sau khi giải nén và chép các tệp từ gói SSL client vào thư mục trên:
sudo chmod 600 /etc/openvpn/alibaba-admin/*.key
sudo chmod 600 /etc/openvpn/alibaba-admin/config.ovpn

# Chạy ở foreground để quan sát lỗi xác thực/TLS hoặc route.
cd /etc/openvpn/alibaba-admin
sudo openvpn --config config.ovpn
~~~

Các lệnh trên **không tạo chứng chỉ hoặc cấu hình OpenVPN mới**; chúng chỉ sử dụng bộ đã cấp từ Alibaba Cloud. Khi phiên được thiết lập, client thường ghi `Initialization Sequence Completed` trong log. Tên adapter (như `tun0`) và thông số được cấp thay đổi theo OS/version.

**Nếu kết nối không thành công trên Windows dùng OpenVPN 2.6**, tài liệu Alibaba Cloud có hướng dẫn kiểm tra tương thích Data Channel Offload (DCO) và tùy trường hợp thêm `disable-dco` vào cuối `config.ovpn`. Chỉ áp dụng khi gặp đúng lỗi tương thích được mô tả; không sửa cấu hình trước khi kiểm tra log và hướng dẫn theo phiên bản client.

### 5.6. Bước 5 — Kiểm tra virtual IP và route

Trên Linux:

~~~bash
# Xem giao diện và địa chỉ IPv4 được cấp sau khi kết nối.
ip -4 addr show

# Xem route tới ECS private qua giao diện nào.
ip -4 route get 10.20.1.10

# Xem các route được OpenVPN cài đặt.
ip -4 route
~~~

Kết quả mong muốn:

- Có adapter VPN hoạt động và virtual IP nằm trong **`10.240.240.0/26`**.
- Lưu lượng đến `10.20.1.10` được định tuyến qua adapter VPN, không chạy tới gateway Wi-Fi cục bộ.
- Các route và DNS khác không bị thay đổi ngoài chủ đích; Internet vẫn truy cập được theo thiết kế split/full tunnel.

Trên Windows có thể dùng PowerShell để xem route:

~~~powershell
Get-NetIPConfiguration
Get-NetRoute -AddressFamily IPv4 | Sort-Object DestinationPrefix
Test-NetConnection -ComputerName 10.20.1.10 -Port 22
~~~

Nếu adapter đã kết nối nhưng không có route tới `10.20.1.10`, kiểm tra **Local Network** của SSL server, nội dung `config.ovpn`, route client và CIDR overlap. Nếu route đúng mà không có phản hồi, tiếp tục kiểm tra tuyến chiều về.

### 5.7. Bước 6 — Mở quyền đúng trên ECS và SSH

Trong **ECS Security Group**, cho phép:

| Chiều | Giao thức/cổng | Nguồn | Lý do |
| --- | --- | --- | --- |
| Inbound | `TCP/22` | **`10.240.240.0/26`** | Chỉ client đã nhận IP VPN trong pool được thử SSH |
| Inbound | `ICMP` (tùy nhu cầu) | `10.240.240.0/26` | Chỉ phục vụ phép thử ping khi được phép |
| Inbound tới RDS | Không thêm rule từ pool VPN | — | Máy quản trị không được tự động truy cập database |
| Outbound | Theo chính sách của ECS | Đúng các đích cần thiết | Phản hồi và truy cập ra ngoài được kiểm soát |

Nếu ECS ở vSwitch có custom route table, kiểm tra route **`10.240.240.0/26 → VPN Gateway`** chiều về. Nếu OS firewall trên ECS chặn SSH, cập nhật firewall theo IP client pool và quy định quản trị.

Sau khi có quyền đăng nhập OS:

~~~bash
# Từ máy quản trị đang kết nối VPN (khóa SSH thực tế được quản lý riêng).
ssh -i ~/.ssh/admin_lab_key cloud-admin@10.20.1.10
~~~

**Không nhập EIP hoặc public IP ECS** trong phép thử này. Thành công nghĩa là đường private từ laptop qua SSL-VPN tới ECS đang hoạt động và tài khoản OS/SSH hợp lệ.

**Kiểm thử âm tính:** từ một thiết bị ngoài VPN, thử kết nối TCP/22 trực tiếp vào public IP ECS (nếu không có public IP thì không có đích public), và chứng minh không tồn tại cổng quản trị mở không cần thiết ra Internet. Trên VPN, thử một cổng/tài nguyên không được phê duyệt và xác nhận bị từ chối bằng rule phù hợp.

## 6. Những điểm bảo mật phải kiểm soát trong production

### 6.1. Xác thực theo người, theo thiết bị

Một chứng chỉ client thể hiện khả năng tạo tunnel, nhưng nếu file private key bị sao chép, một người khác có thể thử sử dụng nó. Các biện pháp giảm rủi ro gồm:

1. Cấp **chứng chỉ riêng** theo người hoặc thiết bị để truy vết và thu hồi.
2. Bật **2FA** với **IDaaS EIAM** nếu phiên bản/Region hỗ trợ và doanh nghiệp có hệ thống người dùng phù hợp.
3. Lưu và mã hóa key theo chính sách thiết bị, dùng bảo vệ màn hình, mã hóa ổ đĩa và quản trị endpoint.
4. Giới hạn thành viên có thể tải chứng chỉ, tạo SSL server hoặc thay đổi client pool bằng **RAM policy** phù hợp.
5. Không chia sẻ một tài khoản hệ điều hành `root` hoặc một khóa SSH cho tất cả nhân viên; dùng tài khoản, khóa hoặc hệ thống quản trị phiên riêng.

Tài liệu Alibaba Cloud nêu chứng chỉ client **mặc định có thời hạn ba năm**; cần lập lịch kiểm tra ngày hết hạn và quy trình cấp lại trước khi hết hạn. Thời hạn dài không có nghĩa được giữ một credential không đổi trong ba năm nếu có rủi ro bị lộ.

### 6.2. Mạng và ứng dụng phải kiểm soát riêng

- **Giới hạn Local Network** theo các subnet cần quản trị; tránh mở toàn VPC chỉ vì thuận tiện.
- **Giới hạn security group** theo VPN Client CIDR và cổng: ví dụ SSH `22`, RDP `3389`, HTTPS của dashboard nội bộ `443`.
- **Tài nguyên nhạy cảm** như RDS, Redis, OSS nội bộ và hệ thống lưu secrets cần thêm xác thực, firewall/whitelist, IAM và TLS theo từng dịch vụ.
- **Không mặc định mở RDS cho toàn bộ Client CIDR**: chỉ một số người vận hành cần truy cập, và nên qua bastion/ứng dụng kiểm soát phiên nếu chính sách yêu cầu.
- **Dùng tên miền nội bộ và DNS có kiểm soát** nếu ứng dụng quản trị dựa vào tên. Nếu dùng IP trực tiếp để thử rồi dùng FQDN thất bại, phải chẩn đoán DNS chứ không tăng quyền mạng vô cớ.

**SSL-VPN là lớp kết nối tới VPC.** Nó không biến một laptop bất kỳ thành thiết bị đáng tin tuyệt đối và không cung cấp cơ chế phân quyền chi tiết từng database row hoặc thao tác API của OSS.

### 6.3. Thu hồi chứng chỉ và quản lý phiên

Khi nhân viên nghỉ việc hoặc laptop mất:

1. Vô hiệu hóa danh tính trong IdP/IDaaS nếu có 2FA và thu hồi quyền truy cập console/RAM tương ứng.
2. Xác định SSL client certificate liên quan, kế hoạch thay thế và những người có thể bị gián đoạn khi xóa chứng chỉ.
3. Thực hiện xóa/đổi chứng chỉ theo quy trình Alibaba Cloud, yêu cầu thiết bị sử dụng chứng chỉ hợp lệ kết nối lại.
4. Rà soát khóa SSH, tài khoản OS, bastion, credential ứng dụng và phiên đăng nhập riêng vì thu hồi VPN **không** tự thu hồi mọi quyền nội bộ.
5. Kiểm tra log và IP/session còn hoạt động; xác minh người bị thu hồi không thể thiết lập tunnel mới.

Cần lưu ý: **xóa một chứng chỉ trên SSL server có thể ngắt toàn bộ client đang kết nối tới server**, không chỉ người sở hữu chứng chỉ đó. Việc thu hồi phải tính đến ảnh hưởng vận hành.

## 7. Tính sẵn sàng, mở rộng và chi phí

### 7.1. Sẵn sàng và hiệu năng

- Khi tạo VPN Gateway, chọn các vSwitch khác Zone trong cùng VPC khi Region cho phép để khai thác mô hình dự phòng theo thiết kế dịch vụ. Điều này giúp tăng tính sẵn sàng của tầng gateway nhưng không bảo đảm không xảy ra gián đoạn phiên.
- Theo dõi **số kết nối SSL đồng thời**, **băng thông tối đa**, **lưu lượng thực tế** và các sự cố kết nối/handshake. Một vài nhân viên làm việc với RDP hoặc tải dữ liệu lớn có thể gây nghẽn.
- Tăng quota/spec nếu nhu cầu vượt mức đang mua; giảm quota xuống thấp hơn số client hoạt động có thể làm đứt phiên. Client cần xử lý reconnect.
- Khi kết nối VPC qua CEN/IPsec/Express Connect với các mạng khác, cần kiểm tra scope route và nguồn truy cập; **không tự coi SSL-VPN trong một Region là giải pháp liên thông mọi Region**.
- Một gateway gặp lỗi có thể khiến toàn bộ người quản trị mất đường truy cập; định nghĩa đường truy cập khẩn cấp qua bastion/console theo yêu cầu độ tin cậy và kiểm thử định kỳ.

### 7.2. Chi phí

Theo tài liệu thanh toán SSL-VPN hiện hành, các thành phần tính phí có thể gồm:

| Nhóm phí | Yếu tố ảnh hưởng | Cách kiểm soát |
| --- | --- | --- |
| **VPN Gateway / SSL-VPN instance** | Cấu hình VPN Gateway và tính năng SSL-VPN được bật | Tạo gateway đúng Region, theo nhu cầu có thật |
| **SSL-VPN connection specification** | Số lượng kết nối đồng thời đã cấu hình | Chọn mức vừa đủ + dự phòng; theo dõi và điều chỉnh |
| **Data transfer** | Lượng dữ liệu qua kết nối và loại lưu lượng tính phí | Giới hạn tải dữ liệu không cần thiết; giám sát lưu lượng |
| **Băng thông/cấu hình gateway** | Mức băng thông, loại tính năng IPsec + SSL và Region | Kiểm tra trang giá hiện hành trước khi nâng cấp |

Không kết luận rằng **không có client kết nối thì gateway miễn phí**. Một VPN Gateway còn được cấp phát có thể tiếp tục tính phí theo gói/giờ/cấu hình dù chưa có lưu lượng. Khi thực hành xong phải kiểm tra lại danh sách tài nguyên và hóa đơn.

## 8. Giám sát và xử lý sự cố theo thứ tự

### 8.1. Ba mức lỗi chính

**Mức 1 — Không tạo được VPN tunnel.** Kiểm tra internet tại máy client, public IP VPN Gateway, `Protocol/Port` của SSL server, certificate và private key, 2FA (nếu có), giới hạn SSL connections và thời gian hiệu lực của certificate. Xem OpenVPN log và phần **SSL-VPN connection logs** trong VPN Gateway Console.

**Mức 2 — Tunnel đã Connected nhưng private IP không đến được.** Kiểm tra virtual client IP, route tới Local Network trên laptop, CIDR overlap, custom route table phía VPC, SG, ACL, OS firewall và đường trả về. Dùng công cụ **Network Intelligence Service (NIS) Reachability Analyzer** để phân tích đường đi nếu phù hợp; khi nhập source từ SSL client phải chọn **IP private do VPN Gateway cấp cho client**, không dùng public IP tại nhà.

**Mức 3 — IP/cổng hoạt động nhưng ứng dụng lỗi.** Kiểm tra dịch vụ đang `listen`, tài khoản SSH/RDP, chứng chỉ HTTPS, hostname, DNS, RAM policy và authentication của ứng dụng. VPN bảo vệ đường truyền chứ không tạo quyền ứng dụng.

### 8.2. Bảng lỗi thường gặp

| Triệu chứng | Nguyên nhân khả dĩ | Cách kiểm tra/khắc phục |
| --- | --- | --- |
| `TLS Error` / handshake timeout | Sai `Protocol` hoặc port, mạng chặn TCP/UDP, gateway chưa Normal | So khớp config.ovpn ↔ SSL server, kiểm tra firewall phía laptop, kết nối Internet |
| `AUTH_FAILED` / 2FA thất bại | Credential IDaaS sai, tài khoản bị khóa, cấu hình 2FA chưa đồng bộ | Kiểm tra tài khoản IDaaS, trạng thái 2FA, log xác thực |
| Certificate expired / verify failed | Chứng chỉ hết hạn, tệp CA/client key sai hoặc certificate bị đổi | Kiểm tra hạn dùng, cấp lại và tải bộ file đúng server |
| VPN `Connected` nhưng ping ECS không phản hồi | SG không cho ICMP, firewall OS chặn, route một chiều | Kiểm tra SG source = Client CIDR, OS firewall, route về VPN |
| Ping được nhưng SSH/RDP thất bại | Chưa mở TCP/22 hoặc TCP/3389, daemon không listen, login OS sai | Thử `Test-NetConnection` hoặc `nc`, kiểm tra `ss -lntp` trên ECS |
| Laptop truy cập Wi-Fi/printer nội bộ lỗi sau khi bật VPN | Client CIDR hoặc Local Network trùng route Wi-Fi | Đổi client pool/Local Network hợp lệ, cấp lại config khi cần |
| Chỉ ECS ở một vSwitch truy cập được | vSwitch khác dùng custom route table thiếu route quay về | Kiểm tra route `Client CIDR → VPN Gateway` ở bảng custom |
| Dùng DNS nội bộ bị lỗi nhưng truy cập bằng IP được | Máy client không có DNS server hoặc suffix phù hợp | Cấu hình DNS theo tính năng hỗ trợ, kiểm tra resolver/split DNS |
| SSL connection quota bị đầy | Giới hạn kết nối đồng thời thấp, client rớt mạng chiếm tài nguyên phiên | Xem số SSL clients hoạt động, xử lý idle, nâng quota nếu cần |
| Tunnel có IP virtual nhưng không tới mạng ở Region khác | Thiếu route/CEN hoặc mạng đích chưa cho trả về client pool | Đánh giá toàn bộ đường đi qua VPC, CEN và policy của mạng đích |
| Sau khi sửa SSL server, client cũ không kết nối được | Thay Protocol, Compression hoặc 2FA làm invalid chứng chỉ cấu hình cũ | Cấp/tải certificate/config mới và cấu hình lại client theo tài liệu |
| Đã xóa chứng chỉ của một người nhưng nhiều người rớt mạng | Cơ chế xóa SSL client cert ngắt các phiên trên SSL server | Thông báo, phân phối certificate hợp lệ, cho client kết nối lại |

### 8.3. Kiểm tra tại Linux bằng các lệnh cơ bản

Trên laptop đã cài OpenVPN và đang kết nối VPN:

~~~bash
# IP ảo được cấp và route tới ECS private.
ip -4 addr show
ip -4 route get 10.20.1.10

# Thử cổng SSH (cần có nc/netcat).
nc -vz -w 5 10.20.1.10 22

# Nếu DNS tên nội bộ cần kiểm thử, tra cứu tên bằng công cụ hệ thống.
getent hosts admin.internal.example
~~~

Trên ECS đích, bằng cơ chế truy cập quản trị đã được phê duyệt:

~~~bash
# Xem SSH daemon có lắng nghe cổng 22 không.
sudo ss -lntp | grep ':22'

# Xem route tới IP ảo của client (thay địa chỉ đã được cấp thực tế).
ip -4 route get 10.240.240.6
~~~

Vì `ip route get` trên ECS chỉ cho biết quyết định định tuyến tại OS, cũng phải kiểm tra **VPC route table** và **security group** tại Console; không coi kết quả OS là bằng chứng toàn bộ đường mạng cloud đã chính xác.

## 9. So sánh bảo mật: SSL-VPN, RAM và tài khoản hệ điều hành

Một đường quản trị thành công có nhiều lớp kiểm soát nối tiếp:

~~~mermaid
flowchart TD
  U["Nhân viên và thiết bị"] --> V{"Có client cert hợp lệ\nvà 2FA nếu bật?"}
  V -->|"Không"| DENY["Không có VPN tunnel"]
  V -->|"Có"| ROUTE{"Route tới subnet đích\nvà đường về hợp lệ?"}
  ROUTE -->|"Không"| UNREACH["Không đến được địa chỉ private"]
  ROUTE -->|"Có"| SG{"Security group + firewall\ncho phép IP pool và cổng?"}
  SG -->|"Không"| REFUSED["Kết nối bị chặn"]
  SG -->|"Có"| AUTH{"SSH/RDP/app chấp nhận\nngười dùng và quyền?"}
  AUTH -->|"Không"| LOGIN["Bị từ chối tại ứng dụng/OS"]
  AUTH -->|"Có"| OK["Thực hiện tác vụ quản trị có kiểm soát"]
~~~

- **RAM** quy định danh tính cloud nào có thể tạo/sửa VPN Gateway, thay đổi security group, đọc log hoặc quản lý ECS bằng API. RAM không cấp quyền đăng nhập OS qua SSH chỉ vì user sở hữu policy `ecs:DescribeInstances`.
- **SSL-VPN** cung cấp kết nối mạng tới IP private sau xác thực tunnel. Nó không cấp sẵn user Linux/Windows hay quyền truy cập dữ liệu RDS.
- **Tài khoản hệ điều hành và ứng dụng** kiểm soát tài nguyên bên trong ECS, chẳng hạn chạy lệnh `sudo`, đọc log và mở dashboard.
- **Audit** nên kết hợp ActionTrail cho thay đổi cloud API, log kết nối VPN, IDaaS (nếu có), SSH/RDP và log dịch vụ. Không giả định ActionTrail tự ghi đầy đủ câu lệnh shell chạy qua SSH.

## 10. Bài tập tình huống và tiêu chí đánh giá

### Tình huống: nhóm vận hành truy cập private ECS ở hai Zone

Một nền tảng học tập trên Alibaba Cloud có:

- VPC `10.20.0.0/16` ở một Region hợp lệ, với ECS `admin-a` (`10.20.1.10`, Zone A) và `admin-b` (`10.20.2.10`, Zone B).
- Hai ECS **không có EIP**, các cổng SSH/RDP không mở công khai.
- Hai nhóm: `PlatformOps` cần SSH đến cả hai ECS; `Auditors` chỉ cần xem dashboard nội bộ `10.20.1.20:443`.
- 12 nhân viên có thể online cùng lúc, cần tính pool cấp IP đủ để hỗ trợ.
- Nhiều người làm việc ở nhà, có thể dùng các dải Wi-Fi khác nhau, kể cả `192.168.1.0/24` hoặc `10.0.0.0/24`.

**Nhiệm vụ:**

1. Vẽ sơ đồ laptop → public IP VPN Gateway → SSL server → private ECS; đánh dấu vai trò của `Local Network` và `Client CIDR Block`.
2. Đề xuất Client CIDR Block đủ ít nhất `4 × 12 = 48` địa chỉ; chọn một dải không trùng VPC, LAN của nhân viên và các route khác.
3. Nếu SSL server chỉ cho cấu hình Local Network `10.20.1.0/24`, liệu `admin-b` ở `10.20.2.10` có nằm trong tuyến client được cấp không? Bạn cần thay đổi gì?
4. Đặt rule security group cho `PlatformOps` được SSH vào ECS theo nguồn VPN pool. Với `Auditors`, giải thích vì sao **chỉ dùng chung một pool và rule SG có thể không đủ** để phân quyền hai nhóm; đề xuất cơ chế cấp quyền chi tiết hơn (bastion, tài khoản OS/app, hệ thống 2FA và phân đoạn mạng).
5. Mô tả các bước tạo VPN Gateway, SSL server, chứng chỉ client, cài OpenVPN, kiểm tra route, SG và SSH.
6. Khi client `Connected` nhưng chỉ `admin-a` truy cập được, liệt kê ba lớp cần kiểm tra: Local Network, route trả về phía vSwitch của `admin-b` và SG/OS firewall.
7. Nhân viên mất laptop đang giữ client private key. Hãy lập quy trình xử lý certificate, session, danh tính SSH/RAM và truyền thông tới những người có thể bị gián đoạn.
8. Đội tài chính hỏi khi không có người online có tốn tiền không. Nêu những loại phí cần tra cứu và cách xóa tài nguyên lab sau khi kiểm tra đường phụ thuộc.

### Tiêu chí đạt

| Tiêu chí | Kỳ vọng |
| --- | --- |
| **Đúng kiến trúc** | ECS chỉ cần private IP; VPN Gateway là đầu mối public cho tunnel |
| **Đúng CIDR** | Client pool không trùng VPC/LAN; đủ ít nhất 4 IP cho mỗi kết nối đồng thời |
| **Đúng route** | Có route laptop → Local Network và VPC → Client CIDR, kiểm tra custom route table |
| **Đúng bảo mật** | Chứng chỉ không dùng chung; SG mở đúng cổng từ client pool; OS/app vẫn xác thực |
| **Đúng vận hành** | Có log, giám sát quota, quy trình cấp/thu hồi cert và thử nghiệm thất bại |
| **Đúng giới hạn** | Không coi VPN như kết nối đa Region tự động; kiểm tra phạm vi địa lý hợp lệ và chi phí |

### Câu hỏi tự kiểm tra

1. Laptop ở nhà không có public IPv4 cố định có thể khởi tạo kết nối SSL-VPN không?
2. `Client CIDR Block` là dải IP của Wi-Fi nhà nhân viên hay dải IP ảo do SSL server cấp?
3. Vì sao một gateway cho phép 20 SSL connections không nên dùng pool chỉ có 32 địa chỉ?
4. Nếu VPN `Connected` mà không SSH được ECS, có nên ngay lập tức mở TCP/22 từ `0.0.0.0/0` không?
5. Khi ECS gắn custom route table, route về Client CIDR có luôn được tạo tự động không?
6. Một chứng chỉ client duy nhất có tự giới hạn chỉ một máy được kết nối đồng thời không?
7. Xóa chứng chỉ của một người có thể ảnh hưởng client khác đang online không?
8. SSL-VPN có tự cấp quyền trong RDS/MySQL hoặc RAM cho người quản trị không?

**Định hướng đáp án:** (1) Có, client chủ động kết nối qua Internet nếu tuyến hợp lệ; (2) pool IP ảo; (3) cần tối thiểu `4 × 20 = 80` địa chỉ; (4) không, kiểm tra route, SG nguồn VPN và OS/app; (5) không, có thể cần thêm route thủ công; (6) không; (7) có, các phiên trên SSL server có thể bị ngắt; (8) không.

## 11. Tổng kết và tài liệu chính thức

**SSL-VPN trên Alibaba Cloud đưa máy quản trị từ xa vào mạng riêng VPC thông qua VPN Gateway và đường hầm OpenVPN được xác thực bằng chứng chỉ.** Cấu hình đúng cần phối hợp **Local Network (đích)**, **Client CIDR Block (nguồn ảo)**, **route đi-về**, **security group**, **tài khoản dịch vụ/OS** và **vòng đời credential**. Để vận hành an toàn, hãy giới hạn quyền, bổ sung 2FA khi phù hợp, đo dung lượng kết nối và xây quy trình thu hồi chứng chỉ có tính đến tác động phiên hiện tại. Đây là bước nền để quản trị ECS, OSS, RDS và những dịch vụ khác trên hệ thống cloud có kết nối lai được thiết kế có kiểm soát.

### Tài liệu Alibaba Cloud để tra cứu trước khi triển khai

- [VPN Gateway — What is SSL-VPN?](https://www.alibabacloud.com/help/en/vpn/sub-product-ssl-vpn/product-overview/what-is-ssl-vpn)
- [VPN Gateway — Connect a client to a VPC over SSL-VPN](https://www.alibabacloud.com/help/en/vpn/sub-product-ssl-vpn/getting-started/connect-a-client-to-a-vpc)
- [VPN Gateway — Create and manage a VPN Gateway instance](https://www.alibabacloud.com/help/en/vpn/sub-product-ssl-vpn/user-guide/create-and-manage-a-vpn-gateway-for-ssl-vpn/)
- [VPN Gateway — Create and manage an SSL server](https://www.alibabacloud.com/help/en/vpn/sub-product-ssl-vpn/user-guide/create-an-ssl-server)
- [VPN Gateway — Create and manage SSL client certificates](https://www.alibabacloud.com/help/en/vpn/sub-product-ssl-vpn/user-guide/create-an-ssl-client-certificate)
- [VPN Gateway — Troubleshoot SSL-VPN connection issues](https://www.alibabacloud.com/help/en/vpn/sub-product-ssl-vpn/support/troubleshoot-ssl-vpn-connection-issues)
- [VPN Gateway — FAQ about SSL-VPN connections](https://www.alibabacloud.com/help/en/vpn/sub-product-ssl-vpn/support/faq-about-ssl-vpn-connections)
- [VPN Gateway — Use Reachability Analyzer](https://www.alibabacloud.com/help/en/vpn/sub-product-ssl-vpn/user-guide/using-path-analysis-for-ssl-vpn)
- [VPN Gateway — SSL-VPN billing rules](https://www.alibabacloud.com/help/en/vpn/sub-product-ssl-vpn/product-overview/billing-rules-for-ssl-vpn)
- [VPN Gateway — SSL-VPN quotas and limits](https://www.alibabacloud.com/help/en/vpn/sub-product-ssl-vpn/user-guide/quotas-for-ssl-vpn/)

# Management port: kiểm kê và bảo vệ cổng quản trị mạng

**Management port** là cổng mạng mà qua đó quản trị viên, hệ thống tự động hoặc control plane quản lý thiết bị, máy chủ, ứng dụng và hạ tầng. Cổng này có thể cung cấp giao diện dòng lệnh, giao diện web quản trị, API điều khiển, giao thức giám sát hoặc kênh truy cập ngoài băng (*out-of-band management*). Ví dụ gồm SSH trên máy chủ Linux, RDP trên Windows, HTTPS của thiết bị mạng, SNMP, IPMI/Redfish của máy chủ vật lý và Kubernetes API.

Trong quản lý bề mặt tấn công, **management port surface** là tập hợp các listener, địa chỉ, giao thức, đường mạng và danh tính có thể dùng để quản trị hoặc thay đổi trạng thái hệ thống. Cần kiểm kê cả cổng đang lắng nghe trong mạng nội bộ, private cloud, mạng quản trị riêng, VPN, overlay và những cổng được công bố qua NAT, load balancer hoặc public IP. Một cổng không truy cập được từ Internet vẫn có thể tạo rủi ro nếu nhiều máy nội bộ không đáng tin có thể kết nối đến nó.

Cổng quản trị thường có quyền cao: người truy cập có thể chạy lệnh, cài phần mềm, thay đổi cấu hình, tạo tài khoản, đọc dữ liệu hoặc điều khiển workload. Vì vậy, mục tiêu là xác định chính xác ai có thể kết nối, từ vùng mạng nào, bằng danh tính nào, với quyền gì và hành động được ghi nhận ra sao. Cần giảm số listener không cần thiết, đặt cổng quản trị trong vùng mạng riêng, giới hạn nguồn truy cập và bảo vệ mọi phiên quản trị bằng xác thực mạnh cùng audit.

## 1. Cổng quản trị và bề mặt tấn công mạng

Một dịch vụ quản trị thường được truy cập qua địa chỉ IP hoặc hostname kết hợp với protocol và port. Port chỉ là điểm nhận kết nối; dịch vụ, cấu hình, danh tính và đường đi mạng mới quyết định khả năng tác động. Cùng một cổng TCP 443 có thể phục vụ website công khai hoặc giao diện quản trị nhạy cảm. Ngược lại, một giao diện quản trị có thể chạy trên cổng tùy chỉnh thay vì cổng mặc định.

Một management port có thể mở ra các khả năng:

- Đăng nhập tương tác và thực thi lệnh trên máy chủ hoặc thiết bị.
- Thay đổi cấu hình firewall, router, switch, hypervisor hoặc storage.
- Quản lý tài khoản, role, khóa, chứng thư và chính sách bảo mật.
- Tạo, sửa, dừng hoặc xóa VM, container, cluster và workload.
- Đọc log, memory dump, backup hoặc dữ liệu cấu hình nhạy cảm.
- Truy cập API điều khiển cloud, Kubernetes hoặc nền tảng ảo hóa.
- Theo dõi trạng thái và điều khiển phần cứng qua BMC hoặc mạng quản trị riêng.

Một endpoint quản trị bị lộ có thể trở thành điểm vào ban đầu. Nếu tài khoản dùng chung, mật khẩu yếu, MFA thiếu hoặc dịch vụ có lỗ hổng, kẻ tấn công có thể chiếm quyền rồi di chuyển ngang sang hệ thống khác. Rủi ro còn tăng khi cổng quản trị có quyền truy cập nhiều mạng hoặc dùng chung credential giữa các môi trường.

### 1.1. Phân biệt management plane và data plane

**Management plane** dùng để cấu hình, điều khiển, giám sát và quản trị tài nguyên. **Data plane** xử lý lưu lượng hoặc nghiệp vụ thông thường, ví dụ chuyển tiếp gói tin, phục vụ request web hoặc xử lý giao dịch. Hai plane có thể dùng chung thiết bị nhưng nên được phân tách về mạng, danh tính và quyền.

Ví dụ, router chuyển tiếp lưu lượng người dùng trên data plane nhưng giao diện SSH/HTTPS quản trị nằm trên management plane. Nếu giao diện quản trị có thể truy cập từ mạng người dùng hoặc Internet, ranh giới giữa hai plane bị mở rộng. Thiết kế tốt giới hạn đường quản trị vào mạng quản trị hoặc kênh truy cập được kiểm soát.

### 1.2. In-band và out-of-band management

- **In-band management:** quản trị đi qua mạng sản xuất hoặc một phần hạ tầng mạng đang phục vụ nghiệp vụ.
- **Out-of-band management (OOB):** quản trị qua mạng riêng, thường dùng cho BMC, console server hoặc thiết bị mạng, tách khỏi data plane.

OOB giúp quản trị khi mạng sản xuất gặp sự cố, nhưng bản thân mạng OOB là vùng đặc quyền rất nhạy cảm. Nếu nó được nối rộng, dùng credential mặc định hoặc thiếu giám sát, kẻ tấn công có thể điều khiển phần cứng ngay cả khi hệ điều hành máy chủ không còn truy cập được. Cần phân vùng, kiểm soát danh tính và audit cho OOB như một hệ thống production quan trọng.

## 2. Các giao thức và cổng quản trị thường gặp

Bảng dưới đây liệt kê một số cổng mặc định thường thấy để hỗ trợ kiểm kê. Port có thể thay đổi theo sản phẩm, phiên bản và cấu hình; không dùng danh sách này làm bằng chứng rằng một dịch vụ chắc chắn đang chạy. Cần xác minh từ cấu hình, socket listener, thiết bị và response thực tế trong phạm vi được phép.

| Dịch vụ/giao thức | Cổng thường gặp | Mục đích và lưu ý bảo mật |
|---|---:|---|
| SSH | TCP 22 | Quản trị shell, truyền tệp và tunnel; giới hạn nguồn, dùng khóa/chứng thư, MFA hoặc access gateway |
| Telnet | TCP 23 | Quản trị dòng lệnh không mã hóa; nên vô hiệu hóa và thay bằng giao thức an toàn |
| RDP | TCP/UDP 3389 | Truy cập desktop Windows; không công bố trực tiếp ra Internet, bật NLA và kiểm soát gateway |
| WinRM HTTP/HTTPS | TCP 5985/5986 | Quản trị từ xa Windows; ưu tiên kênh HTTPS hoặc cơ chế Kerberos/được bảo vệ trong mạng tin cậy |
| VNC | TCP 5900 trở lên | Remote desktop; bảo vệ bằng tunnel/gateway, xác thực mạnh và giới hạn nguồn |
| SNMP | UDP 161; trap thường UDP 162 | Giám sát và một số thao tác quản trị; ưu tiên SNMPv3 authPriv, loại bỏ community mặc định |
| IPMI | UDP 623 | Quản trị phần cứng qua BMC; chỉ đặt trong OOB riêng và giới hạn chặt nguồn truy cập |
| Redfish | HTTPS, thường TCP 443 | API quản trị phần cứng/BMC; TLS, RBAC, credential riêng và audit |
| Giao diện quản trị thiết bị | HTTPS, thường 443/8443 hoặc cổng tùy chỉnh | Router, switch, firewall, storage; không suy luận từ port, cần inventory thiết bị và service |
| Kubernetes API server | TCP 6443 thường gặp | Control plane cluster; giới hạn network, xác thực mạnh và RBAC tối thiểu |
| etcd client/peer | TCP 2379/2380 thường gặp | Kho trạng thái cluster; không công bố cho mạng không tin cậy, dùng TLS và quyền riêng |
| Kubelet API | TCP 10250 thường gặp | API quản trị node; yêu cầu xác thực/ủy quyền và giới hạn đường truy cập |
| Docker remote API | TCP 2375/2376 thường gặp | Điều khiển Docker daemon; không mở plaintext, bảo vệ bằng TLS và network isolation nếu cần remote access |
| NETCONF over SSH | TCP 830 thường gặp | Quản trị thiết bị mạng; phân quyền theo datastore/operation và audit |
| HTTPS admin console | TCP 443, 8443, 9443 hoặc tùy chỉnh | Giao diện quản trị ứng dụng, hypervisor, storage và middleware; xác định route và role thực tế |

Một số cổng database như PostgreSQL 5432, MySQL 3306 hoặc Redis 6379 thường phục vụ truy cập dữ liệu, nhưng có thể trở thành đường quản trị hoặc điều khiển tùy cấu hình và quyền. Inventory cần phân loại theo chức năng thực tế, không chỉ dựa trên tên sản phẩm hoặc số port.

## 3. Xác định phạm vi management port cần kiểm kê

Kiểm kê nên bao phủ tài sản vật lý, ảo hóa, cloud, container, network và ứng dụng. Một tài sản có thể có nhiều giao diện quản trị, mỗi giao diện nằm trong một subnet hoặc control plane khác nhau.

| Nhóm tài sản | Điểm quản trị thường gặp | Câu hỏi cần trả lời |
|---|---|---|
| Linux/Unix server | SSH, console, agent/API quản trị | Ai có shell, sudo hoặc quyền truy cập hệ thống? |
| Windows server | RDP, WinRM, MMC/management agent | Ai được remote login và quản trị dịch vụ? |
| Router/switch/firewall | SSH, HTTPS, NETCONF, SNMP | Giao diện quản trị có tách khỏi VLAN người dùng không? |
| Hypervisor/virtualization | Web console, API, SSH, host shell | Ai có thể tạo VM hoặc truy cập console máy ảo? |
| BMC/OOB | IPMI, Redfish, console server | Mạng OOB có độc lập và được kiểm soát riêng không? |
| Kubernetes/container | API server, kubelet, container runtime socket/API | Ai có quyền cluster-admin hoặc điều khiển node? |
| Cloud control plane | Console web, provider API, CLI endpoint | IAM role, federation và policy nào cho phép thay đổi tài nguyên? |
| Storage/backup | Web admin, SSH, API, management agent | Ai có thể đọc backup, snapshot hoặc thay retention? |
| Database/middleware | Admin console, management API, shell | Credential và quyền quản trị có tách khỏi ứng dụng không? |
| Security appliances | SIEM, EDR, WAF, scanner console/API | Ai có thể tắt kiểm soát hoặc thay đổi detection policy? |

### 3.1. Nguồn dữ liệu inventory

Kết hợp nhiều nguồn để phát hiện listener và đường quản trị:

- CMDB, asset registry, service catalog và sơ đồ mạng.
- Cấu hình firewall, router, security group, network ACL và load balancer.
- Cloud asset inventory, control plane audit và cấu hình private/public endpoint.
- Endpoint management, EDR, vulnerability management và cấu hình máy chủ.
- Cấu hình switch, VLAN, VPN, bastion, ZTNA và privileged access management.
- Danh sách BMC, hypervisor, storage, backup và thiết bị mạng.
- Socket listener trên máy chủ và cấu hình service.
- DNS, IPAM, NAT, route table, flow log và telemetry đã được phê duyệt.

Không dùng một nguồn đơn lẻ làm sự thật tuyệt đối. CMDB có thể thiếu tài sản tạm thời; firewall rule có thể tồn tại nhưng dịch vụ không còn chạy; port scan có thể bỏ sót listener chỉ bind vào loopback, IPv6 hoặc chỉ xuất hiện theo thời điểm. Đối chiếu cấu hình khai báo với trạng thái quan sát được.

### 3.2. Phát hiện listener trên máy chủ

Trên Linux, lệnh chỉ đọc sau có thể giúp kiểm tra socket đang lắng nghe:

```bash
ss -lntup
```

Trên Windows PowerShell:

```powershell
Get-NetTCPConnection -State Listen |
  Select-Object LocalAddress, LocalPort, OwningProcess
```

Các lệnh này chỉ cho biết listener tại thời điểm chạy và trong phạm vi quyền quan sát của người thực hiện. Cần ánh xạ PID sang service/process, xác định địa chỉ bind, kiểm tra UDP listener riêng và đối chiếu với firewall. Không kết luận rằng một listener có thể truy cập từ xa chỉ từ việc nó xuất hiện trong danh sách local.

### 3.3. Kiểm tra IPv4, IPv6 và các đường công bố

Một dịch vụ có thể bind vào `0.0.0.0`, địa chỉ interface cụ thể, loopback hoặc IPv6 wildcard. Cấu hình firewall IPv4 không tự động chứng minh IPv6 đã được giới hạn. Kiểm kê cần xem cả:

- IPv4 và IPv6 listener.
- Public IP, private IP, NAT và port forwarding.
- Load balancer, reverse proxy, ingress controller và gateway.
- VPN, peering, transit gateway, overlay và route giữa các vùng.
- Kubernetes NodePort, hostNetwork, port-forward và service type LoadBalancer.
- Reverse tunnel hoặc agent tạo kết nối outbound để mở đường quản trị.

Một cổng không có public IP vẫn có thể bị truy cập từ mạng peering hoặc subnet dùng chung. Phạm vi đánh giá phải dựa trên đường kết nối thực tế và trust boundary, không chỉ dựa trên nhãn public/private.

## 4. Trường cần có trong management port inventory

Mỗi bản ghi nên mô tả một listener hoặc một endpoint quản trị cụ thể. Nếu cùng một host có SSH cho admin, HTTPS cho console và BMC trên OOB, hãy tạo bản ghi riêng để quyền và đường truy cập không bị gộp chung.

| Nhóm | Trường nên ghi nhận | Câu hỏi cần trả lời |
|---|---|---|
| Tài sản | Asset ID, hostname, IP, environment, criticality | Listener thuộc tài sản nào? |
| Endpoint | Port, protocol TCP/UDP, service, version | Dịch vụ thực tế là gì? |
| Binding | Interface, IPv4/IPv6, loopback, wildcard | Dịch vụ lắng nghe trên địa chỉ nào? |
| Exposure | Public/private, NAT, LB, subnet, security group | Những vùng nào có thể kết nối? |
| Network path | Source zone, destination zone, route, firewall rule | Đường quản trị đi qua đâu? |
| Identity | User, service account, certificate, federation | Ai xác thực với endpoint? |
| Authentication | Password, key, MFA, Kerberos, mTLS | Cơ chế xác thực nào được dùng? |
| Authorization | Role, privilege, command scope, RBAC | Sau khi đăng nhập, có thể làm gì? |
| Protection | TLS, protocol version, cipher, source allowlist | Kênh và nguồn truy cập được bảo vệ ra sao? |
| Operations | Bastion, PAM, JIT, session recording | Phiên quản trị được cấp và giám sát thế nào? |
| Logging | Auth event, command/audit log, retention | Có thể truy vết hành động không? |
| Ownership | Owner team, operator, security contact | Ai chịu trách nhiệm? |
| Lifecycle | Active, disabled, exception, last review | Cổng còn cần thiết không? |

Nếu chưa xác định được owner, source range hoặc service version, ghi rõ `unknown`/`pending-validation` và giao người chịu trách nhiệm xác minh. Không tự suy đoán từ số port hoặc tên host.

## 5. Đánh giá mức độ phơi lộ và đường tấn công

Không phải mọi management port đều có mức rủi ro giống nhau. Ưu tiên dựa trên khả năng tiếp cận, quyền sau xác thực, độ nhạy cảm của tài sản và khả năng di chuyển ngang.

Các chiều đánh giá:

- **Reachability:** từ Internet, mạng người dùng, mạng đối tác, VPN, subnet ứng dụng hay chỉ từ bastion?
- **Authentication:** có cho phép anonymous, password-only, credential mặc định hoặc cơ chế yếu không?
- **Authorization:** tài khoản có quyền admin toàn hệ thống hay chỉ một tác vụ cụ thể?
- **Protocol security:** có mã hóa, xác minh peer, chống downgrade và quản lý chứng thư không?
- **Service exposure:** phiên bản, patch level, tính năng không cần thiết và cấu hình mặc định.
- **Asset impact:** tài sản có dữ liệu nhạy cảm, quyền cloud, backup hoặc khả năng điều khiển nhiều workload không?
- **Lateral movement:** endpoint có thể truy cập subnet khác, domain controller, hypervisor, storage hoặc control plane không?
- **Detection:** đăng nhập, thay đổi cấu hình và lệnh quản trị có được ghi nhận và cảnh báo không?

### 5.1. Ví dụ attack path

```mermaid
flowchart LR
    A[Internet hoặc mạng không tin cậy] --> B[Management port lộ ra]
    B --> C[Credential yếu / thiếu MFA / lỗ hổng]
    C --> D[Chiếm quyền quản trị host]
    D --> E[Credential hoặc secret có sẵn trên host]
    E --> F[Truy cập mạng nội bộ / control plane]
    F --> G[Hypervisor, backup, directory hoặc cluster]
    G --> H[Tác động diện rộng và persistence]
```

Ví dụ này mô tả đường tấn công có thể xảy ra, không khẳng định mọi endpoint đều có đầy đủ các bước. Khi đánh giá, xác minh từng cạnh: nguồn có route đến port không, xác thực có thể bị vượt qua hay không, host có credential nào, egress và lateral path được phép đến đâu.

### 5.2. Các cấu hình làm tăng rủi ro

- SSH/RDP/WinRM hoặc console quản trị được công bố rộng ra Internet.
- Telnet hoặc giao thức quản trị không mã hóa còn hoạt động.
- Dùng tài khoản mặc định, password dùng chung hoặc credential không xoay vòng.
- Không có MFA cho tài khoản đặc quyền hoặc không kiểm soát đăng nhập từ thiết bị lạ.
- Cổng quản trị bind trên mọi interface dù chỉ cần mạng quản trị.
- Firewall rule cho phép toàn bộ subnet hoặc mọi nguồn thay vì danh sách cụ thể.
- BMC/IPMI có thể truy cập từ mạng người dùng hoặc mạng sản xuất.
- Kubernetes API, kubelet, etcd hoặc Docker daemon bị công bố ra vùng không tin cậy.
- Service account quản trị dùng chung nhiều hệ thống và có quyền rộng.
- Không có audit log hoặc log không thể liên kết với danh tính cá nhân.
- Cổng vẫn mở sau khi ứng dụng, thiết bị hoặc môi trường đã ngừng sử dụng.

## 6. Phân vùng mạng và giới hạn nguồn truy cập

Quản trị nên đi qua một đường được thiết kế và kiểm soát. Mô hình thường dùng là chia vùng người dùng, ứng dụng, dữ liệu, quản trị, OOB và vùng đối tác; chỉ cho phép luồng cần thiết qua firewall hoặc policy network.

### 6.1. Management network riêng

Đặt giao diện quản trị trong subnet/VLAN hoặc network segment riêng. Chỉ bastion, PAM gateway, jump host hoặc management workstation được quản lý mới có thể kết nối. Không cho phép mạng người dùng thông thường truy cập trực tiếp đến SSH/RDP/HTTPS admin của máy chủ và thiết bị.

Với OOB, dùng switch, VLAN hoặc fabric riêng khi khả thi. Không bridge OOB vào mạng người dùng. Nếu phải dùng chung hạ tầng vật lý, cần có phân đoạn logic, policy độc lập và kiểm tra route để tránh đường vòng.

### 6.2. Allowlist nguồn và firewall policy

Chỉ cho phép source range cần thiết, ví dụ subnet quản trị hoặc địa chỉ egress của access gateway. Tránh rule `0.0.0.0/0`, `::/0` hoặc cả dải mạng rộng nếu không có lý do được phê duyệt. Kiểm tra cả inbound rule, outbound rule, security group, network ACL, host firewall và policy của thiết bị.

Firewall rule nên có owner, mục đích, ticket/change reference, ngày tạo và thời hạn rà soát. Rule tạm thời cần expiration tự động hoặc lịch nhắc xóa. Khi thay đổi địa chỉ bastion hoặc VPN, cập nhật allowlist theo quy trình để tránh mở rộng ngoài ý muốn.

### 6.3. Không xem VPN là đủ

VPN tạo kết nối mạng nhưng không tự chứng minh người dùng được phép quản trị mọi host trong mạng. Sau khi kết nối VPN, cần tiếp tục áp dụng identity-aware access, device posture, MFA, RBAC, network segmentation và audit. Tránh cấp VPN toàn mạng cho mọi administrator nếu chỉ cần truy cập một nhóm tài sản.

Zero Trust Network Access (ZTNA) có thể cấp quyền theo user, device, application và context. Dù dùng VPN hay ZTNA, cần xác minh policy thực tế, cách xử lý thiết bị không đạt posture và khả năng truy cập trực tiếp bỏ qua gateway.

## 7. Bastion, PAM và quyền truy cập đặc quyền

**Bastion/jump host** là điểm trung gian được kiểm soát để truy cập tài sản quản trị. **Privileged Access Management (PAM)** quản lý cấp phát, sử dụng, giám sát và thu hồi quyền đặc quyền. Hai cơ chế có thể phối hợp nhưng không giống nhau: bastion kiểm soát đường kết nối, PAM quản lý vòng đời credential và phiên đặc quyền.

Kiểm soát nên có:

- Administrator dùng danh tính cá nhân, không dùng tài khoản chia sẻ khi có thể tránh.
- MFA, ưu tiên phương thức chống phishing cho quyền cao.
- Just-in-time access: cấp quyền trong khoảng thời gian và phạm vi cần thiết.
- Just-enough administration: chỉ cấp lệnh, role hoặc tài nguyên cần cho tác vụ.
- Credential vaulting, rotation và checkout có phê duyệt khi phù hợp.
- Session recording hoặc command audit cho hệ thống nhạy cảm.
- Tự động thu hồi quyền và session khi hết hạn hoặc có sự cố.
- Tách tài khoản thường dùng với tài khoản quản trị.
- Quy trình break-glass có kiểm soát, cảnh báo tức thời và rà soát sau sử dụng.

Bastion không nên trở thành một host đa dụng có thể truy cập mọi mạng. Cần harden, vá lỗi, giới hạn egress, không lưu secret lâu dài và theo dõi mọi phiên. Nếu bastion bị chiếm, đường quản trị tập trung có thể trở thành điểm pivot lớn.

## 8. Gia cố theo giao thức quản trị

### 8.1. SSH

- Tắt Telnet và SSH version/protocol cũ; chỉ cho phép cấu hình được hệ điều hành hỗ trợ an toàn.
- Ưu tiên khóa hoặc chứng thư SSH được quản lý; hạn chế password login theo chính sách.
- Tắt root login trực tiếp nếu không có nhu cầu ngoại lệ được kiểm soát.
- Giới hạn user/group, source address và quyền forwarding.
- Tắt agent forwarding, X11 forwarding hoặc TCP forwarding khi không cần.
- Dùng MFA hoặc access gateway cho quyền cao; quản lý vòng đời khóa và thu hồi khóa bị lộ.
- Ghi nhận đăng nhập, thay đổi authorized keys, sudo và command audit theo mức phù hợp.

### 8.2. RDP và Windows Remote Management

- Không công bố RDP trực tiếp ra Internet; đi qua VPN/ZTNA hoặc RD Gateway được kiểm soát.
- Bật Network Level Authentication (NLA) và dùng TLS/cấu hình được hỗ trợ.
- Giới hạn nhóm được phép Remote Desktop logon và nguồn mạng.
- Tắt clipboard, drive, printer hoặc device redirection khi không cần.
- Dùng MFA tại gateway hoặc access layer; theo dõi log đăng nhập và session.
- Với WinRM, ưu tiên Kerberos hoặc HTTPS theo kiến trúc; không dùng Basic authentication qua HTTP không bảo vệ.
- Giới hạn endpoint, listener và quyền PowerShell remoting theo role.

### 8.3. SNMP

- Tránh SNMPv1/v2c khi có thể; community string có thể bị lộ và không cung cấp bảo vệ tương đương xác thực/mã hóa hiện đại.
- Ưu tiên SNMPv3 với `authPriv` khi thiết bị hỗ trợ.
- Dùng credential riêng, giới hạn source manager và view/OID cần thiết.
- Tắt write access nếu chỉ cần monitoring; nếu cần SET, giới hạn user và OID.
- Không dùng community mặc định hoặc chia sẻ một community giữa nhiều vùng.
- Kiểm soát SNMP trap/inform và bảo vệ log quản trị.

### 8.4. IPMI và Redfish

- Đặt BMC trên OOB management network, không cho truy cập từ mạng người dùng hoặc Internet.
- Thay credential mặc định, tắt tài khoản không dùng và cập nhật firmware BMC.
- Giới hạn nguồn, dùng tài khoản riêng, MFA qua gateway nếu hỗ trợ và audit thao tác power/console.
- Ưu tiên Redfish qua HTTPS với TLS và RBAC khi nền tảng hỗ trợ; vẫn phải bảo vệ endpoint và credential.
- Vô hiệu hóa IPMI hoặc dịch vụ legacy nếu không cần; không xem việc đổi port là kiểm soát bảo mật.
- Kiểm kê cả quyền virtual media, remote console, boot override và firmware update vì chúng có thể thay đổi trạng thái máy chủ sâu hơn quyền OS thông thường.

### 8.5. Kubernetes và container control plane

- Kubernetes API chỉ mở từ control plane, node và admin access path cần thiết.
- Bật authentication và authorization; áp dụng RBAC tối thiểu, tránh cấp `cluster-admin` mặc định.
- Bảo vệ kubelet API, etcd và container runtime socket; không công bố chúng ra mạng người dùng.
- Dùng TLS cho API và peer communication; quản lý certificate, rotation và trust chain.
- Giới hạn quyền truy cập secret, exec, port-forward, node proxy và admission configuration.
- Tách quyền quản trị cluster với quyền deploy ứng dụng; audit API request và thay đổi RBAC.
- Không mount Docker/container runtime socket vào workload nếu không có nhu cầu đặc biệt và kiểm soát chặt.

### 8.6. Thiết bị mạng, hypervisor và storage

- Ưu tiên giao thức quản trị mã hóa như SSH, HTTPS hoặc NETCONF over SSH; vô hiệu hóa giao thức legacy.
- Tách management interface khỏi interface chuyển tiếp lưu lượng.
- Giới hạn role theo tác vụ; dùng read-only account cho monitoring.
- Bật audit cho cấu hình, firmware, routing, ACL, snapshot và quyền storage.
- Bảo vệ console hypervisor và API tạo/xóa VM bằng MFA, PAM và network segmentation.
- Tách credential backup/storage khỏi domain hoặc control plane thông thường khi có thể.

## 9. Bảo vệ xác thực, chứng thư và phiên quản trị

Cổng quản trị cần xác thực danh tính rõ ràng và kiểm tra quyền ở từng hành động. Mật khẩu mạnh là cần thiết nhưng không đủ nếu credential bị phishing, tái sử dụng hoặc lưu trên máy đã bị xâm phạm.

Các nguyên tắc:

- Ưu tiên SSO/federation và MFA cho người dùng quản trị; dùng phishing-resistant MFA cho quyền cao khi khả thi.
- Dùng SSH certificate, short-lived credential hoặc workload identity thay cho khóa tĩnh dài hạn nếu hệ thống hỗ trợ.
- Tách credential theo tài sản, môi trường và chức năng; tránh dùng chung giữa production và development.
- Quản lý chứng thư server/client, private key, CA và quy trình thu hồi.
- Giới hạn thời gian session, khóa phiên không hoạt động và yêu cầu xác thực lại cho thao tác nhạy cảm.
- Xác minh host key/certificate để tránh kết nối nhầm endpoint hoặc bị giả mạo.
- Bảo vệ secret trong vault; không ghi credential vào script, command history, ticket hoặc log.
- Có quy trình xử lý tài khoản khẩn cấp và kiểm tra sau khi sử dụng.

Với service-to-service management API, dùng danh tính workload riêng, mTLS hoặc cơ chế OAuth/client credential được quản lý. Không dùng API key vô thời hạn và quyền admin toàn cục nếu chỉ cần một thao tác giới hạn.

## 10. Kiểm kê firewall rule và đường mạng

Một port listener chỉ là một phần của đường truy cập. Cần xác định các rule cho phép source-to-destination, NAT, routing và policy trung gian.

| Thành phần | Nội dung cần rà soát |
|---|---|
| Host firewall | Inbound/outbound rule, interface và profile |
| Network firewall | Source/destination zone, protocol, port, rule owner và expiry |
| Cloud security group | Public/private CIDR, reference group, ingress/egress |
| Network ACL | Rule stateless, ephemeral return path và thứ tự rule |
| NAT/port forwarding | Public mapping, destination thực và owner |
| Load balancer/proxy | Listener, backend pool, health check và auth policy |
| VPN/ZTNA | User/device policy, route, split tunnel và resource scope |
| Kubernetes network | Service type, ingress, NodePort, NetworkPolicy và hostNetwork |
| IPv6 policy | Firewall, route advertisement và listener tương ứng |
| OOB network | Switch, VLAN, routing, jump host và nguồn truy cập |

Mỗi rule nên có mục đích, owner, ticket/change reference, ngày hết hạn hoặc ngày rà soát. Rule không còn được sử dụng cần được xác minh trước khi gỡ để tránh gián đoạn, sau đó loại bỏ theo quy trình thay đổi. Không để rule tạm thời trở thành cấu hình vĩnh viễn.

## 11. Phát hiện, logging và giám sát

Quản trị viên hợp lệ vẫn có thể mắc lỗi hoặc tài khoản có thể bị chiếm. Vì vậy, cần ghi nhận cả kết nối, xác thực và hành động sau khi đăng nhập.

Sự kiện nên được thu thập:

- Kết nối đến management port theo source, destination, protocol và thời gian.
- Đăng nhập thành công/thất bại, MFA result và account lockout.
- Tạo/xóa user, thay đổi role, key, certificate và credential.
- Lệnh quản trị, sudo, PowerShell remoting hoặc session recording theo chính sách.
- Thay đổi firewall, route, security group, listener và service configuration.
- Thao tác trên BMC, hypervisor, Kubernetes API, storage và backup.
- Thay đổi rule allowlist, bastion, PAM và break-glass access.
- Listener mới xuất hiện hoặc management service được bật lại.

Không ghi password, private key, bearer token hoặc nội dung bí mật vào log. Log cần được chuyển đến hệ thống tập trung mà tài khoản quản trị host không thể dễ dàng sửa/xóa; áp dụng đồng bộ thời gian, retention, phân quyền và bảo vệ tính toàn vẹn.

Các cảnh báo hữu ích:

- Management port mới lắng nghe trên public interface.
- Kết nối đến cổng quản trị từ subnet hoặc ASN không dự kiến.
- Đăng nhập đặc quyền ngoài giờ hoặc từ thiết bị không đạt posture.
- Nhiều lần đăng nhập thất bại, password spraying hoặc account lockout.
- Sử dụng break-glass hoặc quyền JIT ngoài yêu cầu.
- Thay đổi SSH key, firewall, BMC, Kubernetes RBAC hoặc cloud role bất thường.
- Bastion hoặc PAM bị tắt logging, mất heartbeat hoặc có egress bất thường.
- Cổng quản trị legacy được bật lại sau khi đã vô hiệu hóa.

## 12. Discovery và xác minh có phạm vi

Discovery management port nên bắt đầu từ cấu hình và nguồn dữ liệu thụ động, sau đó mới xác minh kết nối trong phạm vi được phê duyệt. Quét port chủ động có thể tạo tải, kích hoạt cảnh báo hoặc ảnh hưởng thiết bị yếu; cần có owner, thời gian, nguồn quét và giới hạn tốc độ.

Quy trình tham khảo:

1. Xác định subnet, account cloud, tenant, thiết bị và môi trường thuộc phạm vi.
2. Thu thập cấu hình listener, firewall, security group, NAT, route và inventory hiện có.
3. Đối chiếu với endpoint thực tế bằng nguồn quan sát được phê duyệt.
4. Xác minh service/version, interface binding, protocol và yêu cầu xác thực.
5. Kiểm tra source path từ mạng quản trị, mạng người dùng, đối tác và Internet theo scope.
6. Ghi nhận ngoại lệ, owner, bằng chứng và mức độ phơi lộ.
7. Tắt hoặc giới hạn listener không cần thiết qua change process.
8. Xác minh lại sau thay đổi và cập nhật inventory.

Nếu được phê duyệt quét chủ động, chỉ quét địa chỉ và port nằm trong scope, dùng tốc độ phù hợp và tránh kiểm tra khai thác. Không quét mạng bên thứ ba hoặc public address không thuộc quyền kiểm soát của tổ chức. Không dùng kết quả port scan để kết luận service an toàn; cần đối chiếu cấu hình, phiên bản, quyền và đường mạng.

## 13. Ưu tiên phát hiện và biện pháp xử lý

| Phát hiện | Tác động tiềm tàng | Hướng xử lý ban đầu |
|---|---|---|
| SSH/RDP quản trị mở rộng ra Internet | Credential attack hoặc khai thác dịch vụ từ nguồn bất kỳ | Chuyển qua bastion/VPN/ZTNA, allowlist và MFA |
| Telnet hoặc giao thức không mã hóa | Credential và nội dung phiên có thể bị nghe lén | Vô hiệu hóa, thay bằng giao thức được bảo vệ |
| BMC/IPMI nằm trong mạng người dùng | Có thể điều khiển phần cứng hoặc boot host | Tách OOB, giới hạn nguồn và harden BMC |
| Kubernetes API/kubelet/etcd bị công bố rộng | Chiếm control plane hoặc truy cập dữ liệu cluster | Giới hạn network, TLS, authentication và RBAC |
| Docker daemon remote không được bảo vệ | Có thể điều khiển container host với quyền cao | Tắt remote listener hoặc bảo vệ TLS, identity và network |
| Firewall rule cho phép mọi nguồn | Mở rộng đáng kể khả năng tiếp cận | Thu hẹp source CIDR, port và thời hạn rule |
| Dùng credential chia sẻ hoặc mặc định | Khó quy trách nhiệm và dễ tái sử dụng sau lộ lọt | Danh tính cá nhân, vault, rotation và audit |
| Không có MFA hoặc JIT cho quyền cao | Credential bị đánh cắp có thể dùng lâu dài | MFA chống phishing, JIT và least privilege |
| Listener bind trên mọi interface không cần thiết | Tăng số đường có thể kết nối | Bind vào interface quản trị hoặc loopback phù hợp |
| Không giám sát session và thay đổi cấu hình | Khó phát hiện và điều tra lạm dụng | Central audit, session logging và alert |
| Cổng tạm thời không được đóng | Attack surface tích lũy theo thời gian | Owner, expiry, periodic review và cleanup |

Ưu tiên cao khi management port có thể truy cập từ Internet hoặc mạng người dùng, không có xác thực mạnh, cung cấp quyền điều khiển hạ tầng hoặc kết nối được nhiều vùng. Một cổng nội bộ vẫn cần xử lý nếu có thể tạo đường di chuyển ngang đến control plane hoặc dữ liệu nhạy cảm.

## 14. Ví dụ bản ghi management port

Ví dụ dưới đây mô tả SSH trên máy chủ production chỉ được truy cập qua bastion. Các giá trị chỉ minh họa cấu trúc inventory.

```yaml
management_port:
  id: MGMT-LINUX-SSH-001
  asset:
    hostname: app-prod-01
    environment: production
    criticality: high
    owner_team: platform-operations
  listener:
    service: sshd
    protocol: tcp
    port: 22
    bind_addresses:
      - management-interface-address
    ipv6_reviewed: true
  exposure:
    internet_reachable: false
    source_zone: admin-access-zone
    destination_zone: production-management
    allowed_source: bastion-subnet
    firewall_rule: FW-MGMT-SSH-042
  access:
    path: privileged-bastion
    identity: named-administrator-account
    authentication: managed-ssh-certificate-and-mfa
    authorization: role-based-sudo
    just_in_time: enabled
  hardening:
    telnet_disabled: true
    root_login_disabled: true
    password_authentication: policy-controlled
    forwarding: disabled-unless-approved
  monitoring:
    authentication_audit: enabled
    command_audit: privileged-actions
    central_logging: enabled
    alert_on_new_listener: enabled
  lifecycle:
    state: active
    exception_expiry: null
    last_reviewed: "2026-11-28"
  evidence:
    source: host-listener-firewall-and-pam-config
    validation_status: owner-confirmed
```

Khi xác minh, cần kiểm tra địa chỉ bind đúng interface quản trị, firewall chỉ nhận từ bastion, bastion có MFA và log phiên, chứng thư SSH được quản lý, quyền sudo phù hợp và IPv6 không tạo đường truy cập ngoài dự kiến. Trường `internet_reachable: false` cần được chứng minh bằng route, NAT, security group và firewall thực tế.

## 15. Vòng đời và quản lý ngoại lệ

Cổng quản trị có thể được mở tạm thời để cài đặt, khắc phục sự cố, migration hoặc hỗ trợ nhà cung cấp. Nếu không quản lý vòng đời, các ngoại lệ sẽ tích lũy và trở thành đường truy cập lâu dài.

Một vòng đời tham khảo:

1. **Đăng ký:** xác định tài sản, dịch vụ, port, protocol, owner và nhu cầu quản trị.
2. **Phân loại:** đánh giá mức nhạy cảm, quyền sau đăng nhập và phạm vi mạng.
3. **Thiết kế:** chọn management zone, access path, identity, MFA và logging.
4. **Phê duyệt:** ghi mục đích, source range, thời hạn và người chịu trách nhiệm.
5. **Triển khai:** cấu hình listener, firewall, bastion/PAM và audit.
6. **Vận hành:** giám sát kết nối, phiên quản trị, thay đổi và listener mới.
7. **Rà soát:** kiểm tra owner, quyền, nguồn truy cập, phiên bản và ngoại lệ.
8. **Thu hồi:** đóng listener, xóa firewall rule, thu hồi credential và cập nhật inventory.

Ngoại lệ cần có scope cụ thể, người phê duyệt, lý do, kiểm soát thay thế, ngày hết hạn và audit. Tránh ngoại lệ “mở tạm thời” không có ngày đóng. Nếu cần kéo dài, phải đánh giá lại và phê duyệt mới.

Các thay đổi cần kích hoạt rà soát gồm thêm server hoặc subnet, đổi IP, chuyển workload sang cloud, mở IPv6, thay bastion, bật remote API, thay IAM role, firmware upgrade, migration hoặc thay đổi nhà cung cấp quản trị.

## 16. Checklist kiểm kê management port

- [ ] Đã liệt kê management port trên server, network device, hypervisor, BMC, cloud, Kubernetes, storage và security appliance.
- [ ] Mỗi listener có asset, service, protocol, port, version, owner và môi trường.
- [ ] Đã xác định địa chỉ bind, IPv4/IPv6, public/private và NAT/load balancer.
- [ ] Đã phân biệt management plane, data plane, in-band và out-of-band.
- [ ] Đã xác định source zone, destination zone, route và firewall rule.
- [ ] Không có management port không cần thiết hoặc giao thức legacy đang hoạt động.
- [ ] Telnet và các kênh không mã hóa đã được vô hiệu hóa hoặc có ngoại lệ kiểm soát.
- [ ] SSH/RDP/WinRM/HTTPS admin chỉ truy cập qua đường được phê duyệt.
- [ ] BMC/IPMI/Redfish nằm trong vùng OOB được bảo vệ.
- [ ] Kubernetes API, kubelet, etcd và Docker API không bị công bố ngoài phạm vi.
- [ ] Xác thực dùng danh tính riêng, MFA và credential được quản lý.
- [ ] Quyền sau đăng nhập được giới hạn theo role và tác vụ.
- [ ] Bastion/PAM có hardening, audit, JIT và quy trình break-glass.
- [ ] TLS, certificate, host key và phiên bản giao thức được rà soát.
- [ ] Firewall rule có owner, mục đích, change reference và expiry/review date.
- [ ] Log xác thực, session và thay đổi cấu hình được chuyển đến hệ thống tập trung.
- [ ] Có cảnh báo listener mới, truy cập bất thường và thay đổi quyền đặc quyền.
- [ ] Discovery chủ động chỉ thực hiện trong scope được phê duyệt.
- [ ] Ngoại lệ có owner, lý do, thời hạn và kiểm soát thay thế.
- [ ] Khi ngừng dịch vụ, listener, rule và credential được thu hồi đầy đủ.

## Kết luận

Management port là đường truy cập có quyền cao vào máy chủ, thiết bị mạng, phần cứng, nền tảng ảo hóa, cloud và control plane. Kiểm kê cần ghi nhận listener thực tế, địa chỉ bind, protocol, source path, danh tính, quyền, owner và bằng chứng. Tách management plane khỏi data plane, giới hạn nguồn bằng firewall, dùng bastion/PAM, MFA, JIT, credential riêng và audit giúp giảm khả năng một cổng quản trị bị lạm dụng để chiếm quyền hoặc di chuyển ngang. Cần quản lý cả IPv4/IPv6, NAT, OOB, cloud security group và endpoint container; sau mỗi thay đổi phải xác minh đường truy cập thực tế và thu hồi cổng cùng ngoại lệ không còn cần thiết.

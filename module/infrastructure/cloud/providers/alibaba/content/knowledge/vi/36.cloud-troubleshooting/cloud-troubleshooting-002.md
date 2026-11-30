# Không truy cập được ECS: định tuyến, Security Group và dịch vụ hệ điều hành

## 1. Tình huống và mục tiêu bài học

Trong mô-đun **CLOUD_PROVIDERS_ALIBABA**, người học triển khai và vận hành ứng dụng trên Alibaba Cloud, từ tài khoản RAM, VPC, ECS, OSS và cơ sở dữ liệu tới container, serverless, sự kiện, giám sát, bảo mật và chi phí. Ở chương **Khắc phục sự cố**, lỗi “không truy cập được ECS” xuất hiện thường xuyên nhưng không có một nguyên nhân duy nhất.

Ví dụ: một máy **Elastic Compute Service (ECS)** đang chạy Spring Boot trên Linux. Sáng nay lập trình viên SSH tới máy bằng địa chỉ public và bị `Connection timed out`. Cùng lúc, HTTP qua ALB có thể vẫn hoạt động bình thường. Một trường hợp khác: máy Windows ECS trả `Connection refused` trên TCP 3389 dù Security Group đã cho phép. Nếu vội mở mọi port hoặc restart instance ngay, người vận hành có thể vừa **không sửa đúng lỗi**, vừa tạo thêm rủi ro bảo mật và mất dữ liệu.

**Nguyên tắc:** truy cập được ECS đòi nhiều lớp hoạt động đồng thời:

1. Đúng **instance, region, VPC, vSwitch, ENI và đích IP/DNS/port**.
2. Có **đường định tuyến hai chiều** tới đích, gồm public IP/EIP, NAT Gateway hoặc kết nối VPC/VPN/CEN khi thích hợp.
3. **Network ACL** (nếu gắn vào vSwitch) cho phép cả request và response.
4. **Security Group** gắn đúng ECS/ENI cho phép traffic theo protocol, source và destination port.
5. **Firewall của hệ điều hành** không chặn.
6. **Dịch vụ** SSH/RDP/web server thực sự lắng nghe trên đúng IP/port.
7. **Xác thực/ủy quyền và trạng thái OS** cho phép phiên được thiết lập sau khi TCP kết nối.

Sau bài học, người học có thể:

- Chuyển thông báo `timeout`, `refused`, `permission denied`, DNS error và TLS error thành các giả thuyết kiểm chứng được.
- Vẽ và kiểm tra đường đi từ **laptop/VPN/bastion** đến **public IP/EIP hoặc private IP** ECS.
- Phân biệt **public vs private access**, **SNAT vs DNAT**, SG stateful vs NACL stateless và OS firewall.
- Dùng **ECS Self-service Diagnostics, Network Connectivity Diagnostics, NIS Reachability Analyzer, Workbench, Session Manager, VNC và Cloud Assistant** đúng giới hạn.
- Chẩn đoán Linux `sshd`, `firewalld`/`ufw`/`nftables`, disk/CPU pressure; Windows `TermService`, RDP port và Windows Defender Firewall.
- Viết runbook theo nguyên tắc **đo trước, thay ít nhất có thể, xác minh từ đúng nguồn, rollback và audit**.
- Thực hành các tình huống SSH/RDP/HTTP không kết nối trên ECS test mà **không mở cổng quản trị ra toàn Internet**.

Ví dụ trong bài dùng Linux và Windows Server, VPC, ECS, EIP, NAT Gateway, ALB, RAM và CloudMonitor. Tên menu/API, khả năng sử dụng Workbench/VNC và mạng tùy region, edition/OS/instance type; đối chiếu tài liệu hiện hành trước khi thao tác trên production.

## 2. Phân lớp kết nối: “không vào được” là lỗi ở đâu?

### 2.1. Đường đi một TCP connection

```mermaid
flowchart LR
    C["Client laptop / VPN / bastion<br/>source IP:port"] --> N["Internet / private WAN<br/>routing + DNS"]
    N --> P["EIP / ECS public IP<br/>hoặc NAT DNAT / VPN / CEN"]
    P --> R["VPC route + vSwitch<br/>ENI network path"]
    R --> A["vSwitch Network ACL<br/>stateless filter"]
    A --> S["ECS Security Group<br/>stateful filter"]
    S --> F["Linux / Windows firewall"]
    F --> L["TCP listener<br/>sshd / TermService / app"]
    L --> H["SSH/RDP/HTTP<br/>authentication + application"]
```

Đây là **mô hình chẩn đoán**, không phải thứ tự xử lý packet nội bộ chính xác của mọi loại gateway. Public IP có thể được ánh xạ bởi hạ tầng cloud, và từng đường đi có thể không dùng tất cả thành phần. Nhưng nếu một lớp cần thiết chặn packet, kết nối đầu cuối vẫn thất bại.

**Hãy luôn xác định 5-tuple**: `source IP, source port, destination IP, destination port, protocol`. Khi có NAT, địa chỉ nguồn/đích nhìn thấy tại ECS có thể khác địa chỉ do người dùng tưởng tượng; đừng chép CIDR vào SG hoặc ACL mà chưa xác định **source mà tầng đó thực sự quan sát**.

### 2.2. Phân biệt ba bài toán phổ biến

| Bài toán | Ví dụ | Các lớp đáng kiểm tra đầu tiên |
| --- | --- | --- |
| **Quản trị SSH/RDP** | Laptop → Linux ECS TCP 22 hoặc Windows ECS TCP 3389 | IP/public access, SG/NACL, OS firewall, daemon, authentication. |
| **Truy cập ứng dụng trên ECS** | Browser → HTTPS 443 qua ALB → backend 8080 | DNS/TLS, ALB listener/server group/health, SG backend, app listener. |
| **ECS gọi ra ngoài** | ECS → package repository, OSS public endpoint hoặc API đối tác | DNS, default route/IPv4 gateway khi dùng, SNAT/EIP, SG egress, NACL chiều ra/về. |

Không áp một bản vá cho cả ba. Thí dụ, **thêm inbound TCP/22** không sửa được tình huống ECS không truy cập package repository; **thêm SNAT** không tự cung cấp quyền SSH từ Internet vào private ECS.

## 3. Chẩn đoán từ triệu chứng, không đoán từ một lệnh ping

| Thông báo/hiện tượng | Giải thích gần đúng | Kiểm tra có giá trị |
| --- | --- | --- |
| `Connection timed out` | TCP SYN không nhận phản hồi trong thời hạn; có thể do route/ACL/SG/host firewall drop hoặc máy/đường truyền không hoạt động | Public/private path, source CIDR, SG/NACL, TCP probe, listener qua VNC. |
| `Connection refused` | Đường tới host có thể hoạt động nhưng không có listener hoặc host/firewall chủ động gửi TCP RST; cũng có thể do middlebox reject | `ss -lntp`/`Get-NetTCPConnection`, OS firewall REJECT, port đúng chưa. |
| `No route to host` / `Network is unreachable` | Route/gateway/local network không thể chuyển tới đích hoặc nhận ICMP unreachable | `ip route`/VPN route/route table, gateway, mạng nguồn. |
| `Permission denied (publickey)` | SSH transport tới server rồi nhưng **authentication bị từ chối** | Username, key mapping, authorized_keys/permissions, `sshd_config`, auth logs. |
| `Connection reset by peer` | TCP established rồi bị đóng/đặt lại, hoặc service/agent/policy reset | Server logs, sshd/TermService, rate limit, connection count và middleboxes. |
| RDP yêu cầu credentials nhưng không đăng nhập được | TCP/RDP reachable; user rights, password, NLA, account lockout hoặc license/session | Event Viewer, local security policy, đúng user/domain/time. |
| `Name or service not known` / DNS timeout | Client chưa phân giải được hostname; chưa chứng minh ECS hay SSH hỏng | `nslookup`/`Resolve-DnsName`, private DNS/VPC route, TTL/old IP. |
| HTTP 502/503 từ ALB | Listener có thể hoạt động nhưng backend health/upstream chưa ổn | ALB server group, health check, backend TCP port/service logs. |
| TLS certificate hoặc HTTP 401/403 | Đường TCP/HTTP có thể đã hoạt động; TLS, application auth/ACL/WAF mới là vấn đề | `curl -v`, hostname/SNI, cert chain, application/edge logs. |
| `ping` thất bại nhưng SSH thành công | ICMP bị filter hoặc thiếu ICMP rule | Kiểm tra TCP port thật thay vì lấy ping làm tiêu chí duy nhất. |
| `ping` thành công nhưng SSH timeout | ICMP khác TCP, TCP/22 có thể bị chặn hoặc không có listener | `nc -vz ... 22` / `Test-NetConnection -Port 22`. |

**Timeout không tự chứng minh SG sai.** Refused cũng không 100% chứng minh `sshd` đã ngừng. Hãy kết hợp phép thử TCP từ **nguồn gặp lỗi**, kết quả diagnostics, listener ở OS và nhật ký trước khi sửa.

### 3.1. Thu thập thông tin trước khi chạm cấu hình

Ghi một phiếu điều tra tối thiểu:

```yaml
incident:
  affectedService: "orders-admin-ecs"
  environment: "staging"
  ecsInstanceId: "i-example-placeholder"
  region: "ap-southeast-1"
  vpcId: "vpc-example"
  vSwitchId: "vsw-example"
  eniId: "eni-example"
  accessType: "ssh"       # ssh | rdp | https | private-tcp
  clientNetwork: "office-vpn"
  clientPublicIp: "203.0.113.10"  # TEST-NET example, not a real admin IP
  targetAddress: "10.20.1.25"
  targetPort: 22
  startedAtUTC: "2026-11-29T10:00:00Z"
  symptom: "TCP connection timed out"
  lastKnownGood: "2026-11-29T09:30:00Z"
  recentChanges: ["SG rule update CHG-EXAMPLE"]
  owner: "platform-ops"
```

Các ID/địa chỉ ở trên **chỉ là ví dụ**; `203.0.113.0/24` thuộc khối địa chỉ dành cho tài liệu. Không đính kèm **private key, mật khẩu, cookie phiên, SecurityToken, kubeconfig hoặc thông tin cá nhân** vào ticket. Trong log/metric, gắn request ID hay trace ID theo quyền được phép.

### 3.2. Khi đang ảnh hưởng production

Đánh giá mức tác động ngay từ đầu: **chỉ một người quản trị SSH thất bại** khác với **cả public API không thể phục vụ**. Nếu ALB vẫn trả 200 từ các replicas còn lại, có thể điều tra một ECS trong maintenance window; nếu dữ liệu/availability đang mất, kích hoạt incident commander, notification và runbook ứng cứu. Tránh reboot, thay SG toàn diện hoặc mở `0.0.0.0/0` “cho nhanh” trước khi xác định blast radius.

## 4. Bước đầu tiên: xác minh ECS đang đúng instance và đang hoạt động

Trong **ECS console → Instances**, chọn chính xác **region, resource group, instance ID**:

1. Kiểm tra trạng thái lifecycle: `Running`, `Starting`, `Stopping`, `Stopped`; máy Stopped không phục vụ SSH/RDP.
2. Kiểm tra **Health Status**/system status, CPU/memory/disk I/O và sự kiện bảo trì theo khả năng hiển thị.
3. Kiểm tra VPC/vSwitch, primary/secondary ENIs, private IP, public IPv4, EIP association và billing/network trạng thái thực.
4. Xác minh OS/image là Linux hay Windows, biết username và **port đã cấu hình**, không mặc định mọi máy Linux dùng 22 hoặc Windows dùng 3389.
5. Đối chiếu DNS A/AAAA record của tên máy với IP mục tiêu; nếu đổi EIP, recreate ECS, failover hoặc TTL, địa chỉ cũ có thể không đúng.
6. Xem thay đổi gần nhất về **SG, NACL, route, VPN, Cloud Firewall, sshd_config, RDP/Windows Firewall, image/kernel và resource pressure**.

Nếu CPU/RAM/disk I/O bão hòa, SSH có thể **timeout hoặc treo khi login** dù SG/route không đổi. Nếu root filesystem đầy, các file audit/auth/PAM có thể không ghi được; không tắt xác thực để “sửa”. Alibaba Cloud có hướng dẫn riêng về hung instance do memory pressure, swap và disk full tại [ECS Connection FAQ](https://www.alibabacloud.com/help/en/ecs/instance-connection-faq).

### 4.1. Dùng kênh truy cập ngoài SSH/RDP khi mạng/daemon hỏng

| Công cụ | Cần public IP? | Hoạt động khi SSH/RDP listener hỏng? | Điều kiện và giới hạn |
| --- | --- | --- | --- |
| **Workbench SSH/RDP** | Không nhất thiết | Thường **không** nếu vẫn dùng transport SSH/RDP; password-free có cơ chế riêng | Cần quyền RAM và điều kiện Workbench; có trường hợp yêu cầu allowlist egress Workbench. |
| **Session Manager** | Không | Có thể, khi agent/kênh quản lý đủ điều kiện | Yêu cầu agent, cấu hình và IAM; không giả định hỗ trợ mọi OS/instance. |
| **Cloud Assistant** | Không cần SSH/RDP | Có thể chạy lệnh không tương tác qua agent | ECS Running, Cloud Assistant Agent khỏe, quyền RAM; lỗi nếu agent/OS/network quản lý hỏng. |
| **VNC console** | Không | **Có**, truy cập console khi mạng guest/sshd/RDP hỏng | Cần truy cập ECS console/RAM và thông tin đăng nhập OS; không hỗ trợ mọi instance, không dùng khi Stopped. |

Tài liệu 2026 nêu **VNC** là đường phục hồi khi SSH/RDP bị lỗi, đồng thời giải thích các hạn chế theo instance và lifecycle ([VNC](https://www.alibabacloud.com/help/en/ecs/user-guide/log-on-to-an-instance-by-using-vnc), [Connection methods](https://www.alibabacloud.com/help/en/ecs/user-guide/connect-to-instance)). **Cloud Assistant** có thể gửi lệnh Shell/PowerShell từ console mà không cần SSH/RDP, nhưng **không hoạt động nếu Cloud Assistant Agent không chạy hoặc instance không Running** ([Cloud Assistant](https://www.alibabacloud.com/help/en/ecs/user-guide/send-remote-commands)).

**Phân biệt:** thử VNC thành công chứng minh **console/OS còn tương tác được**, không chứng minh public route hay SSH port đã mở. VNC có thể là nơi **quan sát và sửa đúng dịch vụ bị hỏng**, không phải cơ chế thay thế lâu dài cho SSH/RDP được phân quyền.

## 5. Thử TCP từ đúng nguồn truy cập

**Thử từ client thật** là quan trọng: Security Group hoặc firewall có thể chỉ cho phép IP VPN/office, còn máy của người kiểm tra đã rời VPN hoặc có public IP mới do ISP/NAT. Thử từ một ECS trong cùng VPC sẽ cho kết quả **khác** với thử từ Internet.

### 5.1. Linux/macOS client

```bash
# Từ MÁY CLIENT, thay IP/port bằng mục tiêu được phép kiểm tra:
nc -vz -w 3 203.0.113.20 22

# SSH verbose: tìm bước nào dừng (TCP, key exchange hay authentication):
ssh -vvv -o ConnectTimeout=5 -p 22 ops@203.0.113.20

# Kiểm tra kết nối HTTPS và TLS/HTTP ở cổng ứng dụng:
curl -v --connect-timeout 5 --max-time 12 \
  https://app.example.invalid/health

# Khi dùng hostname:
nslookup app.example.invalid
```

IP và domain ở trên là **TEST-NET/example placeholders**, không truy cập hệ thống thực. `ssh -vvv` có thể in metadata nhạy cảm về username/path/key fingerprint/host; **lọc trước khi chia sẻ log**. Không đưa private key, password hoặc authentication headers vào output của `curl -v`. Không sử dụng `curl -k` để bỏ qua TLS verification.

### 5.2. Windows PowerShell client

```powershell
# Chạy trên Windows client/Windows admin bastion:
Test-NetConnection -ComputerName 203.0.113.20 -Port 3389 -InformationLevel Detailed
Resolve-DnsName app.example.invalid
tracert 203.0.113.20

# Xác minh bạn đang ở đúng nguồn Internet/VPN trước khi sửa SG.
# Public IP thực có thể khác IP trong adapter vì SNAT phía văn phòng.
Get-NetIPConfiguration
```

`TcpTestSucceeded=True` chứng minh **kết nối TCP tới cổng đích được thiết lập từ nguồn đó**; nó không chứng minh username/password RDP đúng, TLS cert được tin cậy hay app xử lý logic bình thường.

### 5.3. Bảng so sánh vantage points

| Nguồn A: laptop ngoài Internet | Nguồn B: bastion trong VPC | Nguồn C: VNC OS console | Giả thuyết |
| --- | --- | --- | --- |
| TCP timeout | TCP OK tới private IP | Listener OK | Public path/EIP/DNAT/SG source CIDR/ACL/firewall theo source. |
| TCP timeout | TCP timeout | Listener OK | SG/VPC route/vSwitch ACL giữa hai nguồn hoặc host firewall từ chối remote. |
| TCP refused | TCP refused | Không có listener | Dịch vụ dừng hoặc sai binding/port. |
| TCP OK, SSH key denied | TCP OK, SSH key denied | `sshd` Running | Authentication, user/key/PAM, không phải route. |
| DNS lỗi | TCP tới IP OK | Listener OK | DNS/client resolver/record/TTL. |
| SSH chậm/treo | SSH chậm/treo | CPU/memory/disk 100% | Host resource pressure, PAM/DNS lookup, disk full. |

Lưu ý một kết nối tới **public IP từ một ECS cùng VPC** có thể đi theo đường hairpin/NAT khác với truy cập private IP; đừng dựa vào mỗi phép thử này để đánh giá nội bộ. Chọn đúng **đích private** khi kiểm thử VPC-only.

## 6. Định tuyến VPC: đường tới đích và đường quay về

Alibaba Cloud **Virtual Private Cloud (VPC)** là mạng logic riêng, gồm một hoặc nhiều **vSwitch** theo zone. ECS gắn **elastic network interface (ENI)** có private IP trong một vSwitch; đường đi phụ thuộc CIDR, route tables, kết nối cross-VPC/on-premises và cổng public khi có.

### 6.1. Đừng nhầm ba loại địa chỉ

| Địa chỉ | Chức năng | Kết nối phù hợp |
| --- | --- | --- |
| **Private IPv4 ECS** | IP của ENI trong VPC, ví dụ `10.20.1.25` | Máy khác cùng VPC, VPC peering/CEN/VPN/Express Connect nếu có route và policy. |
| **Public IPv4 ECS** | Địa chỉ public do ECS gán theo cấu hình mua/bandwidth | Truy cập công khai tới những cổng mà cloud và OS cho phép. |
| **Elastic IP Address (EIP)** | Public IP có thể gắn với ECS hoặc gateway tùy kiểu sử dụng | Public access, dễ điều chuyển khi failover, có lifecycle/billing riêng. |

**Private IP không tự được định tuyến trên Internet.** Máy chỉ có `10.x.x.x` cần **VPN/bastion/private connectivity** cho inbound quản trị, hoặc **DNAT/ALB** nếu chủ động công khai một dịch vụ. Không nhầm EIP gắn vào **NAT Gateway** với EIP gắn **trực tiếp vào ECS**.

### 6.2. Có thật sự cần sửa route `0.0.0.0/0`?

Không nên áp quy tắc chung “ECS không SSH được → thêm default route 0.0.0.0/0”. Trước hết xác định **traffic path**:

- **Trong cùng VPC:** vSwitch/VPC đã có route cho CIDR nội bộ theo mô hình VPC; kiểm tra subnet, ENI/IP và SG/NACL/host firewall.
- **Khác VPC/cùng hoặc khác region:** cần VPC peering, **Cloud Enterprise Network (CEN)/Transit Router**, VPN hoặc Express Connect với route được quảng bá/nhập phù hợp; kiểm tra **CIDR không chồng lấn** và đường về.
- **Từ on-premises qua VPN:** kiểm tra VPN tunnel, BGP/static routes, firewall hai phía, NAT và CIDR của laptop sau VPN.
- **Từ Internet vào ECS public IP/EIP:** kiểm tra địa chỉ public binding, bandwidth và cơ chế Internet access; với **IPv4 Gateway mode**, route table của vSwitch có thể cần default route tới **IPv4 Gateway**.
- **Private ECS đi Internet:** thường dùng **NAT Gateway + SNAT** hoặc EIP/public connectivity phù hợp; kiểm tra route, SNAT entries, IP và outbound policy.

Theo [Alibaba Cloud VPC FAQ](https://www.alibabacloud.com/help/en/vpc/frequently-asked-questions), với VPC có **IPv4 Gateway enabled**, việc ECS có EIP nhưng outbound Internet không hoạt động có thể do **vSwitch route table thiếu default route `0.0.0.0/0` tới IPv4 Gateway**. Đây là **trường hợp có điều kiện**, không phải bằng chứng mọi VPC đều thiếu default route.

### 6.3. Phân tích chiều đi và về

```mermaid
flowchart LR
    A["Office laptop<br/>203.0.113.10"] --> B["VPN Gateway"]
    B --> C["Private network / CEN / TR"]
    C --> D["VPC vSwitch<br/>10.20.1.0/24"]
    D --> E["ECS 10.20.1.25:22"]
    E -. "Response to laptop CIDR" .-> D
    D -. "VPC return route" .-> C
    C -. "VPN / on-prem route" .-> B
    B -. "Return traffic" .-> A
```

Ví dụ này chỉ dùng để minh họa **routing bất đối xứng**. Khi client có IP private sau VPN, Security Group inbound cần cho phép **source CIDR thực** mà ECS nhìn thấy, không nhất thiết public IP laptop trước NAT. Nếu request đến được ECS nhưng **đường về** bị route/ACL/firewall chặn, phía client vẫn thấy timeout.

### 6.4. Kiểm tra trên console

1. ECS → Instances → instance → **Network and Security**: VPC ID, vSwitch ID, ENI(s), IPs, security groups.
2. VPC → vSwitches → chọn vSwitch → **route table association**; xác minh các route cho **đích của response**.
3. Nếu qua CEN/TR/VPN, kiểm tra route từ **nguồn tới ECS**, route từ **ECS về nguồn**, trạng thái attachment/tunnel và policy on-prem.
4. Nếu public/EIP, kiểm tra EIP binding, NAT/IPv4 gateway có liên quan, trạng thái EIP/bandwidth và Cloud Firewall nếu dùng.
5. Từ OS console, so `ip route get <client-ip>` trên Linux hoặc `Get-NetRoute`/`route print` trên Windows với topology; không sửa default gateway bằng tay nếu chưa kiểm tra DHCP/VPC design.

Đừng thêm các route chồng lấn/CIDR quá rộng tùy tiện: có thể đổi đường đi của **toàn vSwitch**, ảnh hưởng RDS, OSS endpoints, Cloud Assistant hoặc ứng dụng khác.

## 7. NAT, EIP, ALB và bastion: chọn đúng đường inbound

### 7.1. SNAT không mở đường inbound SSH

```mermaid
flowchart TB
    P["Private ECS<br/>10.20.1.25"] -->|"Outbound request"| S["NAT Gateway SNAT"]
    S -->|"EIP public source"| I["Internet API"]
    B["Admin from Internet"] -. "Inbound SSH without DNAT: no mapping" .-> S
    B -->|"Explicit public TCP port"| D["NAT Gateway DNAT<br/>mapping to 10.20.1.25:22"]
    D --> P
```

- **SNAT:** cho phép máy private **khởi tạo kết nối đi Internet** qua EIP của NAT Gateway. **Không tự cho phép** người ngoài bắt đầu SSH/RDP tới private ECS.
- **DNAT:** ánh xạ một **EIP:port public** của NAT Gateway sang **private IP:port** của ECS; phải có rule, IP/port đúng và SG/ACL/OS mở tương ứng.
- **EIP trực tiếp ECS:** traffic public tới ECS theo chính sách SG/NACL/OS, **không** cần DNAT của gateway.
- **ALB:** dành cho HTTP/HTTPS với listener, server group và health checks; **không phải cơ chế thông thường để chuyển SSH 22/RDP 3389**. Nếu cần TCP L4 cho dịch vụ khác, đánh giá NLB hoặc phương án được phê duyệt.
- **VPN/bastion/Session Manager:** ưu tiên cho truy cập quản trị private ECS; không cần mở 22/3389 ra Internet công khai.

Tài liệu NAT Gateway phân biệt **EIP gắn thẳng vào ECS** và **EIP gắn NAT Gateway dùng DNAT**, đồng thời lưu ý SNAT là cấu hình riêng cho outbound ([NAT Gateway FAQ](https://www.alibabacloud.com/help/en/nat-gateway/support/nat-gateway-faq)).

### 7.2. Một ví dụ “đúng EIP nhưng sai đích”

Giả sử admin kết nối `203.0.113.20:2222` trong khi NAT DNAT map:

```text
NAT Gateway EIP:2222/TCP  →  ECS 10.20.1.25:22/TCP
```

Khi đó:

1. Client phải dùng **port public 2222**.
2. Network ACL/SG/OS firewall cần được kiểm tra **trên đường và port đích thực tương ứng**; đừng mặc định một allow rule 2222 ở host đủ để SSH listener 22 hoạt động.
3. Nếu mapping tới một ECS đã đổi private IP/recreated, phải cập nhật đúng DNAT entry.
4. Nếu có **Cloud Firewall** hoặc kiểm soát tại gateway, phải kiểm tra thêm policy ở lớp đó.
5. Cần xác minh từ **nguồn bên ngoài** thật. Một phép thử từ chính ECS đến NAT EIP có thể không phản ánh đường inbound thực.

Đừng tạo DNAT public cho SSH nếu doanh nghiệp đã có VPN/Session Manager: đó là mở thêm attack surface không cần thiết. Nếu buộc phải làm, dùng IP allowlist, strong auth, logging và thay đổi có hạn.

## 8. Security Group: lớp stateful gắn với ECS/ENI

**Security Group (SG)** là virtual firewall kiểm soát inbound/outbound traffic của ECS. Trong VPC, nó áp trên ENI/instance, có thể có **nhiều SG** liên quan; không chỉ xem một SG thấy allow rồi kết luận tất cả đều cho phép.

### 8.1. SG khác Network ACL thế nào?

| Đặc tính | Security Group | Network ACL |
| --- | --- | --- |
| Phạm vi | ECS/ENI và groups | vSwitch/ENIs trong vSwitch được gắn ACL |
| Stateful | **Có**: response của session inbound hợp lệ được tự cho phép | **Không**: cần allow request và response riêng |
| Rule evaluation | Priority, allow/deny, SG type và policy mặc định | Ưu tiên từ số nhỏ, **first matching rule** |
| Chiều traffic | Inbound/Outbound | Inbound/Outbound |
| Chức năng | Kiểm soát truy cập tới instance/nhóm instances | Chính sách rộng cho network subnet, defense in depth |
| Lỗi thường gặp | Sai source CIDR, port, rule priority, SG gắn sai ENI | Bỏ rule cho ephemeral return ports, deny ưu tiên cao, gắn sai vSwitch |

Theo tài liệu ECS **Security Group Rules** (cập nhật 12/10/2026), SG **stateful** cho phép return traffic của một session được cho phép; việc đổi SG liên kết có thể ảnh hưởng session đang tồn tại và cần change process ([ECS Security Group Rules](https://www.alibabacloud.com/help/en/ecs/user-guide/security-group-rules)). Network ACL được Alibaba Cloud mô tả là **stateless** ([VPC Access Control](https://www.alibabacloud.com/help/en/vpc/access-control)).

### 8.2. Một mẫu allow rule **tối thiểu**

Giả sử **nguồn quản trị thực** là một địa chỉ văn phòng cố định `203.0.113.10` và ECS Linux dùng TCP 22:

| Direction | Policy | Protocol | Port (destination) | Source | Diễn giải |
| --- | --- | --- | --- | --- | --- |
| Inbound | Allow | TCP | 22/22 | `203.0.113.10/32` | Chỉ IP quản trị này vào SSH. |
| Inbound | Allow | TCP | 443/443 | Theo nhu cầu, thường tại ALB thay vì ECS public | Nếu ECS có HTTPS public thật. |
| Outbound | Theo policy | Theo nhu cầu | Đích thực | Theo mô hình | Phục vụ kết nối ECS **khởi tạo** ra ngoài, không cần thêm outbound chỉ vì SSH response với SG stateful. |

**Không thêm `0.0.0.0/0` cho TCP 22 hoặc 3389** chỉ để chứng minh mạng hoạt động. Nếu nguồn đi qua VPN/NAT, `203.0.113.10/32` chỉ là ví dụ—phải thay bằng source mà SG thực sự nhìn thấy. Đối với Workbench, service có thể dùng **CIDR nguồn của Workbench** theo vùng và cách kết nối; kiểm tra thông báo/allowlist trong hướng dẫn Workbench thực tế, tránh hardcode dải từ một bài viết cũ ([Workbench SSH Troubleshooting](https://www.alibabacloud.com/help/en/ecs/ssh-connection-issues-to-linux-instances-through-workbench)).

### 8.3. Các lỗi SG nên rà từng bước

1. **Sai region/account/SG:** console đang ở region khác hoặc đang xem SG của một ENI không liên quan.
2. **SG không gắn đúng:** instance có primary ENI và secondary ENI, traffic đích vào ENI khác. Kiểm tra SG associations.
3. **Sai chiều:** SSH/RDP từ ngoài vào là **inbound**; service gọi outbound API là **outbound**.
4. **Sai protocol/port:** default SSH TCP 22, RDP TCP 3389; có thể được cấu hình port khác, hoặc qua DNAT public port khác.
5. **Sai source:** IP nhà mạng đổi, VPN chưa bật, proxy/bastion dùng source private IP, có NAT/Cloud Firewall làm source khác.
6. **Rule deny/priority:** có explicit **deny** ưu tiên cao hơn allow, hoặc kết hợp nhiều SG khiến kết quả không như kỳ vọng.
7. **SG type:** basic vs advanced/enterprise có hành vi intra-group/default isolation khác nhau; không mặc định các instances cùng SG luôn liên lạc tự do.
8. **IPv4/IPv6 mismatch:** hostname trả AAAA nhưng chỉ có rules IPv4, client chọn IPv6.
9. **Cloud Firewall hoặc ACL:** SG allow chưa bảo đảm packet đi qua các lớp khác.

Alibaba Cloud có **ECS Diagnostics → Security Group Rule Diagnosis** cho các port thường gặp (22, 3389, 80, 443, 8080, ICMP) và custom source IP/port. Dùng kết quả để định vị rule, nhưng vẫn thực hiện thử TCP từ client thật ([Check Security Group Rules](https://www.alibabacloud.com/help/en/ecs/user-guide/safety-set-of-rules-to-detect)).

### 8.4. Không dựa vào một giả định “SG mặc định cho phép hết”

Basic SG và Advanced/Enterprise SG có **implicit default rules** khác nhau, nhất là outbound và truy cập giữa members; quyền có thể bị đổi bởi custom rules hoặc explicit denies. Khi troubleshoot, mở đúng **effective inbound/outbound rule set** của SG type thực trong console, không áp một template default cho mọi account. Trường hợp trả lời SSH traffic thuộc **đã thiết lập một session hợp lệ** thường được SG stateful cho phép tự động, nhưng **connection mới do ECS khởi tạo** vẫn cần kiểm tra egress policy.

### 8.5. Thay SG an toàn khi đang bị khóa cửa

Nếu thật sự thiếu allow:

1. Xác minh VNC/Cloud Assistant hoặc một phiên quản trị dự phòng còn dùng được.
2. Lưu snapshot/export cấu hình và change ticket, xác nhận nguồn cụ thể `/32` hoặc CIDR VPN.
3. **Thêm** allow rule hẹp theo TCP destination port thực; không thay toàn bộ rules.
4. Test từ đúng client + port, lưu TCP result và thời gian.
5. Nếu không hiệu quả, xem tiếp ACL/host firewall/listener, **không tiếp tục mở rộng CIDR vô hạn**.
6. Gỡ rule thử hoặc giữ policy chính thức được phê duyệt; kiểm tra rules sau sửa và audit qua ActionTrail.

**Tránh thay đồng loạt SG của mọi production ECS** để chữa một máy. Trong bối cảnh nhiều SG, việc remove old association có thể làm đứt session; dùng thay đổi tuần tự và rollback path như tài liệu SG đề xuất.

## 9. Network ACL: thiếu rule cho chiều về cũng gây timeout

Network ACL nằm ở **vSwitch layer** và kiểm soát ENIs trong vSwitch được gắn. Nó **stateless**: một allow inbound TCP/22 **không tự cho phép** gói SSH response từ ECS tới client. Quy tắc được đánh giá theo **priority tăng dần từ 1** và lấy **rule match đầu tiên**; explicit deny có thể khiến packet bị drop âm thầm.

### 9.1. Vì sao ephemeral port quan trọng?

Một client tạo TCP connection:

```text
Client 203.0.113.10:53124  →  ECS 10.20.1.25:22  [SYN]
ECS 10.20.1.25:22       →  Client 203.0.113.10:53124 [SYN-ACK]
```

**Destination port** của gói chiều về là **53124**, không phải 22. Với NACL strict:

| Direction tại vSwitch ECS | Source/Destination theo rule | Protocol, destination port | Action |
| --- | --- | --- | --- |
| **Inbound** | Source `203.0.113.10/32` | TCP **22** | Allow |
| **Outbound** | Destination `203.0.113.10/32` | TCP **client ephemeral range**, ví dụ `1024–65535` | Allow |

Theo tài liệu Network ACL của Alibaba Cloud, **để hỗ trợ đa loại client**, outbound rule cho ephemeral ports có thể dùng **1024–65535**; OS thực thường có phạm vi hẹp hơn, nhưng NAT/VPN thay đổi cổng source. Việc thu hẹp thêm phải dựa trên kiến trúc và packet evidence. Đồng thời phải kiểm tra NACL/ACL ở **vSwitch nguồn** nếu hai ECS trao đổi qua các vSwitch khác nhau ([VPC Network ACLs](https://www.alibabacloud.com/help/en/vpc/network-acl-overview)).

### 9.2. Các chi tiết thường khiến chẩn đoán sai

- NACL chỉ ảnh hưởng các **ENIs trong vSwitch được gắn**; không tự áp cho mọi loại tài nguyên trong VPC.
- Traffic giữa hai ECS trên **cùng một vSwitch** có những ngoại lệ áp dụng NACL; không lấy thành công cùng vSwitch để kết luận ACL giữa hai vSwitch đúng.
- Một vSwitch chỉ liên kết **một Network ACL** theo mô hình tài liệu hiện hành.
- Priority **nhỏ hơn được xử lý trước**. Một deny priority 1 có thể chặn allow priority 10.
- Nếu ACL cho SSH request nhưng **chặn client ephemeral ports chiều về**, client vẫn nhìn như timeout.
- IPv4 vs IPv6 ACL policies, source/destination CIDR, custom DNS và gateway traffic cần được kiểm tra riêng.
- Nếu máy chỉ không truy cập được dịch vụ từ một vSwitch cụ thể, **ACL của vSwitch đó** là ứng viên mạnh.

Tài liệu [VPC Network ACLs](https://www.alibabacloud.com/help/en/vpc/network-acl-overview) giải thích rule evaluation, return packets và default behavior; kiểm tra thêm [ECS Network Connectivity Diagnostics](https://www.alibabacloud.com/help/en/ecs/user-guide/diagnostic-items-of-ecs-network-connectivity-diagnostics) để xác minh coverage theo đường đi. **Không tắt toàn bộ ACL production** chỉ để test; thay rule có phạm vi và approval, rồi test cả outbound/return path.

## 10. Linux ECS: dịch vụ SSH, IP binding và firewall của hệ điều hành

Khi route/SG/NACL có vẻ đúng nhưng TCP 22 vẫn không đến nơi, dùng **VNC hoặc Cloud Assistant** để kiểm tra ngay trong OS. Hạn chế sửa cấu hình nếu chưa có console recovery path; một lệnh firewall sai có thể khóa cả SSH đang dùng.

### 10.1. Đọc tình trạng OS (read-only)

```bash
# Chạy trên Linux ECS qua VNC/Cloud Assistant/SSH đang hoạt động:
date -u
uptime
ip -br address
ip route
ip route get 203.0.113.10
ss -lntp
sudo ss -lntp 'sport = :22'

# Tên service có thể là sshd (Alibaba Cloud Linux/RHEL family)
# hoặc ssh (Ubuntu/Debian):
systemctl status sshd --no-pager
systemctl status ssh --no-pager

# Giám sát lỗi và sức khỏe:
journalctl -u sshd --since "30 minutes ago" --no-pager
journalctl -u ssh --since "30 minutes ago" --no-pager
df -h
df -i
free -m
```

**Đọc kết quả theo ngữ cảnh:** một trong hai lệnh `systemctl status` có thể báo `Unit not found` là bình thường nếu distro dùng tên service còn lại. `ip route get 203.0.113.10` chỉ là phép kiểm tra cách kernel chọn **route trả lời** tới địa chỉ ví dụ; dùng source IP thực khi điều tra. `sshd` có thể nghe port đã đổi thay vì 22; lệnh `ss -lntp` chung giúp phát hiện.

### 10.2. Kiểm tra `sshd`

```bash
# Kiểm tra cú pháp trước khi thay đổi hoặc restart sshd:
sudo /usr/sbin/sshd -t

# Xem các giá trị hiệu lực cơ bản, tùy OpenSSH version:
sudo /usr/sbin/sshd -T | grep -E \
  '^(port|listenaddress|passwordauthentication|pubkeyauthentication|permitrootlogin|allowusers|denyusers)'

# Kiểm tra file cấu hình và drop-in directory bằng quyền phù hợp:
sudo grep -nE '^(Port|ListenAddress|PasswordAuthentication|PubkeyAuthentication|PermitRootLogin|AllowUsers|DenyUsers)' \
  /etc/ssh/sshd_config
```

Nếu `sshd -t` trả lỗi, **không restart/reload daemon ngay**. Kiểm tra file `/etc/ssh/sshd_config`, đường dẫn include, Port/ListenAddress, host key permissions hoặc xung đột port; backup file và sửa đúng một thay đổi. Trên OpenSSH mới, `sshd -T` có thể cần `-C user=...,host=...,addr=...` để đánh giá các `Match` blocks theo connection; không coi output mặc định là toàn bộ chính sách cho mọi user.

**Một lỗi điển hình:** `sshd` chỉ nghe `127.0.0.1:22`. Lúc đó `ssh localhost` ngay trên máy có thể thành công nhưng SSH từ network thất bại. Cần cấu hình ListenAddress đúng private ENI/IP được phép, test cú pháp và reload có console dự phòng; không đổi ListenAddress thành public IP chỉ vì thấy địa chỉ đó trong ECS console—EIP/public IPv4 có thể là địa chỉ được ánh xạ ở cloud, **không nằm trên giao diện guest OS**.

### 10.3. SSH key/authentication không phải mạng

Khi client đã thấy SSH host key hoặc báo `Permission denied (publickey)`, TCP đã đến daemon; kiểm tra:

- Username phù hợp image (`ecs-user`, `root`, `ubuntu`... tùy bản phát hành/chính sách), keypair đúng.
- `~/.ssh` và `authorized_keys` có owner/permissions phù hợp, user home không có quyền không an toàn.
- `PasswordAuthentication`, `PubkeyAuthentication`, `PermitRootLogin`, `AllowUsers/DenyUsers`, PAM, account lockout.
- Thời gian/hostname/DNS reverse lookups và `MaxStartups` nếu kết nối mở chậm hoặc bị drop khi lượng SSH attempts cao.
- Auth logs: `journalctl -u sshd` và `/var/log/secure` (RHEL-like) hoặc `/var/log/auth.log` (Debian-like), theo distro.

Không giải quyết `Permission denied` bằng cách mở 22 cho cả Internet, bật `PermitRootLogin yes` hoặc bật password auth công khai. Dùng SSH key của người dùng thường và quyền `sudo`/RAM phù hợp; reset credentials qua phương án console được phê duyệt nếu cần.

### 10.4. Linux firewall: kiểm tra nhiều công cụ, nhưng hiểu backend

```bash
# Chỉ đọc trạng thái; công cụ nào vắng mặt tùy OS:
sudo firewall-cmd --state
sudo firewall-cmd --list-all
sudo ufw status verbose
sudo nft list ruleset
sudo iptables -S
sudo ip6tables -S

# Kiểm tra SELinux khi dùng RHEL-like:
getenforce
```

`firewalld`, `ufw`, `nftables` và `iptables` có thể cùng thao tác vào firewall backend; output của một công cụ **không nhất thiết mô tả tất cả rules** (bao gồm Docker/Kubernetes chains hoặc các rules do agent tạo). Không flush toàn bộ tables/disable firewall; nếu cần sửa, thêm **allow chính xác source CIDR + destination port** qua công cụ đang quản lý rules, kiểm tra persistent rules và ghi lại rollback.

Nếu SELinux `Enforcing`, lỗi service bind non-standard port hoặc permissions có thể do label/policy; **không vội `setenforce 0`**. Xem audit logs AVC, `semanage port -l` khi có tool phù hợp và thiết kế policy tối thiểu. Lệnh thay đổi cần security review.

Theo [Alibaba Cloud Linux Firewall Guide](https://www.alibabacloud.com/help/en/ecs/user-guide/enable-or-disable-the-system-firewall-in-a-linux-instance), Security Group và host firewall phải cùng cho phép. **Đừng sửa một lớp bằng cách tắt lớp còn lại toàn cục**.

### 10.5. Resource pressure khiến sshd không phản hồi

Ngay cả khi `sshd` hoạt động và SG allow, ECS có thể không cấp được process/session mới nếu:

- RAM cạn dẫn tới swap thrashing, OOM killer hoặc dịch vụ bị kill.
- CPU load/run queue quá cao, process limit/file descriptors cạn.
- Disk **100% full** hoặc inode full, PAM/sshd không ghi được log.
- IOPS/throughput storage bão hòa, mount NFS/PVC timeout, filesystem read-only.
- Số SSH connections hoặc `MaxStartups` vượt giới hạn, fail2ban/security agent khóa source IP.

Quan sát bằng VNC/Cloud Assistant/CloudMonitor: `top`/`free -m`/`vmstat 1 5`/`df -h`/`df -i`/`iostat -x` (nếu có) và logs. Trước khi kill process/reboot, xác minh service đang phục vụ người dùng, chụp trạng thái và snapshot/backup khi có thể. Nếu memory/disk đang treo toàn OS, Cloud Assistant cũng có thể fail; không coi Agent failure là dấu hiệu duy nhất về mạng.

## 11. Windows ECS: RDP 3389, TermService và Windows Defender Firewall

Windows ECS có luồng xác thực khác Linux: user dùng **Remote Desktop Protocol (RDP)**, mặc định TCP **3389**, chạy trên hệ dịch vụ `Remote Desktop Services` (`TermService`), phụ thuộc RPC, Windows Firewall, Network Level Authentication (NLA), tài khoản và quyền đăng nhập từ xa.

**Trình tự:** đừng reset password hay sửa registry khi TCP/3389 từ ngoài vẫn đang timeout vì Security Group. Chỉ kiểm tra credential/NLA khi TCP listener đã thực sự reachable.

### 11.1. Bảng triệu chứng Windows

| Hiện tượng | Hướng kiểm tra |
| --- | --- |
| `Test-NetConnection -Port 3389` timeout | Public/private route, SG, NACL, Windows Firewall hoặc port thay đổi. |
| `TcpTestSucceeded=False` nhưng VNC vào được | `TermService`, listener, Windows Firewall profile và port RDP hiện hành. |
| TCP 3389 OK, RDP đóng ngay | RDP protocol/NLA, service RPC, session policies, certificates, Windows Event Viewer. |
| RDP hỏi mật khẩu rồi từ chối | Username/domain, password, quyền `Allow log on through Remote Desktop Services`, account lockout hoặc group membership. |
| RDP chỉ lỗi từ một máy văn phòng | IP allowlist, VPN/NAT, client firewall/proxy, OS account policy. |
| Cả RDP và VNC rất chậm | CPU/RAM/disk full, Windows Update reboot pending, network/OS driver issue. |

### 11.2. Lệnh chẩn đoán read-only trên Windows ECS

Sử dụng **VNC hoặc Cloud Assistant** với quyền phù hợp:

```powershell
# Trạng thái Windows RDP và port mặc định:
Get-Service -Name TermService
Get-NetTCPConnection -LocalPort 3389 -State Listen -ErrorAction SilentlyContinue

# Kiểm tra cấu hình cổng trong registry (read-only):
Get-ItemProperty -Path 'HKLM:\SYSTEM\CurrentControlSet\Control\Terminal Server\WinStations\RDP-Tcp' -Name PortNumber

# Địa chỉ IP/gateway/DNS và route:
Get-NetIPConfiguration
Get-NetRoute -AddressFamily IPv4
Get-NetFirewallProfile
Get-NetFirewallRule -DisplayGroup "Remote Desktop" |
  Select-Object DisplayName, Enabled, Direction, Action, Profile

# Xem event logs, điều chỉnh thời gian/ID theo mục tiêu điều tra:
Get-WinEvent -LogName System -MaxEvents 30 |
  Select-Object TimeCreated, Id, LevelDisplayName, ProviderName, Message
```

**Chú ý:** DisplayGroup phụ thuộc ngôn ngữ OS; `"Remote Desktop"` có thể khác trên Windows localization. `Get-NetTCPConnection -LocalPort 3389` không thấy listener có thể vì RDP đã đổi port. Cần lấy **`PortNumber` thực từ registry** trước khi kết luận dịch vụ chết. Theo tài liệu Alibaba Cloud, trường `PortNumber` nằm dưới `...Terminal Server\WinStations\RDP-Tcp` và có thể được đổi; muốn kết nối phải sử dụng đúng port mới ([Windows ECS RDP port](https://www.alibabacloud.com/help/en/ecs/why-can-t-i-log-on-to-a-windows-instance-using)).

### 11.3. Lỗi Windows Defender Firewall

Một Windows Firewall inbound rule có thể chỉ bật cho profile **Domain** nhưng NIC hiện được phân loại **Public**; người dùng nhìn SG allow 3389 nhưng Windows vẫn block. Kiểm tra `Get-NetConnectionProfile`, effective firewall policies và rule source restrictions.

```powershell
Get-NetConnectionProfile
Get-NetFirewallProfile | Select-Object Name, Enabled, DefaultInboundAction
Get-NetFirewallRule -Direction Inbound -Enabled True |
  Where-Object { $_.DisplayName -match 'Remote|RDP' } |
  Select-Object DisplayName, Action, Profile, Enabled
```

Nếu cần mở RDP, ưu tiên **cấp đúng IP VPN/bastion ở SG** và rule Windows Firewall **đúng interface/profile/RemoteAddress**, không disable toàn bộ Windows Firewall hoặc bật rộng cho `Any`. Dùng change ticket và đường VNC dự phòng; policy Group Policy/EDR có thể ghi đè local firewall rule.

### 11.4. Lỗi dịch vụ hệ điều hành

Khi `TermService` không Running hoặc không có listener:

1. Xem **Event Viewer**: System, Application và **TerminalServices-LocalSessionManager/RemoteConnectionManager** khi có.
2. Kiểm tra dependencies (đặc biệt RPC), Windows Updates/restart pending, CPU/memory pressure và port conflicts.
3. Xác minh RDP đã được bật, account có quyền Remote Desktop Users/Administrators theo policy.
4. Nếu port 3389 bị một process khác chiếm, xác định PID qua `Get-NetTCPConnection` + `Get-Process`. **Không kill process chưa biết**, có thể là thành phần hệ thống.
5. Nếu cấu hình port cần sửa, snapshot OS disk và theo runbook chính thức; việc sửa Registry/TermService có thể yêu cầu reboot. Đừng làm trong production chỉ từ một kết quả `Test-NetConnection`.

Tài liệu [Troubleshoot Windows ECS Remote Connections](https://www.alibabacloud.com/help/en/ecs/solution-to-failure-in-remote-connection-to-windows-instance) khuyến nghị **Self-service Diagnostics**, sau đó VNC/Cloud Assistant để kiểm tra instance status, Windows network/service, firewall và port. Những bước như `netsh winsock reset`, reset TCP/IP stack hoặc sửa registry có nguy cơ làm mất kết nối khác; chỉ dùng khi lỗi đã được khoanh vùng và có rollback.

## 12. Ứng dụng web chạy trên ECS: ALB, reverse proxy và binding

Không truy cập được website Java trên ECS **không đồng nghĩa không SSH được**. Tách bốn lớp:

1. **DNS/TLS ở client:** domain trả IP ALB/EIP nào, certificate/SNI có đúng không?
2. **Listener ở ALB hoặc NLB:** protocol/port, frontend SG/ACL, listener rule.
3. **ALB server group → ECS backend:** đúng ECS, backend port, health check path/status và security policy giữa ALB với ECS.
4. **Process trong ECS:** Nginx/Apache/Spring Boot lắng nghe đúng IP/port, không crash/oom, đọc được DB/OSS khi phục vụ.

### 12.1. Luồng ALB HTTPS tới Spring Boot

```mermaid
flowchart LR
    C["Browser / client"] -->|"HTTPS 443"| A["ALB HTTPS listener"]
    A -->|"HTTP 8080 hoặc HTTPS backend"| B["ALB server group"]
    B --> E["ECS private IP<br/>Security Group + firewall"]
    E --> J["Spring Boot<br/>:8080"]
    A -. "Health check" .-> J
    J --> DB["RDS / external APIs"]
```

Nếu client nhận `502/503` từ ALB, ALB listener **có thể hoạt động** nhưng backend health check hoặc upstream đang lỗi. Kiểm tra:

- Listener forward rule có dẫn tới đúng server group/port hay không.
- ECS/ENI có đúng **private IP** của backend và backend được đăng ký không.
- Health check **protocol, path, Host header, port, success status codes** có khớp ứng dụng không; `/actuator/health` có thể trả 401 nếu bị auth.
- SG/OS firewall cho phép traffic **từ ALB/health check sources theo tài liệu và cấu hình sản phẩm**, không cho toàn Internet trực tiếp vào port backend 8080.
- Backend có trả response dưới timeout của ALB, hay thread pool/DB connection đã bão hòa?

**Không mở 8080 public** chỉ vì thấy ALB health check fail. Nếu ALB đến ECS bằng private path, cấu hình allow hẹp theo **SG/CIDR nguồn hợp lệ**, kiểm tra product-specific backend security rules.

### 12.2. Kiểm tra listener bên trong Linux ECS

```bash
# Chạy trên ECS (read-only):
sudo ss -lntp
sudo ss -lntp 'sport = :8080'
systemctl status orders-api --no-pager
journalctl -u orders-api --since "20 minutes ago" --no-pager

# Thử ngay tại ECS, chỉ kiểm tra local process:
curl --fail-with-body --connect-timeout 3 --max-time 5 \
  http://127.0.0.1:8080/actuator/health
```

Nếu local curl trả HTTP 200 nhưng **từ ALB/VPC tới privateIP:8080** timeout, xem:

- `ss` hiển thị `127.0.0.1:8080`: process chỉ bind loopback; chỉ Nginx local trên **cùng host** mới tiếp cận. Nếu ALB trực tiếp tới Java, app cần bind private interface hoặc `0.0.0.0` với SG/firewall hạn chế.
- `ss` hiển thị `0.0.0.0:8080`: listener nhận IPv4 trên interfaces; tiếp tục kiểm tra SG/NACL/OS firewall/route và request logs.
- `ss` hiển thị `[::]:8080`: IPv6 socket binding phụ thuộc OS dual-stack config; test IPv4 riêng, không tự suy từ một chuỗi.
- Process crash/startup failed, port conflict, JVM OutOfMemoryError, wrong environment config, Spring Security chặn health endpoint.
- Nếu qua **Nginx reverse proxy** trên ECS, app chỉ bind 127.0.0.1 có thể là chủ ý; external service phải lắng nghe 80/443 ở Nginx và kiểm tra `proxy_pass` đúng.

### 12.3. Spring Boot bind address và health probes

```yaml
server:
  address: 0.0.0.0
  port: 8080

management:
  endpoints:
    web:
      exposure:
        include: health,info
  endpoint:
    health:
      probes:
        enabled: true
```

Đây chỉ là **ví dụ khi ALB cần tiếp cận ứng dụng trực tiếp qua private ENI**. `0.0.0.0` không có nghĩa mở cổng public nếu SG/firewall đúng, nhưng nếu cấu hình public allow rộng, bạn sẽ vô tình expose Spring Boot. Cần xác minh actuator endpoints không rò thông tin nhạy cảm và health behavior đúng.

Trong ECS chỉ chạy một Spring Boot service trực tiếp, điều tra theo chuỗi:

```text
Local curl 127.0.0.1:8080 = 200
VPC bastion curl privateIP:8080 = timeout
ALB backend health = unhealthy
=> nghi binding, SG/NACL hoặc OS firewall; KHÔNG bắt đầu bằng DB tuning.
```

Ngược lại nếu local curl cũng fail, xem **process logs/port binding** trước. Nếu local và bastion đều OK mà ALB 503, xem **ALB server group/health check/Host routing**. Cần cố định 5-tuple mỗi test để tránh so sánh những đường mạng khác nhau.

## 13. Alibaba Cloud Diagnostics và Network Intelligence Service

Alibaba Cloud cung cấp nhiều công cụ có phạm vi khác nhau:

| Công cụ | Quan sát/công việc | Điều không thể khẳng định |
| --- | --- | --- |
| **ECS Self-service Troubleshooting** | Kiểm tra common ports, SG, guest firewall/listener theo phần hỗ trợ | Không thay phép thử từ client khi kết quả network/host thay đổi theo nguồn. |
| **Security Group Rule Diagnosis** | Phân tích inbound rules với protocol, port và source IP | Không nói chắc dịch vụ `sshd`/TermService thật sự đang nghe. |
| **ECS Network Connectivity Diagnostics** | Phân tích cấu hình đường mạng giữa nguồn/đích, SG, routes và ACL | Không xác nhận **data-plane packets** hiện tại thực sự qua được. |
| **NIS Reachability Analyzer** | Mô phỏng tuyến đường nguồn → đích và chỉ ra điểm chặn ở routing/policy | **Không gửi traffic thực**, không kiểm tra credentials/process. |
| **CloudMonitor** | Health/performance ECS và network/disk/CPU metrics | Không thay TCP probe cụ thể trên port mục tiêu. |
| **VNC console** | Truy cập guest OS khi SSH/RDP hỏng | Không chứng minh Internet ingress/egress đúng. |
| **Cloud Assistant** | Lệnh OS không cần SSH/RDP khi agent khỏe | Không sử dụng được nếu agent/instance/network quản lý hỏng. |
| **ActionTrail** | Audit thay đổi SG/route/instance theo coverage | Không tự quan sát từng packet TCP bị drop. |

ECS [Network Connectivity Diagnostics](https://www.alibabacloud.com/help/en/ecs/user-guide/diagnose-network-connectivity) và [NIS Reachability Analyzer](https://www.alibabacloud.com/help/en/nis/work-with-reachability-analyzer) đều cảnh báo việc phân tích **cấu hình**, không phải phép đo data-plane. NIS có thể phân tích **một chiều**; cần chạy hướng đảo lại khi kiểm tra return path. Kết luận “NIS reachable → chắc chắn SSH đăng nhập được” là sai: `sshd` có thể tắt hoặc account bị khóa.

### 13.1. Quy trình kết hợp diagnostics

1. Trong ECS console, mở **Diagnostics** tại đúng region và chọn đúng instance/ENI.
2. Chạy **Security Group Rule Diagnosis** cho `TCP/22` hoặc `TCP/3389` với **source IP thực**, không chỉ Quick Check từ nguồn mặc định.
3. Nếu có hai cloud endpoints, chạy **Network Connectivity Diagnostics** hoặc NIS cho TCP/port đích để tìm NACL/route/SG blockers.
4. Nếu dùng VPN/on-prem/public, xây source/destination chính xác; xem công cụ có hỗ trợ loại endpoint/route này không.
5. Chạy **TCP test thật** từ đúng client network (PowerShell `Test-NetConnection`, `nc`, `ssh -vvv`).
6. Dùng VNC/Cloud Assistant kiểm tra **listener/firewall/auth logs**; đối chiếu ba loại bằng chứng trước khi sửa.

Nếu diagnostic chỉ báo có khả năng reachable nhưng TCP vẫn timeout, **đừng bác bỏ kết quả thực tế**. Giả thuyết tiếp theo là guest OS firewall, listener, CPU/disk pressure, không đủ agent telemetry, source IP/NAT khác dự kiến hoặc chính sách ngoại vi ngoài phạm vi analyzer.

### 13.2. Khi nào dùng packet capture?

Ở môi trường được phép và cần sâu hơn, packet capture trên ECS có thể xác định packet **đến interface guest OS** hay không:

```bash
# Trên Linux ECS, cần quyền root và sự chấp thuận về thu thập dữ liệu.
# Chỉ giữ vài gói có filter hẹp và giới hạn thời gian:
sudo timeout 20 tcpdump -ni eth0 \
  'tcp port 22 and host 203.0.113.10' -c 30
```

Thay interface `eth0` bằng tên thực từ `ip -br link`; thay IP ví dụ bằng **source như guest OS quan sát** (có thể đã NAT). Nếu thấy SYN đến nhưng không thấy SYN-ACK, kiểm tra firewall/sshd/kernel; nếu thấy SYN và SYN-ACK rời ECS nhưng client timeout, nghi return path/ACL/firewall ở giữa. Nếu **không thấy SYN**, chưa biết chính xác chặn ở đâu: cloud SG/ACL/route, NAT, nguồn client hoặc **capture filter/interface sai** đều là khả năng.

**tcpdump có thể chứa metadata và payload nhạy cảm**: giới hạn filter/số gói/thời gian, không dùng capture full traffic công khai, phân quyền file và retention. Khi không đủ quyền hoặc không quen công cụ, dùng ECS diagnostics và hỗ trợ Alibaba Cloud thay vì thay routing trong lúc sản xuất đang lỗi.

### 13.3. Đối chiếu mốc thay đổi

Để khép chặt nguyên nhân:

- Xác định thời điểm **last-known-good** và **first-failure** theo UTC.
- Xem ActionTrail về thay SecurityGroup/RouteTable/NACL/ENI/EIP, Cloud Firewall, DNAT/SNAT, instance restart/resize.
- Đối chiếu GitOps/IaC/ROS/Terraform, Ansible và Cloud Assistant command history.
- So logs hệ điều hành tại thời điểm đó: `sshd` restart, Windows Update/RDP event, firewall/EDR changes.
- Nếu có nhiều ECS tương tự, so **khác biệt đúng một biến**: SG group list, OS/firewall version, vSwitch/NACL, source client.

Không xóa/ghi đè log để “dọn sạch” khi điều tra; audit có thể cần cho root-cause và security incident.

## 14. Quy trình phân nhánh end-to-end

```mermaid
flowchart TD
    A["Không kết nối được ECS / port"] --> B{"Đúng instance, region, IP và Running?"}
    B -->|Không| B1["Sửa mục tiêu, trạng thái và DNS"]
    B -->|Có| C{"Phép thử TCP từ client thật?"}
    C -->|TCP established| D{"SSH/RDP/HTTP auth thành công?"}
    D -->|Không| D1["Credential, TLS, RDP NLA,<br/>SSHD/PAM hoặc app policy"]
    D -->|Có| OK["Kết nối đạt; kiểm tra user journey"]
    C -->|Timeout| E{"Private hay public path?"}
    E -->|Public| F["EIP/public IP, NAT DNAT,<br/>IPv4 gateway, Cloud Firewall"]
    E -->|Private| G["VPC/VPN/CEN route cả 2 chiều,<br/>CIDR, ENI, vSwitch"]
    F --> H["SG inbound source/port/priority"]
    G --> H
    H --> I["NACL inbound + return ephemeral ports"]
    I --> J["Dùng VNC/Cloud Assistant"]
    J --> K{"OS đang LISTEN đúng IP/port?"}
    K -->|Không| L["sshd/TermService/app,<br/>bind, config, CPU/memory/disk"]
    K -->|Có| M["OS firewall, source address,<br/>packet trace + retry TCP"]
    C -->|Refused| J
```

**Nhánh quyết định không thay thế kiểm chứng:** một đường dẫn có thể có **nhiều lỗi đồng thời**, ví dụ SG thiếu allow và `sshd` cũng dừng. Sửa SG xong mà kết nối chuyển từ timeout sang refused là **tín hiệu tiến bộ**: đã qua lớp drop, giờ tiếp tục xử lý listener.

### 14.1. Chạy từ rẻ và ít nguy hiểm tới tốn kém/nguy hiểm

| Ưu tiên | Việc làm | Rủi ro |
| --- | --- | --- |
| 1 | Kiểm tra thông tin đúng instance/IP/DNS/port/trạng thái | Thấp |
| 2 | `nc`/`Test-NetConnection` từ client và bastion, không đổi gì | Thấp |
| 3 | ECS Diagnostics + NIS config analysis, so route/SG/NACL | Thấp |
| 4 | Workbench/VNC/Cloud Assistant để **đọc** listener/log/firewall | Thấp–trung bình tùy quyền/phiên |
| 5 | Thêm một allow hẹp hoặc sửa service configuration sau backup | Trung bình, cần change ticket |
| 6 | Restart sshd/TermService/host network/reboot ECS | Cao, có thể khóa đường vào hoặc ngắt dịch vụ |
| 7 | Sửa routing VPC diện rộng/disable firewall/đổi NAT production | Rất cao, không thực hiện như bước thử đơn giản |

**Dùng thử nghiệm có giả thuyết:** “SG đang thiếu TCP/22 từ IP VPN mới → thêm một allow /32 → TCP phải chuyển từ timeout thành connected hoặc refused”. Nếu không có kết quả mong đợi, **không thay tiếp ba thành phần khác cùng lúc** mà phải quay lại evidence.

## 15. Runbook 15 phút đầu khi mất SSH/RDP

Đây là một **mẫu runbook ứng cứu**, không phải cam kết xử lý xong trong 15 phút. Từng mốc là thời gian tham khảo để triage trong môi trường có quyền truy cập và chủ sở hữu rõ ràng.

| Khoảng thời gian | Hành động | Bằng chứng tối thiểu |
| --- | --- | --- |
| 0–2 phút | Nhận incident, xác nhận ECS instance/region/status, tác động nghiệp vụ, nguồn/đích/port | Instance ID, error text, UTC timestamp, owner và severity |
| 2–5 phút | TCP test từ client thật và một nguồn khác, so DNS/IP, xem public/private | Kết quả `Test-NetConnection`/`nc`, địa chỉ source, status Running |
| 5–8 phút | ECS diagnostics, SG associations/effective rules, NACL/route/NAT/VPN nếu cần | Diagnostic report và screenshot đã che thông tin nhạy cảm |
| 8–12 phút | VNC/Cloud Assistant: listener, OS firewall, sshd/TermService, CPU/disk | `ss` hoặc `Get-NetTCPConnection`, service logs |
| 12–15 phút | Đưa giả thuyết, lên change nhỏ nhất, phê duyệt, test, rollback nếu không đạt | Change ID, old/new configuration, TCP result, alert status |

Nếu **không có VNC/Cloud Assistant** hoặc không có quyền để xem SG, không tự cấp quyền admin cho mình hoặc mở firewall toàn bộ. Escalate tới RAM/VPC owner, cloud platform admin hoặc Alibaba Cloud Support với thông tin tối thiểu và bằng chứng an toàn.

### 15.1. Mẫu ghi chép trước khi thay đổi

```text
Incident: INC-ECS-SSH-EXAMPLE
Service: orders-admin / staging
ECS: i-example / ap-southeast-1 / vpc-example / vsw-example
Symptoms:
  - Source office VPN: 10.99.4.20 -> ECS 10.20.1.25 TCP/22 timeout
  - Source bastion: 10.20.2.10 -> ECS 10.20.1.25 TCP/22 connected
  - VNC: sshd LISTEN on 10.20.1.25:22
Recent change: VPN address pool moved from 10.98.0.0/16 to 10.99.0.0/16
Hypothesis: SG inbound rule still allows only old VPN source CIDR
Proposed change: allow 10.99.0.0/16 TCP/22 on target SG only
Approval: <platform owner> / <security>
Rollback: remove exactly the new rule
Success: TCP/22 and SSH key authentication from approved VPN
```

Địa chỉ và ID trong mẫu giả định. Một CIDR /16 có thể là **quá rộng** với môi trường thật: dùng CIDR VPN segment đã được network/security phê duyệt và tách network admin plane khi có thể. Không gửi private key hoặc password trong change record.

## 16. Các tình huống chẩn đoán có lời giải

### Tình huống A — SSH timeout sau khi người dùng đổi mạng VPN

**Hiện tượng:** laptop đi qua VPN A SSH tới private ECS `10.20.1.25:22` trước đây thành công, từ sáng nay timeout. Một bastion trong cùng VPC vẫn SSH được. VNC thấy `sshd` Running và LISTEN trên private IP.

**Điều tra:**

1. Xác nhận VPN client đang có IP `10.99.4.20`, khác CIDR cũ `10.98.0.0/16`.
2. Network route hai chiều tới `10.99.0.0/16` được NIS/VPN team xác nhận; return path không bị ACL.
3. SG inbound chỉ cho phép `10.98.0.0/16:22`, không có rule cho CIDR mới.
4. Network admin/security phê duyệt allow **CIDR VPN mới đúng scope**, tránh `0.0.0.0/0`.
5. Sau change, `nc`/SSH từ VPN mới thành công; ghi bằng chứng và giữ lại rule cũ chỉ khi còn nhu cầu.

**Bài học:** nếu nguồn ở cùng VPC thành công nhưng VPN client thất bại, hãy kiểm tra **source CIDR/route/ACL** trước khi restart `sshd`.

### Tình huống B — Windows RDP port thay đổi

**Hiện tượng:** Windows Server ECS vẫn Running. Security Group cho phép 3389 từ bastion, nhưng `Test-NetConnection` báo false. VNC đăng nhập thành công.

**Điều tra:**

1. Trong Windows, `TermService` Running.
2. Registry `RDP-Tcp\PortNumber` là **3390**, không phải 3389.
3. `Get-NetTCPConnection -LocalPort 3390 -State Listen` có listener; `3389` không có.
4. Xác nhận nguyên nhân đổi port trong change history; nếu 3390 là cấu hình được phê duyệt, tạo SG/Windows Firewall allow TCP/3390 từ đúng bastion, rồi kết nối `hostname:3390`.
5. Nếu change không được phê duyệt, security và Windows admin điều tra trước khi rollback registry; thay port có thể phải restart.

**Bài học:** SG mở đúng **port mặc định** không đủ nếu **service đã đổi port**; lỗi không nhất thiết ở VPC.

### Tình huống C — SSH đến ECS nhưng đăng nhập bị từ chối

**Hiện tượng:** TCP/22 thành công, SSH in banner/host key, sau đó `Permission denied (publickey)`.

**Điều tra:**

1. Giữ nguyên SG/NACL; đường TCP cơ bản đã thông.
2. Đối chiếu username và SSH key thực, không in private key.
3. Qua VNC/Cloud Assistant kiểm tra `sshd -t`, `sshd -T` và `authorized_keys` permissions/ownership.
4. Kiểm tra account bị khóa/expired, `AllowUsers`/PAM restrictions và fail2ban.
5. Sửa đúng identity/permission theo quy trình, xác minh key auth và rotate key cũ nếu bị lộ.

**Bài học:** không mở 22 ra mọi IP để xử lý lỗi xác thực.

### Tình huống D — NACL cho SSH inbound nhưng chặn response

**Hiện tượng:** hai ECS nằm ở hai vSwitch; route và Security Group cho TCP/22 đều đúng. NIS hoặc packet trace gợi ý TCP SYN có thể đến máy nhưng không hoàn tất handshake.

**Điều tra:**

1. Tại vSwitch của ECS đích, NACL cho inbound TCP/22 từ source.
2. Outbound NACL chỉ cho phép destination port **22**, không cho phép client ephemeral TCP port.
3. Với client dùng source port `53124`, response từ ECS `22→53124` bị chặn.
4. Sửa outbound allow cho **client CIDR và ephemeral destination port range** được phê duyệt; kiểm tra ưu tiên deny/allow.
5. Test lại từ đúng source, lưu trước/sau và không mở outbound mọi protocol không cần thiết.

**Bài học:** SG **stateful** không cần rule response riêng; NACL **stateless** thì có thể cần.

### Tình huống E — Private ECS đi Internet được, nhưng không SSH được từ Internet

**Hiện tượng:** từ ECS có thể tải package và gọi public API bằng NAT Gateway; nhưng laptop không SSH vào private IP.

**Giải thích:** có **SNAT outbound**, không có inbound DNAT và private IP không định tuyến trên Internet. Điều này **không phải lỗi** nếu kiến trúc dự kiến private-only.

**Hướng xử lý an toàn:** dùng **Workbench/Session Manager**, bastion hoặc VPN cho quản trị; nếu bắt buộc public SSH, thiết kế EIP/DNAT có policy hẹp và phê duyệt, không gắn public EIP vội để “test”.

### Tình huống F — Spring Boot khỏe tại localhost, ALB báo unhealthy

**Hiện tượng:** VNC/SSH vào ECS bình thường; `curl http://127.0.0.1:8080/actuator/health` trả 200. Nhưng ALB backend health check thất bại.

**Điều tra:**

1. `ss -lntp` cho thấy Spring Boot bind **`127.0.0.1:8080`**; ALB đang forward trực tiếp tới ECS private IP:8080.
2. Kết nối từ bastion tới `10.20.1.25:8080` refused/timeout tùy host policy.
3. Nếu thiết kế **ALB → Spring Boot** trực tiếp, cập nhật `server.address` thành IP private/`0.0.0.0` trong change window; giữ backend port chỉ mở cho ALB path qua SG/host firewall.
4. Nếu thiết kế **ALB → Nginx → Spring Boot**, giữ Java localhost nhưng sửa ALB backend port sang Nginx port đã được duyệt.
5. Test ALB health, client HTTPS, request logs và p95/5xx sau rollout.

**Bài học:** localhost thành công **không** chứng minh listener nhận kết nối từ mạng.

### Tình huống G — Không vào được vì disk đầy, không phải vì SG

**Hiện tượng:** ECS Running, SG/route không đổi; cả SSH và Workbench chậm bất thường, VNC đôi lúc còn vào được. CloudMonitor báo disk usage và I/O pressure tăng.

**Điều tra:** xác minh `df -h`, `df -i`, `journalctl`, memory/swap và logs; một ứng dụng ghi logs không giới hạn có thể làm root filesystem đầy, khiến xác thực/session startup thất bại. Khi có bằng chứng và backup, người trực dọn/rotate **đúng file được phép** theo retention policy, không xóa bừa dữ liệu/transaction logs hoặc reset toàn bộ máy.

**Bài học:** sự cố tài nguyên trong OS có thể biểu hiện như mạng, cần đo chéo cloud/guest.

## 17. Khôi phục kết nối có kiểm soát: ít thay đổi, có đường quay lại

### 17.1. Điều kiện trước khi sửa trong production

1. **Quyền và owner:** người thực thi có RAM/OS permission hợp lệ; change ticket hoặc incident approval nếu cần.
2. **Evidence:** lưu SG/ACL/route/sshd_config/firewall state trước sửa; ghi symptom và các kết quả test.
3. **Đường dự phòng:** VNC/Cloud Assistant/bastion vẫn khả dụng hoặc có người trực để xử lý nếu bị lockout.
4. **Backup:** snapshot/restore plan cho system disk nếu thay sshd/PAM, Windows Registry, kernel networking hoặc high-risk OS settings; xác minh chính sách dữ liệu.
5. **Blast radius:** xác định policy đang shared bởi bao nhiêu ECS/vSwitch, không vô tình sửa SG chung của cả production fleet.
6. **Rollback:** mô tả rõ **xóa đúng allow rule mới**, restore đúng file cũ, hoặc chuyển lại route đã được duyệt. Không ghi “rollback = reboot” khi chưa biết nguyên nhân.
7. **Validation:** test từ đúng client, SSH/RDP/auth thành công, business service/ALB health không bị ảnh hưởng, cảnh báo trở lại bình thường.

### 17.2. Mẫu sửa Linux `sshd_config` với khả năng quay lại

**Chỉ thực hiện sau khi đã chẩn đoán đúng lỗi cấu hình, có VNC hoặc kênh dự phòng và change approval.** Dùng `sudo` của người quản trị được phép. Ví dụ thao tác có kiểm soát:

```bash
# Trước tiên kiểm tra cú pháp và sao lưu, KHÔNG sửa file khi chưa xác định lỗi:
sudo /usr/sbin/sshd -t
sudo cp -a /etc/ssh/sshd_config /etc/ssh/sshd_config.bak-approved

# Chỉnh đúng directive bằng editor có kiểm soát rồi test lại:
sudo /usr/sbin/sshd -t

# CHỈ nếu syntax pass và có kênh VNC dự phòng:
sudo systemctl reload sshd

# Trên Ubuntu/Debian có thể cần dùng đơn vị ssh thay cho sshd:
# sudo systemctl reload ssh
```

**Cảnh báo:** đường backup cố định `sshd_config.bak-approved` có thể đã tồn tại; trong thực tế đặt tên có timestamp/Change ID và quản lý mode/owner, không vô tình ghi đè bản tốt. `reload` không cứu được mọi kiểu cấu hình lỗi; trong tình huống quá trình daemon mất listener, có thể cần restart theo runbook. Nếu thay port SSH, phải cập nhật **SG + firewall + client profile** đồng bộ; test cổng mới trước khi thu hồi cổng cũ.

### 17.3. Mẫu thay host firewall có phạm vi

Với `firewalld` đang chạy, trước khi sửa hãy xem active zone và interface bằng `firewall-cmd --get-active-zones`. Một ví dụ **rule tạm thời** cho đúng IP quản trị, chỉ dùng trong môi trường **test/được phê duyệt**:

```bash
# Chỉ làm sau khi xác nhận đúng zone và giao diện của ECS.
sudo firewall-cmd --get-active-zones

# Ví dụ cho TCP/22 từ một IP test; mặc định runtime rule, không permanent:
sudo firewall-cmd --zone=public \
  --add-rich-rule='rule family="ipv4" source address="203.0.113.10/32" port port="22" protocol="tcp" accept'

# Sau khi đo kết nối, gỡ chính xác rule thử nếu không được phê duyệt giữ:
sudo firewall-cmd --zone=public \
  --remove-rich-rule='rule family="ipv4" source address="203.0.113.10/32" port port="22" protocol="tcp" accept'
```

Địa chỉ `203.0.113.10` **không phải IP quản trị thật**; thay bằng nguồn được xác minh. Nếu interface không thuộc zone `public` thì rule này có thể không tác dụng; **không đổi toàn bộ default zone** để sửa vội. Với Windows Firewall, áp cùng nguyên tắc: chỉ tạo inbound rule TCP/3389 (hoặc port thực) từ **RemoteAddress đã duyệt**, log rule name/change ID và xóa rule test sau đo.

Một SG rule cho phép nhưng host firewall không cho phép vẫn **bị chặn**; và ngược lại. Vì vậy không “rollback” bằng cách tắt mọi lớp firewall cùng lúc.

### 17.4. Khi nào cần escalation hoặc Alibaba Cloud Support?

Escalate khi:

- ECS Health Status bị impaired, mất console/VNC/Cloud Assistant, hoặc nghi host/hypervisor issue.
- Network Connectivity Diagnostics/NIS chỉ ra route/SG/NACL không lỗi nhưng packet trace và OS không nhận traffic; cần kiểm tra **data-plane** hay phạm vi sản phẩm khác.
- VPN/CEN/Transit Router routing phức tạp, CIDR overlaps, asymmetric routes hoặc provider-side maintenance.
- EIP/DNAT/IPv4 Gateway có trạng thái bất thường nhưng không có quyền/khả năng sửa an toàn.
- Windows network stack/driver/PAM/SELinux gây lockout và thay đổi cần reboot/migration rủi ro cao.
- Security nghi compromise: SSH port/rules bất ngờ thay đổi, key lạ, unauthorized IP; ưu tiên **incident response và bảo toàn bằng chứng**, không chỉ sửa để đăng nhập lại.

Khi tạo ticket, cung cấp **instance ID, region, UTC time, source/destination 5-tuple, diagnostic task ID, OS error logs đã lọc và thay đổi gần đây**. **Không gửi AccessKey Secret, private key, user password, JWT, session token hoặc dữ liệu khách hàng**.

## 18. Giám sát để phát hiện lỗi kết nối trước khi người dùng báo

### 18.1. Phân biệt ba loại kiểm tra

| Kiểm tra | Mục đích | Giới hạn |
| --- | --- | --- |
| **CloudMonitor instance health** | Instance Running/health và CPU/memory/disk/network | Running không đồng nghĩa SSH/HTTP listener reachable. |
| **Synthetic TCP probe** | Kiểm tra cổng thật từ một hoặc nhiều nguồn đã định | TCP connected chưa chứng minh application/auth khỏe. |
| **Application/business health** | Kiểm tra HTTP response, dependencies và user journey | Phải xử lý auth và PII, tránh probe gây ghi dữ liệu thật. |

Với ứng dụng public phía sau ALB, theo dõi **ALB backend health, 5xx, p95/p99 latency và target count**; với ECS private admin plane, theo dõi **ECS health, Cloud Assistant Agent, SSH/RDP port từ bastion** nếu chính sách cho phép. Một dashboard chỉ có CPU <20% sẽ bỏ sót route/SG/port errors.

### 18.2. Các cảnh báo và ngưỡng tham khảo

| Alert | Điều kiện gợi ý để hiệu chỉnh | Hành động của on-call |
| --- | --- | --- |
| ECS instance/health abnormal | Health impaired hoặc Stopped ngoài maintenance window | Xác nhận instance lifecycle, last change và failover plan. |
| TCP probe SSH/RDP private thất bại | 2–3 lần liên tiếp từ bastion/trusted network | So với VNC/SG/NACL, không tự mở port public. |
| ALB healthy targets giảm | Healthy targets dưới HA minimum | Kiểm tra server group, SG backend, app listener/health. |
| Security Group changes ngoài change window | Rule rộng/bất thường hoặc thay source CIDR | Review ActionTrail, cảnh báo security và rollback có phê duyệt. |
| CPU/memory/disk pressure | Vượt baseline/SLO, swap/IOPS cao, disk/inode gần đầy | Kiểm tra resource exhaustion trước khi restart daemon. |
| SSH/RDP auth failures tăng | Nhiều invalid logins từ source mới | Security incident, rate limiting, key rotation và source block có kiểm soát. |
| VPN/CEN route/tunnel unhealthy | Tunnel down/route withdraw theo nền tảng mạng | Network owner triage và failover path. |
| Synthetic check **No Data** | Agent/probe không gửi kết quả | Điều tra monitoring pipeline, không coi No Data là OK. |

**Đừng đặt trace ID, IP riêng của mỗi phiên, username hoặc token vào Prometheus metric labels**: có thể tăng cardinality và lộ metadata. Nếu cần điều tra security, lưu chi tiết được phân quyền trong SLS/ActionTrail/OS auth logs theo chính sách retention.

### 18.3. Ghi lại dấu vết thay đổi để giảm thời gian phục hồi

Mỗi sự cố sau khi khắc phục nên cập nhật:

- Root cause/trigger và giả thuyết đã loại.
- Layer bị lỗi: route, EIP, NAT, SG, NACL, OS firewall, listener, auth hoặc resource saturation.
- Source network bị ảnh hưởng, khoảng thời gian, số lượng ECS/users và mức ảnh hưởng service.
- Snapshot trước/sau policy, change approver, bằng chứng TCP/auth/app health đạt.
- Phòng ngừa: IaC guardrails, SG CIDR drift checks, sshd configuration validation trong CI, alert EIP/cert/SG drift, synthetic probes.
- Bài học để **không tái lặp**: tránh hardcode public IP khi phụ thuộc EIP/NAT, chính sách quản trị qua private path, port/OS service ở trong service catalog.

## 19. Bài thực hành có kiểm chứng

Chỉ thực hiện trên **ECS/VPC/vSwitch/Security Group thử nghiệm** và địa chỉ được tổ chức cho phép. Không quét Internet, không thay luật production, không tắt firewall chung. Nếu tạo NAT/EIP/ALB hoặc ECS bổ sung sẽ có **chi phí**; xóa resource lab theo chính sách sau khi hoàn thành.

### Bài A — Security Group source IP thay đổi

1. Tạo Linux ECS test có SSH key auth, chọn nguồn truy cập kiểm thử `A` và `B` (hai subnet/VPN khác nhau).
2. Cho phép inbound TCP/22 **chỉ từ A**, xác minh SSH từ A thành công và B timeout/denied theo SG.
3. Chạy ECS Security Group Rule Diagnosis với **B** làm source; ghi rule/priority và nhận định.
4. Thêm allow **riêng cho B** trong SG test; thử TCP/SSH từ B và ghi kết quả.
5. Gỡ rule thử nếu không cần; bảo đảm không có allow `0.0.0.0/0` cho quản trị.

**Đầu ra:** bảng source → port → effective policy → TCP result trước/sau.

### Bài B — Network ACL stateless return traffic

1. Dựng hai ECS test ở **hai vSwitch khác nhau** cùng VPC hoặc topology được hỗ trợ.
2. Gắn NACL test ở vSwitch đích, cho inbound TCP/22 từ source CIDR có kiểm soát.
3. Cố ý **thiếu outbound allow** tới client ephemeral ports trong NACL test; ghi timeout hoặc sự khác biệt do rule hiện hành.
4. Đối chiếu NIS Reachability Analyzer/Network Connectivity Diagnostics và các ACL priorities.
5. Thêm outbound allow đúng CIDR + ephemeral range; xác minh TCP handshake và SSH key auth.
6. Khôi phục chính sách ACL ban đầu và ghi kết luận về stateful SG vs stateless NACL.

**Đầu ra:** chứng minh vì sao có allow inbound nhưng vẫn timeout, không mở tất cả egress production.

### Bài C — Linux `sshd` và localhost binding

1. Dùng ECS Linux test, ghi `ss -lntp`, `systemctl status sshd` và `sshd -t`.
2. Trong một **VM test có VNC sẵn**, sửa `sshd` lắng nghe port khác, ví dụ 2222, sau khi backup; xác minh cú pháp trước khi reload.
3. Cập nhật SG/firewall chỉ cho đúng port và nguồn, xác minh client SSH có `-p 2222`.
4. So với kết quả khi client vẫn dùng 22, phân biệt refused/timeout theo firewall.
5. Khôi phục port theo runbook và kiểm tra cả SSH lẫn app health.

**Đầu ra:** bản ghi lệnh kiểm tra, port listener thực, policy và phục hồi thành công. **Không sửa sshd production để làm bài lab**.

### Bài D — Windows RDP và Windows Firewall

1. Tạo Windows Server ECS test có VNC access và snapshot, cho phép RDP từ đúng bastion.
2. Từ client Windows, thử `Test-NetConnection` tới TCP/3389, ghi kết quả.
3. Dùng VNC đọc `TermService` status, `Get-NetTCPConnection`, Registry PortNumber và firewall profiles.
4. Trong lab, mô phỏng một **firewall inbound rule chặn RDP** từ bastion hoặc chọn port cấu hình sai; đo sự thay đổi.
5. Sửa đúng policy/source/port theo approval, test đăng nhập RDP hợp lệ; không disable Windows Firewall toàn cục.
6. Gỡ test rule, lưu bằng chứng không lộ account password.

**Đầu ra:** phân loại thành công lỗi network/firewall/port và lỗi authentication riêng.

### Bài E — Private ECS, SNAT và DNAT

1. Dựng ECS chỉ có private IP trong VPC test, không gắn public EIP.
2. Nếu tổ chức có NAT Gateway test, tạo **SNAT outbound** để ECS gọi Internet API test; xác minh `curl` outbound.
3. Từ laptop bên ngoài, thử truy cập **private IP** và giải thích tại sao không thể định tuyến qua Internet.
4. Dùng **Workbench/Session Manager/VPN/bastion** để quản trị thay vì mở SSH public.
5. Trên mô hình test được phép, mô tả hoặc cấu hình **DNAT** giới hạn nguồn/port, phân biệt public port vs private destination port.
6. Kiểm tra billing và xóa EIP/NAT resources test theo plan.

**Đầu ra:** sơ đồ inbound/outbound và bằng chứng SNAT **không tạo inbound mapping**.

### Bài F — ALB tới ECS Spring Boot

1. Deploy một ứng dụng Spring Boot demo với `/actuator/health`, dùng ALB/test listener và private ECS backend.
2. Để app bind `127.0.0.1:8080` trong lab; local curl thành công nhưng ALB health có thể thất bại.
3. Ghi `ss -lntp`, health check config, ECS SG/host firewall và kết quả từ bastion.
4. Chỉnh `server.address`/proxy design cho phép ALB đến backend đúng interface với access control hẹp.
5. Chạy lại health test, đo HTTP response và tracing; không mở 8080 Internet.
6. Ghi sự khác biệt giữa 502/503 do backend health và 401/403 do application auth.

**Đầu ra:** nguyên nhân rõ ràng và thay đổi tối thiểu đã kiểm chứng.

### Bài G — Game day: không truy cập được một ECS sau thay đổi

1. Tạo case giả lập: VPN source CIDR đổi, SG cũ, `sshd` đang hoạt động; nhóm vận hành **không biết trước root cause**.
2. Cho một người nhận incident và thực hiện runbook 15 phút, bắt đầu bằng status/IP/port và TCP test.
3. Yêu cầu dùng ECS Diagnostics/NIS, VNC và logs để xác định lớp lỗi; không cho phép blanket allow.
4. Thực hiện một thay đổi có approval, test từ đúng nguồn và rollback nếu không đạt.
5. Viết incident timeline, phân biệt **MTTD/MTTA/MTTR**, ghi owner và action item ngăn cấu hình CIDR drift.
6. Kiểm tra không có unintended open ports và dọn tài nguyên lab.

**Đầu ra:** postmortem không đổ lỗi, có bằng chứng trước/sau và tiêu chí nghiệm thu.

### Checklist nghiệm thu

- [ ] Xác định đúng instance/region/ENI, IP, source, target port và lỗi thực tế.
- [ ] Phân biệt được **timeout/refused/permission denied/DNS/TLS/HTTP** trước khi thay đổi.
- [ ] Có TCP test từ client thật và ít nhất một vantage point khác khi khả thi.
- [ ] Biết private vs public IP, EIP trực tiếp, SNAT outbound, DNAT inbound, VPN/bastion.
- [ ] Kiểm tra route **cả hai chiều** và NACL ở vSwitch liên quan.
- [ ] Security Group rules đúng inbound source/destination port, priority và SG associations; không mở quản trị `0.0.0.0/0`.
- [ ] Hiểu SG stateful và NACL stateless, xử lý đúng ephemeral return ports.
- [ ] Đã kiểm tra Linux sshd/sshd_config/OS firewall/listener hoặc Windows TermService/RDP port/Firewall.
- [ ] Dùng VNC/Cloud Assistant đúng giới hạn, không coi NIS reachable là xác thực SSH thành công.
- [ ] Truy cập app qua ALB phân biệt frontend 443, backend 8080, localhost bind và health checks.
- [ ] Thay đổi có backup/approval/rollback, lưu evidence và không làm suy yếu IAM/SSH/RDP.
- [ ] Có telemetry/alert và runbook cập nhật; resources thử nghiệm được dọn an toàn.

## 20. Câu hỏi tự kiểm tra

1. Một ECS Running nhưng không SSH được. Vì sao trạng thái Running chưa chứng minh TCP/22 reachable?
2. `Connection timed out` và `Connection refused` khác nhau ra sao? Có thể xác định nguyên nhân chắc chắn chỉ từ hai chuỗi lỗi đó không?
3. Vì sao ping fail không chứng minh SSH fail và ping success không chứng minh SSH hoạt động?
4. Khi laptop vào VPN, nguồn IP SG nhìn thấy luôn là public IP ở nhà hay không?
5. Private ECS trong VPC không có EIP, chỉ có NAT SNAT outbound. Vì sao laptop ngoài Internet không SSH vào private IP?
6. EIP gắn trực tiếp ECS khác EIP gắn NAT Gateway dùng DNAT như thế nào?
7. Tại sao không nên mặc định thêm route `0.0.0.0/0` trong mọi VPC chỉ để sửa SSH?
8. Security Group stateful cho phép return traffic như thế nào? Còn Network ACL?
9. Vì sao NACL inbound allow TCP/22 nhưng outbound chỉ allow destination TCP/22 có thể khiến SSH timeout?
10. Rule nào được áp khi network ACL có deny ưu tiên 1 và allow ưu tiên 10 cùng match một flow?
11. Hai ECS trong cùng vSwitch giao tiếp được, có chứng minh NACL policy giữa hai vSwitch đã đúng không?
12. SSH từ bastion trong VPC thành công, từ VPN timeout: nên kiểm tra source CIDR/route hay restart sshd trước?
13. Một Linux ECS có `sshd` chỉ nghe `127.0.0.1:22`. Vì sao `ssh localhost` OK nhưng SSH từ ngoài không được?
14. Vì sao `sshd -t` phải chạy trước khi reload dịch vụ sau chỉnh `sshd_config`?
15. Khi client nhận `Permission denied (publickey)`, có nên mở SG TCP/22 cho toàn Internet không?
16. Windows ECS có `TermService` Running nhưng TCP/3389 không có listener. Cần kiểm tra Registry field gì?
17. VNC vào được nhưng RDP timeout: việc này chứng minh được và **không** chứng minh được điều gì?
18. Cloud Assistant có thể chạy khi SSH hỏng trong điều kiện nào? Khi nào agent cũng sẽ fail?
19. NIS Reachability Analyzer cho kết quả reachable. Vì sao vẫn phải kiểm tra OS listener và TCP thực?
20. App Spring Boot trả HTTP 200 qua localhost nhưng ALB health check timeout. Những lớp nào cần so sánh?
21. Vì sao không mở backend port 8080 public chỉ để chữa ALB backend unhealthy?
22. Những rủi ro của lệnh `kubectl`/`systemctl restart`/`netsh reset` hoặc tắt firewall bừa bãi trong production là gì?
23. Khi root filesystem 100% full, tại sao SSH/PAM có thể bị treo dù Security Group không thay đổi?
24. Runbook xử lý SSH outage cần ghi những bằng chứng nào để sau sự cố phân biệt thay đổi SG và thay đổi DNS?
25. Khi nghi có rule SSH bị kẻ lạ mở, vì sao phải kích hoạt security incident thay vì chỉ xóa rule rồi bỏ qua?

## 21. Tài liệu tham khảo

Các hướng dẫn chính thức nên được kiểm tra lại theo **region, VPC topology, OS và phiên bản dịch vụ**, đặc biệt khi thực hiện thao tác có nguy cơ khóa đường quản trị:

1. [Alibaba Cloud ECS — Troubleshoot SSH Connection Failures](https://www.alibabacloud.com/help/en/ecs/troubleshooting-guidelines-when-you-cannot-remotely-log-on-to-a-linux-instance-through-ssh) — đường xử lý Linux SSH, Workbench/VNC và nguyên nhân thường gặp.
2. [Alibaba Cloud ECS — Linux SSH via Workbench](https://www.alibabacloud.com/help/en/ecs/ssh-connection-issues-to-linux-instances-through-workbench) — timeout, connection refused và account authentication.
3. [Alibaba Cloud ECS — Windows Remote Connection Troubleshooting](https://www.alibabacloud.com/help/en/ecs/solution-to-failure-in-remote-connection-to-windows-instance) — RDP, VNC và Cloud Assistant.
4. [Alibaba Cloud ECS — Default Windows RDP Port Changes](https://www.alibabacloud.com/help/en/ecs/why-can-t-i-log-on-to-a-windows-instance-using) — registry PortNumber và kết nối qua port thực.
5. [Alibaba Cloud ECS — Connection Methods](https://www.alibabacloud.com/help/en/ecs/user-guide/connect-to-instance) — SSH/RDP, Workbench, Session Manager, VNC.
6. [Alibaba Cloud ECS — Connect by VNC](https://www.alibabacloud.com/help/en/ecs/user-guide/log-on-to-an-instance-by-using-vnc) — truy cập console khi guest network hỏng.
7. [Alibaba Cloud ECS — Cloud Assistant Remote Commands](https://www.alibabacloud.com/help/en/ecs/user-guide/send-remote-commands) — lệnh chẩn đoán không cần SSH/RDP.
8. [Alibaba Cloud ECS — Cloud Assistant Agent Status](https://www.alibabacloud.com/help/en/ecs/user-guide/check-the-status-of-cloud-assistant-and-handle-exceptions) — lỗi agent, heartbeat và quyền.
9. [Alibaba Cloud ECS — Security Group Rules](https://www.alibabacloud.com/help/en/ecs/user-guide/security-group-rules) — stateful SG, inbound/outbound, priority và associations.
10. [Alibaba Cloud ECS — Check Security Group Rules](https://www.alibabacloud.com/help/en/ecs/user-guide/safety-set-of-rules-to-detect) — Security Group Rule Diagnosis và port check.
11. [Alibaba Cloud ECS — Troubleshoot Pingable Instance but Port Blocked](https://www.alibabacloud.com/help/en/ecs/troubleshoot-the-issue-that-an-instance-can-be-pinged-but-the-required-port-cannot) — host listener và filters.
12. [Alibaba Cloud ECS — Manage Linux System Firewall](https://www.alibabacloud.com/help/en/ecs/user-guide/enable-or-disable-the-system-firewall-in-a-linux-instance) — firewalld/ufw và SG.
13. [Alibaba Cloud VPC — Access Control](https://www.alibabacloud.com/help/en/vpc/access-control) — phân biệt SG vs network ACL.
14. [Alibaba Cloud VPC — Network ACL Overview](https://www.alibabacloud.com/help/en/vpc/network-acl-overview) — stateless, priority, ephemeral return ports.
15. [Alibaba Cloud VPC — Frequently Asked Questions](https://www.alibabacloud.com/help/en/vpc/frequently-asked-questions) — IPv4 Gateway, EIP, SG/ACL và VPC route.
16. [Alibaba Cloud NAT Gateway — FAQ](https://www.alibabacloud.com/help/en/nat-gateway/support/nat-gateway-faq) — direct ECS EIP, SNAT và DNAT.
17. [Alibaba Cloud ECS — Network Connectivity Diagnostics](https://www.alibabacloud.com/help/en/ecs/user-guide/diagnose-network-connectivity) — phân tích route/SG/NACL, không thay data-plane tests.
18. [Alibaba Cloud ECS — Diagnostic Items for Network Connectivity](https://www.alibabacloud.com/help/en/ecs/user-guide/diagnostic-items-of-ecs-network-connectivity-diagnostics) — chi tiết đường đi và chính sách.
19. [Alibaba Cloud NIS — Reachability Analyzer](https://www.alibabacloud.com/help/en/nis/work-with-reachability-analyzer) — phân tích hop-by-hop và return-path caveat.
20. [Alibaba Cloud ECS — Remote Connection FAQ](https://www.alibabacloud.com/help/en/ecs/instance-connection-faq) — OS resource pressure và network/SSH failures.
21. [Alibaba Cloud ECS — Troubleshoot Port Inaccessibility](https://www.alibabacloud.com/help/en/ecs/troubleshoot-the-issue-that-an-instance-can-be-pinged-but-the-required-port-cannot) — timeout vs refused.
22. [Alibaba Cloud ECS — Windows Network Service Issues](https://www.alibabacloud.com/help/en/ecs/support/network-related-services-are-not-running-properly) — TCP stack, services, firewall và driver.
23. [Alibaba Cloud ECS — Resolve SSHD Configuration Errors](https://www.alibabacloud.com/help/en/ecs/sshd-configuration-error-cannot-connect-remotely-ecs-how-should-solve) — `sshd -t` và sửa cấu hình qua VNC.

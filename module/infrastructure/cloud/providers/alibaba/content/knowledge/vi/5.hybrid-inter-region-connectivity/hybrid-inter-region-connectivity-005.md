# VPN site-to-site với trung tâm dữ liệu

## 1. Bài toán kết nối trung tâm dữ liệu với Alibaba Cloud

Một doanh nghiệp thường triển khai ứng dụng mới trên cloud nhưng vẫn giữ một phần hệ thống tại trung tâm dữ liệu (data center/IDC): ERP, hệ thống kế toán, dịch vụ danh tính, cơ sở dữ liệu cũ hoặc máy chủ chỉ được phép hoạt động trong mạng nội bộ. Backend trên Alibaba Cloud cần truy cập các dịch vụ này qua địa chỉ mạng riêng, trong khi quản trị viên IDC cũng có thể cần kết nối đến tài nguyên nằm trong **Virtual Private Cloud (VPC)**.

**Site-to-site VPN** thiết lập một đường hầm mã hóa giữa thiết bị mạng ở IDC và đầu cuối VPN trong Alibaba Cloud để hai mạng trao đổi lưu lượng theo các tuyến được cho phép. Đối với bài toán phổ biến này, Alibaba Cloud hỗ trợ **IPsec-VPN**, vận hành qua Internet hoặc đường truyền đáp ứng điều kiện dịch vụ. Kết nối VPN được bảo vệ bằng cơ chế IPsec/IKE, nhưng vẫn phụ thuộc chất lượng tuyến mạng bên dưới, cấu hình route, firewall và chính sách truy cập tài nguyên.

Trong module **CLOUD_PROVIDERS_ALIBABA**, người học tìm hiểu cách xây dựng và vận hành ứng dụng trên Alibaba Cloud, từ tài khoản, phân quyền, VPC, ECS, OSS, cơ sở dữ liệu đến container, serverless và tích hợp sự kiện; đồng thời thực hành bảo mật, khả năng mở rộng, giám sát và kiểm soát chi phí. Bài thuộc chương **Kết nối lai và liên vùng** này tập trung vào **VPN site-to-site với trung tâm dữ liệu**, tức đường kết nối giữa mạng IDC và VPC, có mở rộng đến mô hình nhiều VPC khi thật sự cần.

Sau bài học, người học có thể:

- Giải thích các thành phần **VPN Gateway, Customer Gateway, IPsec-VPN connection, tunnel, Transit Router, route table** và vai trò từng thành phần.
- Chọn giữa **IPsec-VPN gắn VPN Gateway** và **IPsec-VPN gắn Enterprise Transit Router** theo số VPC, tuyến và mức độ sẵn sàng.
- Thiết kế địa chỉ không chồng lấn, định tuyến đi và về, firewall, IKE/IPsec và phân đoạn quyền truy cập.
- Triển khai logic kết nối hai tunnel, giám sát trạng thái, kiểm thử failover và rollback.
- Phân tích lỗi khi IKE/Phase 2 thất bại hoặc tunnel đã lên nhưng dịch vụ ứng dụng vẫn không thể kết nối.

## 2. Hiểu đúng site-to-site VPN trong kiến trúc hybrid cloud

### 2.1. VPN không phải một mạng tự động thông suốt

VPN site-to-site kết nối **hai miền mạng được quản trị riêng**. Đầu IDC thường là router/firewall hoặc thiết bị **customer premises equipment (CPE)** có IPsec; phía cloud là dịch vụ Alibaba Cloud; hai bên phải thống nhất các tham số bảo mật và biết định tuyến tới mạng của nhau.

Ví dụ:

| Phạm vi | Địa chỉ minh họa | Tác dụng |
|---|---|---|
Mạng ứng dụng trong VPC Alibaba Cloud | `10.42.0.0/16` | ECS/API trên cloud |
vSwitch ứng dụng zone A | `10.42.1.0/24` | ECS A |
vSwitch ứng dụng zone B | `10.42.2.0/24` | ECS B |
Mạng máy chủ IDC | `172.20.0.0/16` | ERP, DNS nội bộ, hệ thống kế toán |
IP công khai đầu IDC | `198.51.100.10` | Đầu IPsec của CPE |
Các IP công khai đầu cloud | Alibaba Cloud cấp khi tạo kết nối | Hai đầu tunnel theo cấu hình dịch vụ |

**Lưu ý:** `198.51.100.0/24` là dải IP dùng làm tài liệu; không thể dùng như IP Internet thực tế. Đây là ví dụ thiết kế, không phải thông số có thể áp dụng trực tiếp.

Trong ví dụ, ECS `10.42.1.10` cần gọi ERP `172.20.10.20:443`. Kết nối chỉ thành công khi đồng thời thỏa:

1. Tunnel IPsec đã thương lượng thành công.
2. VPC và gateway biết **đường đi tới `172.20.0.0/16`**.
3. IDC biết **đường về `10.42.0.0/16`**.
4. Security group, firewall IDC, NACL và host firewall cho phép TCP/443 đúng nguồn đích.
5. Dịch vụ ERP lắng nghe trên IP/port thực sự, TLS/chứng chỉ/xác thực ứng dụng phù hợp.

Tunnel trạng thái “Up” chỉ chứng minh một phần điều kiện, không chứng minh ngay rằng luồng nghiệp vụ đã hoạt động.

### 2.2. VPN site-to-site khác các phương án kết nối khác

| Công nghệ | Kết nối điển hình | Điểm mạnh | Giới hạn/đánh đổi |
|---|---|---|---|
**IPsec site-to-site VPN** | IDC ↔ VPC/Transit Router | Triển khai qua đường mạng khả dụng, mã hóa lưu lượng, phù hợp kết nối hybrid và dự phòng | Độ trễ/băng thông phụ thuộc đường Internet/ISP, IKE/route cần quản trị |
**Express Connect** | IDC ↔ cloud qua kết nối chuyên dụng | Phù hợp nhu cầu băng thông, độ ổn định và kiến trúc chuyên biệt | Chi phí, thời gian cấp tuyến và hạ tầng đối tác |
**IPsec-VPN làm dự phòng cho Express Connect** | Đường chính chuyên dụng, đường phụ IPsec | Tăng tính liên tục khi thiết kế failover đúng | Cần phối hợp route priority, BGP, bất đối xứng và kiểm thử |
**SSL-VPN / kết nối người dùng từ xa** | Laptop/nhân viên ↔ VPC | Truy cập từ endpoint của cá nhân | Không thay thế mặc định cho kết nối mạng IDC ↔ VPC |
**VPC Peering / CEN** | VPC ↔ VPC hoặc mạng gắn vào transit router | Kết nối nội bộ giữa các VPC/vùng theo mô hình hỗ trợ | Không tự tạo tunnel IPsec tới thiết bị IDC khi chưa có attachment phù hợp |

Mã hóa IPsec bảo vệ lưu lượng trên đường truyền, nhưng **không biến Internet thành leased line** và không thay thế TLS, xác thực ứng dụng, kiểm toán hoặc chính sách dữ liệu.

## 3. Các thành phần của Alibaba Cloud IPsec-VPN

| Thành phần | Vai trò | Lưu ý thiết kế |
|---|---|---|
**VPC** | Mạng logic chứa ECS, dịch vụ và các vSwitch | Xác định CIDR, zone, route table và security group |
**VPN Gateway** | Đầu cuối dịch vụ IPsec-VPN khi chọn chế độ gắn VPN Gateway | Thường phù hợp kết nối **một VPC** với IDC |
**Customer Gateway** | Đối tượng logic đại diện router/firewall IDC | Lưu IP thiết bị đầu xa, ASN khi dùng BGP; không phải máy cloud do Alibaba Cloud vận hành |
**IPsec-VPN connection** | Liên kết khai báo giữa đầu cloud và CPE | Quản lý tunnel, IKE/IPsec, PSK, CIDR selector và định tuyến |
**Tunnel** | Một đường hầm bảo vệ lưu lượng, có trạng thái Phase 1/Phase 2 | Cần cấu hình đầy đủ **cả hai** tunnel để có dự phòng |
**Enterprise Transit Router (TR)** | Nút định tuyến trung tâm trong Cloud Enterprise Network (CEN) | Phù hợp kết nối IDC với **nhiều VPC**, nhiều vùng hoặc thiết kế hub |
**RAM / ActionTrail / CloudMonitor** | Phân quyền quản trị, ghi vết thay đổi, giám sát kết nối | Không làm thay vai trò firewall/route dữ liệu |
**Thiết bị IDC (CPE)** | Peer IPsec, nơi thực thi route và firewall tại chỗ | Cần hỗ trợ IKE/IPsec và phương thức BGP/ECMP nếu thiết kế yêu cầu |

**Chú ý cách gọi:** “Customer Gateway” trong console là **đối tượng khai báo đầu thiết bị IDC**; thao tác tạo đối tượng này trên Alibaba Cloud không tự cấu hình router/firewall vật lý ở IDC. Người vận hành phải thiết lập hai bên.

## 4. Chọn chế độ: VPN Gateway hay Transit Router?

Alibaba Cloud cung cấp hai hướng chính để gắn một IPsec connection:

### 4.1. IPsec-VPN gắn VPN Gateway

Đường đi khái niệm:

```mermaid
flowchart LR
    LAN["Mạng IDC<br/>172.20.0.0/16"]
    CPE["Router / Firewall IDC"]
    T1["Tunnel primary"]
    T2["Tunnel backup"]
    VGW["Alibaba Cloud VPN Gateway"]
    VPC["VPC 10.42.0.0/16"]
    APP["ECS / API / RDS"]
    LAN --> CPE
    CPE --> T1 --> VGW
    CPE --> T2 --> VGW
    VGW --> VPC --> APP
```

Trong chế độ **dual tunnel** của VPN Gateway, Alibaba Cloud mô tả hai đường hầm **primary và backup**: primary mang lưu lượng, backup nhận lưu lượng khi primary lỗi. Với vùng có nhiều zone, hai tunnel có thể đặt trên hai zone khác nhau; một region chỉ có một zone vẫn có thể dự phòng đường tunnel nhưng không có dự phòng cấp zone. Phải cấu hình cả hai đầu IPsec trên CPE để khai thác điều này.

Khi tạo VPN Gateway dual-tunnel, cấu hình hai vSwitch theo khả năng hỗ trợ và zone. Dịch vụ sử dụng ENI liên quan trong các vSwitch; vị trí vSwitch đã chọn có thể không đổi được sau khi tạo. Kiểm tra CIDR còn đủ địa chỉ và điều kiện của vùng trước khi triển khai.

### 4.2. IPsec-VPN gắn Enterprise Transit Router

```mermaid
flowchart LR
    IDC["IDC: 172.20.0.0/16"]
    CPE["CPE tại IDC"]
    T1["Tunnel A"]
    T2["Tunnel B"]
    TR["Enterprise Transit Router"]
    VA["VPC ứng dụng"]
    VB["VPC dữ liệu"]
    VC["VPC chia sẻ"]
    IDC --> CPE
    CPE --> T1 --> TR
    CPE --> T2 --> TR
    TR --> VA
    TR --> VB
    TR --> VC
```

Trong chế độ này, **IPsec-VPN connection gắn trực tiếp vào Transit Router**; không cần tạo VPN Gateway riêng cho kết nối đó. Dual tunnel thường vận hành theo mô hình **active-active ECMP**, nghĩa là hai tunnel có thể cùng mang lưu lượng. Khả năng dùng ECMP thực tế còn phụ thuộc cấu hình định tuyến CPE, traffic hashing, tính tương thích và phiên bản dịch vụ.

| Tiêu chí | Gắn VPN Gateway | Gắn Transit Router |
|---|---|---|
Phạm vi phổ biến | IDC ↔ một VPC | IDC ↔ nhiều VPC và kết nối hub |
Cần tạo VPN Gateway | Có | Không, tạo IPsec-VPN connection gắn TR |
Chế độ dual tunnel | Primary/backup | Active-active ECMP |
Quản lý tuyến | VPC route table, VPN Gateway route table, CPE | TR route table/attachment, route trên IPsec connection, CPE |
Mức phức tạp | Thấp hơn nếu chỉ một VPC | Cao hơn vì thêm attachment, route association và propagation |
Phù hợp | Một ứng dụng hybrid tương đối độc lập | Nhiều team/workload, nhiều VPC/region, quản trị mạng tập trung |

Các đặc tính như băng thông tối đa, zone được hỗ trợ, route propagation, phí và quota phụ thuộc **region, loại gói và thời điểm triển khai**. Không suy ra “Transit Router luôn tốt hơn” khi nhu cầu chỉ có một VPC.

## 5. Thiết kế địa chỉ trước khi tạo tunnel

**Tránh CIDR chồng lấn** là một trong những bước quan trọng nhất. Nếu cả IDC và VPC dùng `10.0.0.0/16`, router có thể coi đích là mạng cục bộ, không gửi vào tunnel; hoặc định tuyến bị mơ hồ. Chuyển tiếp bằng NAT trong VPN để xử lý overlap có thể thực hiện ở một số kiến trúc nhưng tăng phức tạp và phải được thiết kế/kiểm chứng riêng.

Ví dụ địa chỉ không chồng lấn:

```text
IDC
  LAN servers:      172.20.0.0/16
  ERP service:      172.20.10.20:443
  Device public IP: 198.51.100.10        (chỉ minh họa)

Alibaba Cloud Region X
  VPC:              10.42.0.0/16
  app vSwitch A:    10.42.1.0/24
  app vSwitch B:    10.42.2.0/24
  ECS API A:        10.42.1.10
  ECS API B:        10.42.2.10
```

Trước triển khai, lập một bảng kiểm kê với:

- CIDR tất cả VPC, subnet IDC, site chi nhánh và mạng có thể kết nối trong tương lai.
- IP public của thiết bị CPE và khả năng hỗ trợ **public/private IPsec** theo loại attachment.
- ASN BGP, IP tunnel BGP, địa chỉ DNS nội bộ, đặc điểm NAT nếu có.
- Luồng ứng dụng cần mở: source, destination, TCP/UDP port, chiều kết nối, mức độ nhạy cảm.
- Đầu mối vận hành hai phía, change window, quyền sửa router/firewall và phương án rollback.

**Ràng buộc địa chỉ đặc biệt:** hệ thống Alibaba Cloud có các dải địa chỉ dự trữ/không được phép làm route trong một số chế độ, ví dụ giới hạn với `100.64.0.0/10` trong tài liệu IPsec/VPN Gateway. Kiểm tra giới hạn theo từng chế độ định tuyến; đừng đưa mặc định route `0.0.0.0/0` vào một IPsec-VPN connection gắn TR khi sản phẩm không hỗ trợ cấu hình đó.

## 6. Luồng thiết lập IPsec: IKE Phase 1 và Phase 2

IPsec sử dụng cơ chế IKE để thương lượng kênh bảo mật và các **Security Association (SA)**. Có thể hiểu hai giai đoạn:

1. **IKE Phase 1:** hai peer nhận diện và xác thực nhau (ví dụ bằng pre-shared key/PSK), thống nhất phiên bản IKE, thuật toán bảo mật, nhóm trao đổi khóa và tham số phiên.
2. **IPsec Phase 2:** thương lượng cơ chế bảo vệ dữ liệu đi trong tunnel, traffic selectors, thuật toán encryption/integrity, PFS và lifetime. Khi Phase 2 thành công, gói IP phù hợp có thể được mã hóa/giải mã và chuyển tiếp.

```mermaid
sequenceDiagram
    autonumber
    participant CPE as Router / firewall IDC
    participant VPN as Alibaba Cloud VPN endpoint
    participant SRC as Server IDC
    participant DEST as ECS cloud
    CPE->>VPN: IKE Phase 1: nhận diện, xác thực, đề xuất thuật toán
    VPN-->>CPE: IKE SA được thiết lập
    CPE->>VPN: IPsec Phase 2: traffic selectors, ESP, PFS, lifetime
    VPN-->>CPE: IPsec SA thành công
    SRC->>CPE: Gói đến 10.42.1.10
    CPE->>VPN: Gói được mã hóa và truyền qua tunnel
    VPN->>DEST: Giải mã, route và áp chính sách truy cập
    DEST-->>SRC: Phản hồi theo đường về hợp lệ
```

### 6.1. Danh sách thông số hai đầu phải thống nhất

| Nhóm | Trường | Mục đích |
|---|---|---|
IKE | IKEv1/IKEv2 | Phiên bản đàm phán; ưu tiên IKEv2 nếu cả hai bên hỗ trợ và phù hợp yêu cầu |
IKE | Encryption, integrity/authentication, DH group | Cơ chế bảo vệ và trao đổi khóa |
IKE | PSK hoặc phương thức xác thực được hỗ trợ | Bảo vệ danh tính hai peer; tuyệt đối không ghi PSK vào repository hoặc ticket công khai |
IKE | Local ID, Remote ID | Định danh peer; nếu không khớp có thể lỗi dù IP đúng |
IKE | SA lifetime, rekey, DPD | Quản lý thời hạn khóa và nhận biết peer không còn sống |
IPsec | ESP encryption/integrity, PFS group | Bảo vệ gói dữ liệu, tính bí mật và toàn vẹn |
IPsec | Traffic selectors / local và remote CIDR | Xác định lưu lượng thuộc tunnel theo cách định tuyến đã chọn |
IPsec | SA lifetime | Thời điểm phải thương lượng lại khóa cho dữ liệu |
Network | Public peer IP, NAT-T, UDP 500/4500 | Cho phép đàm phán xuyên qua firewall/NAT |
Routing | Static route hoặc BGP | Quyết định gói vào/ra tunnel nào |

Khi có NAT trên đường đến peer, **NAT Traversal (NAT-T)** có thể dùng UDP/4500; IKE thường dùng UDP/500. Nếu tunnel chạy ESP trực tiếp không bọc UDP, firewall phải xét IP protocol 50 theo đường đi tương ứng. Quy tắc mở cổng cần giới hạn **đúng peer IP** và chính sách của nhà mạng, không mở tùy tiện toàn bộ Internet.

Về cryptography, chọn các thuật toán hiện đại được cả hai bên hỗ trợ, kiểm tra yêu cầu bảo mật của tổ chức và tài liệu sản phẩm. Tránh đưa ví dụ yếu như MD5/DES thành cấu hình khuyến nghị. **Khả năng tương thích phải được kiểm tra bằng Phase 1/Phase 2 thực tế**, vì cùng tên thuật toán chưa chắc đã khớp group, mode, lifetime hoặc peer ID.

### 6.2. Bảng cấu hình trao đổi giữa hai nhóm

```yaml
# Ví dụ ghi nhận tham số thiết kế để hai nhóm đối chiếu.
# Đây KHÔNG phải cú pháp cấu hình trực tiếp cho Cisco, FortiGate hoặc strongSwan.
connection_name: idc-commerce-to-alibaba
cloud_binding: vpn-gateway
cloud_region: <selected-region>
vpc_cidr: 10.42.0.0/16
idc_cidr: 172.20.0.0/16
customer_gateway_ip: <IDC_PUBLIC_IP>
tunnel_count: 2
routing_mode: destination-based-static
ike_version: ikev2
ike_encryption: <SUPPORTED_STRONG_CIPHER>
ike_integrity: <SUPPORTED_INTEGRITY>
ike_dh_group: <MATCHED_DH_GROUP>
ipsec_encryption: <SUPPORTED_STRONG_CIPHER>
ipsec_integrity: <SUPPORTED_INTEGRITY>
ipsec_pfs_group: <MATCHED_PFS_GROUP>
psk_reference: <REFERENCE_TO_SECRET_MANAGER>
dpd: enabled
nat_traversal: enabled_if_required
```

Cần cấu hình **thực tế cho từng tunnel** theo các địa chỉ đầu cloud và tùy chọn mà console/API tạo ra. Không dùng lại bảng này như một file có thể tự nạp trên thiết bị mạng.

## 7. Route hai chiều: phần dễ bị bỏ sót nhất

Tạo tunnel chỉ mở kênh mã hóa. Để ECS `10.42.1.10` gọi ERP `172.20.10.20`, các bộ định tuyến phải có đường đi và đường về.

### 7.1. IPsec-VPN gắn VPN Gateway: ví dụ static destination-based

| Thiết bị/bảng route | Prefix đích | Next hop hoặc hành động | Chiều luồng |
|---|---|---|---|
VPC route table gắn vSwitch của ECS | `172.20.0.0/16` | VPN Gateway | Cloud → IDC |
VPN Gateway destination-based route table | `172.20.0.0/16` | IPsec-VPN connection | Cloud → IDC |
Thiết bị CPE IDC | `10.42.0.0/16` | Đường tunnel cloud phù hợp (primary/backup) | IDC → Cloud |
Router nội bộ IDC | `10.42.0.0/16` | CPE làm next hop | IDC LAN → Cloud |
Route nội bộ VPC | `10.42.0.0/16` | Tuyến cục bộ do VPC quản lý | Cloud trả về ECS |

Một số cấu hình cho phép **publish/propagate** route từ VPN Gateway sang bảng route VPC; nếu chưa publish, có thể phải thêm tuyến VPC thủ công. Kiểm tra cả **route table đang gắn đúng vSwitch**, nhất là khi dùng bảng route tùy chỉnh.

Nguyên tắc **đường về**: nếu ERP phản hồi từ `172.20.10.20` đến `10.42.1.10` nhưng default route của ERP đi ra Internet qua router khác, TCP sẽ không hoàn tất. Router IDC, firewall stateful và CPE phải hiểu cùng đường đi hợp lệ.

### 7.2. Static destination-based và policy-based

- **Destination-based routing:** chọn tunnel dựa trên prefix đích; phù hợp đa số hệ thống có cấu trúc route rõ ràng.
- **Policy-based routing:** xét source CIDR và destination CIDR, phù hợp nhu cầu chọn đường đặc biệt và ràng buộc của một số thiết bị.
- **BGP dynamic routing:** hai peer trao đổi prefix tự động; hữu ích khi nhiều subnet hoặc thay đổi route thường xuyên.

Theo tài liệu Alibaba Cloud, VPN Gateway có bảng **policy-based**, **destination-based** và **BGP**, với thứ tự xét route tùy kiểu bảng. Với gateway đời cũ, có thể phải nâng cấp trước khi sử dụng tính năng route-based mới. Nên chọn **một chiến lược rõ ràng** và ghi lại quy tắc ưu tiên route thay vì phối hợp tùy ý.

### 7.3. IPsec-VPN gắn Transit Router

Trong kiến trúc TR, đường đi có nhiều bước hơn:

```text
IDC server
  -> IDC router/CPE
  -> IPsec tunnel
  -> IPsec-VPN connection attachment
  -> Transit Router route table
  -> VPC attachment
  -> VPC route table / vSwitch
  -> ECS trong VPC
```

Ở chiều ngược lại, VPC phải có route tới mạng IDC qua TR, còn TR phải biết prefix IDC qua IPsec-VPN attachment. Kiểm tra route association, route learning/propagation và chính sách phân đoạn ở TR. **BGP thường được khuyến nghị** cho IPsec connection gắn TR khi cả hai đầu hỗ trợ, đặc biệt với nhiều mạng và ECMP; nếu dùng static, cần kiểm tra khả năng **ECMP trên thiết bị IDC** và cấu hình route cho hai tunnel.

Không mặc định mọi route được tự động truyền giữa các attachment. Một cấu hình route propagation sai có thể làm VPC vốn cần cô lập bỗng có đường tới mạng IDC hoặc VPC khác.

## 8. BGP qua IPsec: khi nào nên dùng?

**Border Gateway Protocol (BGP)** trao đổi tiền tố mạng giữa hai peer sau khi tunnel bảo mật hoạt động. BGP không thay thế IPsec: IPsec cung cấp kênh bảo vệ gói; BGP giúp các đầu biết nên gửi prefix nào qua kênh đó.

Ví dụ, doanh nghiệp có nhiều subnet tại IDC và ba VPC khác nhau; mỗi lần thêm subnet, static route ở nhiều nơi dễ bị quên. BGP có thể giảm công việc cập nhật thủ công, hỗ trợ phát hiện tuyến mất khả dụng và chuyển đường theo thiết kế.

Các trường cần thống nhất:

| Trường BGP | Mục đích | Ví dụ minh họa |
|---|---|---|
ASN local/peer | Định danh hệ thống tự trị cho hai bên | Alibaba ASN và IDC private ASN theo cấu hình đã chọn |
Tunnel CIDR | Dải IP liên kết logic cho BGP peer | Prefix `169.254.x.x/30` theo giới hạn sản phẩm |
BGP peer IP | Địa chỉ hai đầu BGP trên tunnel | Hai IP thuộc prefix /30 của tunnel |
Advertised prefixes | Dải mạng được cho phép quảng bá | IDC `172.20.0.0/16`, cloud `10.42.0.0/16` |
Route preference/filter | Kiểm soát luồng và tránh leak route | Chỉ nhận/quảng bá CIDR đã phê duyệt |

Một số IP `169.254.0.0/16` được dành cho IP link-local/tunnel BGP; Alibaba Cloud giới hạn những /30 có thể sử dụng. **Không cấp tùy ý `169.254.0.0/30`** hoặc sử dụng một tunnel prefix cho nhiều kết nối trước khi đối chiếu giới hạn chính thức.

Khi đã có BGP:

1. Theo dõi đồng thời **IKE/IPsec SA** và **BGP session**; tunnel Up nhưng BGP Down vẫn có thể không có route.
2. Kiểm soát prefix nhập/xuất, tránh quảng bá default route hoặc mạng nội bộ nhạy cảm ngoài phạm vi.
3. Xác minh hướng route và ECMP/active-standby bằng thử nghiệm cụ thể.
4. Không trộn static và dynamic route trên cùng IPsec connection gắn TR khi tài liệu sản phẩm khuyến cáo chỉ dùng một phương thức.

## 9. Bảo mật đường kết nối hybrid

VPN tạo một đường đi riêng giữa hai miền mạng; đường đó vẫn cần được kiểm soát theo **least privilege**. Một thiết kế không nên cho phép toàn bộ mạng IDC truy cập bất kỳ ECS, RDS hoặc cổng quản trị nào trong VPC.

### 9.1. Kiểm soát ở từng lớp

| Lớp | Kiểm soát | Ví dụ |
|---|---|---|
Thiết bị CPE tại IDC | Chỉ mở IKE/NAT-T/ESP tới peer hợp lệ, chính sách firewall | Chỉ thiết bị CPE được phép giao tiếp với IP peer cloud |
IPsec | IKEv2, PSK bảo vệ, cipher/PFS phù hợp, DPD, rekey | Hai tunnel với thông số khớp, key riêng theo chính sách |
Định tuyến | Chỉ đưa prefix cần thiết vào tunnel | Không quảng bá toàn bộ mạng văn phòng hoặc default route tùy tiện |
VPC security group | Giới hạn source CIDR IDC, protocol, port | Chỉ `172.20.10.0/24` tới ECS API TCP/8443 |
Network ACL/host firewall | Kiểm soát bổ sung khi triển khai | Chỉ cho giao thức nghiệp vụ cần thiết |
Ứng dụng | TLS, mTLS nếu phù hợp, xác thực người dùng/dịch vụ | ERP không tin request chỉ vì tới từ VPN |
Quản trị | RAM, MFA, audit thay đổi VPN/route | Phân quyền tạo connection khác phân quyền sửa routing production |
Quan sát | CloudMonitor, log IPsec, flow log, log ứng dụng | Nhận ra tunnel flapping hoặc truy cập từ prefix lạ |

Lưu ý **route và firewall là hai việc khác nhau**: có route tới ERP chỉ cho biết có đường chuyển tiếp, không đồng nghĩa ECS được quyền kết nối. Ngược lại, SG cho phép cổng 443 không giúp ích nếu return route bị thiếu.

### 9.2. Quản lý PSK và thông tin nhạy cảm

Pre-shared key phải đủ mạnh, được quản lý qua kho bí mật/kênh cấp phát được kiểm soát. Không ghi PSK thật vào file Markdown, ticket, hình chụp console, repository Terraform hoặc output CI/CD. Nếu IaC phải tạo tunnel, kiểm tra khả năng **state/plan** chứa secret và bảo vệ backend state, quyền đọc, log pipeline. Chuẩn bị quy trình đổi key theo change window; thay tham số IPsec có thể buộc renegotiation và gây gián đoạn ngắn.

Đối với vận hành đa nhóm, giữ một bảng người sở hữu CPE, peer cloud, thời hạn key, quy trình bàn giao và số liên lạc ứng cứu; không dùng một PSK dùng chung cho mọi site nếu có phương án tách phù hợp.

## 10. Thiết kế dự phòng và độ sẵn sàng

### 10.1. Dual tunnel vẫn cần kiểm thử

Đối với **VPN Gateway dual tunnel**, cấu hình **cả primary lẫn backup** trên thiết bị IDC; primary có thể truyền traffic trước, backup sẵn sàng nhận khi tunnel chính lỗi. Đối với **Transit Router dual tunnel**, hai đường có thể cùng mang lưu lượng theo **ECMP**. Không dùng mô hình active/standby trong đầu để cấu hình TR active-active hoặc ngược lại.

```mermaid
flowchart TB
    CPE["CPE tại IDC"]
    T1["Tunnel 1"]
    T2["Tunnel 2"]
    GW["Cloud endpoint"]
    VPC["Workload VPC"]
    CPE --> T1 --> GW
    CPE --> T2 --> GW
    GW --> VPC
    NOTE["VPN Gateway: primary/backup<br/>TR: active/active ECMP"]
    GW -.-> NOTE
```

Các điểm lỗi vẫn có thể tồn tại:

- Chỉ có **một CPE** ở IDC hoặc một thiết bị firewall trung tâm, dù cloud có hai tunnel.
- Cả hai tunnel dùng cùng đường Internet/ISP hoặc chung điểm lỗi vật lý tại IDC.
- Chỉ có một zone hoặc một đường backend/database/ERP.
- Route và ACL chỉ hoạt động theo một chiều khi failover.
- Thời gian DPD, hội tụ BGP và cache kết nối làm thời gian phục hồi dài hơn kỳ vọng.

Mục tiêu kinh doanh như **RTO ≤ 15 phút** hay **RPO ≤ 5 phút** chỉ là **giả định ví dụ**, không được suy ra từ việc có hai tunnel. VPN giúp khôi phục đường mạng; **RPO liên quan đến dữ liệu và replication**, phải thiết kế riêng.

### 10.2. Kịch bản test failover

1. Kiểm tra cả hai tunnel thương lượng **Phase 2 thành công** và đường ứng dụng đang hoạt động.
2. Thu thập baseline: ping/TCP connect, p95 latency, packet loss, throughput, BGP session và metric tunnel.
3. Trong lab hoặc change window được phê duyệt, mô phỏng lỗi tunnel chính/đường truyền theo phương thức phù hợp và có kế hoạch khôi phục.
4. Quan sát route chuyển sang tunnel còn lại, thời gian khôi phục, kết nối mới và kết nối đang mở.
5. Khôi phục đường chính, theo dõi failback, packet loss, kết nối ứng dụng và cảnh báo.
6. Ghi lại kết quả, đối chiếu SLO/điều kiện ứng cứu; nếu failover không đạt, kiểm tra cấu hình CPE và route ưu tiên.

Không mặc định việc tắt một tunnel trên console là mô phỏng đầy đủ đứt tuyến ISP hoặc mất thiết bị IDC; cần kiểm thử thêm kịch bản mất một đầu mạng khi yêu cầu kinh doanh cao.

## 11. Quy trình triển khai site-to-site VPN theo thứ tự phụ thuộc

### Bước 1 — Thu thập yêu cầu và điều kiện

Xác định region, VPC, CIDR, nhu cầu thông lượng, loại traffic, độ trễ, mức độ nhạy cảm, thời gian phục hồi và nguồn ngân sách. Kiểm tra region/tính năng, quota IPsec, băng thông, ASN/BGP, tính tương thích thiết bị CPE và giới hạn kết nối xuyên khu vực/quốc gia trước khi lựa chọn địa điểm.

### Bước 2 — Chọn VPN Gateway hoặc TR

Nếu chỉ kết nối một VPC đến IDC và chưa cần ECMP, VPN Gateway dual tunnel có thể là lựa chọn đơn giản. Nếu nhiều VPC hoặc nhiều vùng cần kết nối qua CEN, thiết kế TR attachment, route table và BGP theo yêu cầu. Ghi lại lý do chọn, phí dự kiến và điểm lỗi đơn lẻ.

### Bước 3 — Tạo nguồn mạng và Customer Gateway

Chuẩn bị VPC/vSwitch/security group, rồi tạo **Customer Gateway** đại diện địa chỉ IP peer IDC trong đúng region. Với BGP, cấu hình ASN IDC theo yêu cầu. Lưu thông tin đối chiếu với thiết bị CPE; không coi việc tạo Customer Gateway đã sinh tunnel.

### Bước 4 — Tạo cloud endpoint và IPsec connection

- **VPN Gateway mode:** tạo VPN Gateway liên kết VPC và hai vSwitch theo chế độ dual tunnel; tạo IPsec connection gắn gateway.
- **Transit Router mode:** tạo IPsec connection gắn TR phù hợp, cấu hình các attachment và route table của CEN.
- Khai báo hai tunnel, peer CPE, PSK, IKE/IPsec proposals, lifetime, DPD, NAT-T và tùy chọn BGP/traffic selectors phù hợp.
- Xuất/ghi nhận thông tin cấu hình từ cloud để cấu hình router IDC, nhưng giữ bí mật PSK và key.

### Bước 5 — Cấu hình hai tunnel trên CPE

Trên thiết bị IDC, cấu hình đúng **hai peer IP** của cloud, IKE/IPsec, source/destination CIDR, tunnel monitoring và route. Nếu CPE không hỗ trợ hai tunnel đúng chế độ, chọn mô hình tương thích khác hoặc lập kế hoạch nâng cấp. Phân quyền sửa firewall CPE theo quy trình IDC.

### Bước 6 — Thiết lập route đi và về

Thêm/publish route từ VPN Gateway tới VPC hoặc cấu hình TR route association/propagation. Thiết lập route IDC → VPC và route của máy chủ IDC tới CPE. Kiểm tra route chồng lấn, route preference, policy route, static/BGP và các bảng route phụ.

### Bước 7 — Mở firewall tối thiểu

Chỉ mở lưu lượng thật cần chạy qua tunnel. Ví dụ cho phép ECS API `10.42.1.0/24` gọi ERP `172.20.10.20` TCP/443; có thể giới hạn đầu IDC cho cả chiều yêu cầu và phản hồi theo stateful firewall. Không mở mọi port/all CIDR để “xem có lên được không” trong production.

### Bước 8 — Kiểm thử end-to-end, failover và bàn giao

Kiểm tra Phase 1/Phase 2, định tuyến, ứng dụng, latency, MTU, log và cảnh báo. Mô phỏng mất một tunnel; ghi bằng chứng và rollback. Chỉ công bố hoàn tất khi lưu lượng nghiệp vụ thực sự đi qua đường mạng theo mục tiêu.

## 12. Công cụ kiểm tra trên ECS/Linux và tại IDC

Ví dụ bên dưới là **lệnh kiểm tra**, không chỉnh sửa router/cloud. Thay IP/hostname bằng tài nguyên lab thật.

```bash
# Kiểm tra route ECS Linux đến mạng IDC
ip route get 172.20.10.20
ip route show

# Kiểm tra TCP tới ERP qua tunnel
nc -vz -w 5 172.20.10.20 443
curl -v --connect-timeout 5 https://erp.internal.example/health

# Kiểm tra ICMP nếu ICMP được cho phép
ping -c 4 172.20.10.20

# Xem đường đi (có thể không hiển thị mọi hop do firewall)
traceroute -n 172.20.10.20

# Kiểm tra DNS nội bộ nếu dịch vụ cần tên thay vì IP
getent hosts erp.internal.example
```

**Diễn giải:** `ip route get` trên ECS chỉ phản ánh routing table của OS; với VPC route table được quản lý ở cloud, đường đi tiếp theo có thể không được phản ánh đầy đủ dưới dạng next hop cụ thể trong Linux. Cần đối chiếu console/API bảng route VPC, VPN Gateway/TR và CPE. `ping` thành công không chứng minh TCP/443 hoạt động, còn `ping` thất bại chưa đủ kết luận tunnel hỏng vì ICMP có thể bị chặn.

Ở CPE, dùng lệnh tương đương theo vendor để xem:

- IKE SA và IPsec SA cho **từng tunnel**, thời điểm rekey, packet encap/decap.
- Route tới `10.42.0.0/16`, peer IP, BGP neighbor/advertised routes nếu dùng.
- Firewall drops và NAT exemption; đừng để policy NAT vô ý đổi source IP khiến traffic selector không khớp.
- CPU/công suất mã hóa của CPE, interface drops và tình trạng đường ISP.

## 13. Vì sao tunnel “Up” mà ứng dụng vẫn lỗi?

| Biểu hiện | Khả năng nguyên nhân | Thứ tự kiểm tra |
|---|---|---|
**Phase 1 thất bại** | Peer IP sai, UDP/500/4500 bị chặn, PSK/IKE proposal/ID không khớp | Public peer reachability → firewall/NAT → IKE version/PSK/identity |
**Phase 1 OK, Phase 2 thất bại** | ESP/PFS/SA lifetime hoặc traffic selector không khớp | So sánh Phase 2 và local/remote subnet ở hai đầu |
**Hai tunnel đã lên, ping không đến IDC** | Thiếu route VPC/VPN Gateway/CPE, ACL hoặc host firewall | Tracing route cả hai chiều, SG, ACL, CPE |
**ECS gọi IDC được, IDC gọi ECS không được** | Firewall chỉ mở chiều outbound hoặc route IDC sai | Xác định chiều kết nối, policy inbound và return route |
**Ping OK nhưng HTTPS timeout** | TCP/443 bị chặn, service không lắng nghe, DNS sai | `nc`, `curl` theo IP/hostname, log ứng dụng |
**Tải nhỏ OK, tải lớn lỗi** | MTU/MSS/fragmentation, CPU CPE, băng thông VPN | Kiểm tra PMTU, ICMP cần thiết, MSS clamping có kiểm soát, throughput |
**Tunnel flapping theo chu kỳ** | DPD, SA rekey, đồng hồ, đường Internet chập chờn | Đối chiếu log hai đầu theo UTC, lifetime và packet loss |
**BGP Down dù IPsec Up** | ASN/peer IP/tunnel CIDR sai, ACL trên tunnel | BGP neighbor, địa chỉ tunnel /30 và route propagation |
**Failover không chuyển lưu lượng** | Chưa cấu hình tunnel thứ hai, CPE không đổi route, asymmetric routing | Kiểm tra trạng thái backup/ECMP, route priority, session firewall |
**Kết nối tới nhiều VPC có đường đi ngoài ý muốn** | Route association/propagation TR quá rộng | Rà soát route table TR, attachment, prefix filter và policy |

### 13.1. MTU và MSS với IPsec

IPsec thêm header/encapsulation nên kích thước payload hữu dụng có thể nhỏ hơn đường truyền thường. Nếu gói bị phân mảnh hoặc Path MTU Discovery không hoạt động, TCP có thể treo ở dữ liệu lớn dù handshake thành công. Không mặc định MTU luôn là 1500 qua VPN. Kiểm tra trên CPE và endpoint, cho phép ICMP cần thiết cho PMTUD và chỉ áp dụng MSS clamping/MTU thấp hơn sau khi có số đo. Giá trị phù hợp phụ thuộc kiểu IPsec, NAT-T và ISP.

### 13.2. Quan sát log và chẩn đoán dịch vụ

Alibaba Cloud có log đàm phán IPsec, mã lỗi tunnel, chẩn đoán VPN Gateway qua Network Intelligence Service (NIS) và metric từ CloudMonitor. Theo tài liệu, log đàm phán IPsec có thể được truy vấn trong **khoảng 180 ngày**, theo cửa sổ truy vấn nhất định; đừng giả định có thể tự động chuyển trực tiếp mọi loại negotiation log sang SLS. Với traffic, sử dụng flow log của VPC/ENI hoặc Transit Router khi hỗ trợ và cấu hình phù hợp.

## 14. Giám sát và cảnh báo vận hành

Một dashboard kết nối hybrid cần theo dõi cả **network** và **nghiệp vụ**:

| Tín hiệu | Mục tiêu quan sát | Hướng cảnh báo |
|---|---|---|
IKE Phase 1/Phase 2 | Tunnel có thương lượng và duy trì SA được không? | Một tunnel fail, hoặc cả hai fail |
BGP neighbor state | Route động có còn được trao đổi? | BGP Down dù IPsec Up |
Rx/Tx bps và packet rate | Có lưu lượng, có điểm nghẽn băng thông không? | Gần giới hạn, tăng đột biến hoặc bằng 0 bất thường |
Packet loss/RTT/jitter | Chất lượng đường IDC ↔ cloud | Tăng so với baseline và SLO |
TCP/HTTPS synthetic check | ERP API từ ECS thực sự dùng được không? | Kết nối lỗi, p95 tăng, TLS/HTTP error |
Route/policy changes | Có thay đổi vào VPC, gateway, TR, firewall? | Route/tunnel/SG thay đổi ngoài cửa sổ |
Failover events | Bao lâu khôi phục khi mất primary/ISP? | Thời gian khôi phục vượt mục tiêu |
Cost/quota | Phí gateway, băng thông, inter-region, log | Vượt ngân sách hoặc gần quota |

Các công cụ thường dùng: **CloudMonitor** để xem metric và sự kiện IPsec; **log trong VPN Gateway console** để tìm IKE/DPD/NAT-T; **ActionTrail** để điều tra thay đổi cấu hình; **VPC/Transit Router flow logs** cho hướng lưu lượng phù hợp; **SLS/ARMS** khi ứng dụng tự xuất log và telemetry. Không giả định mọi nguồn log tự động được thu thập tập trung.

Ví dụ cảnh báo hợp lý là “**tunnel backup không thương lượng thành công**” ngay cả khi ứng dụng vẫn hoạt động trên primary. Nếu chỉ cảnh báo khi cả hai tunnel hỏng, nhóm có thể không biết đang chạy trong trạng thái không còn dự phòng.

## 15. Chi phí, hiệu năng và lựa chọn đường truyền

Site-to-site VPN có thể phát sinh chi phí gateway, IPsec connection, công suất/băng thông, Internet traffic và các thành phần đi kèm tùy cách gắn. Với Transit Router còn có phí attachment, data processing hoặc inter-region theo biểu phí áp dụng. Bên IDC vẫn chịu phí đường ISP, thiết bị và nhân sự vận hành.

| Hạng mục | Câu hỏi cần trả lời | Tác động kiến trúc |
|---|---|---|
VPN Gateway/IPsec connection | Tính phí theo loại instance, thời gian, dung lượng hoặc băng thông nào? | Chọn cấu hình và ngân sách |
Public Internet | Băng thông và chất lượng ISP hai phía? | Thông lượng thực có thể thấp hơn mức danh định |
Transit Router/CEN | Có bao nhiêu VPC/region/attachment? | Tăng quy mô quản trị và chi phí |
Redundancy | Hai tunnel có dùng cùng ISP/CPE không? | Chi phí bổ sung để tránh điểm lỗi chung |
Monitoring/flow logs | Cần log trong bao lâu, lưu ở đâu? | Chi phí ingest và retention |
Encryption overhead | CPU CPE có đủ xử lý IPsec thông lượng dự kiến? | Cần kiểm thử throughput và MTU |

Không đưa một mức giá cố định vào mô hình khi chưa xác nhận **region, mode, hình thức thanh toán và thời điểm báo giá**. Khi yêu cầu tải lớn, độ trễ ổn định hoặc tính sẵn sàng cao, đánh giá Express Connect làm đường chính và IPsec VPN làm dự phòng theo khả năng của doanh nghiệp.

## 16. Bài thực hành: kết nối ERP tại IDC với API Spring Boot trên ECS

### 16.1. Bối cảnh

Một hệ thống thương mại điện tử chạy Spring Boot trên hai ECS trong VPC Alibaba Cloud (CIDR `10.42.0.0/16`). ERP tại IDC ở `172.20.10.20` phục vụ HTTPS port 443. Đội triển khai muốn API trên cloud gọi ERP khi xác nhận đơn hàng, không công bố ERP ra Internet và vẫn phục vụ khi một tunnel gặp sự cố.

Giả định IDC có firewall hỗ trợ IKEv2/IPsec và hai peer IP cloud. Ví dụ này chọn **VPN Gateway dual tunnel** vì chỉ có một VPC cần kết nối. Nếu sau này có nhiều VPC hoặc nhiều region, cần thiết kế lại vai trò TR/CEN thay vì kết nối tùy tiện VPC qua VPC.

### 16.2. Bản vẽ kiến trúc

```mermaid
flowchart LR
    ERP["IDC ERP<br/>172.20.10.20:443"]
    IDC["IDC LAN Router"]
    CPE["Firewall CPE<br/>2 IPsec peers"]
    TN1["IPsec tunnel primary"]
    TN2["IPsec tunnel backup"]
    VGW["Alibaba Cloud VPN Gateway"]
    subgraph VPC["VPC 10.42.0.0/16"]
       APIA["ECS API A 10.42.1.10"]
       APIB["ECS API B 10.42.2.10"]
    end
    ERP --- IDC --- CPE
    CPE --> TN1 --> VGW
    CPE --> TN2 --> VGW
    VGW --> APIA
    VGW --> APIB
```

### 16.3. Checklist thiết kế và triển khai

- [ ] Xác nhận region/VPC/VPN Gateway hỗ trợ dual tunnel; địa chỉ IDC/VPC không overlap.
- [ ] Phân công owner hai đầu IDC và cloud; xác nhận CPE đủ hiệu năng mã hóa và hai đường tunnel.
- [ ] Tạo Customer Gateway với public IP/ASN đúng; chọn mode gắn VPN Gateway.
- [ ] Tạo VPN Gateway, hai vSwitch theo điều kiện zone, IPsec connection và hai tunnel.
- [ ] Hai nhóm đối chiếu peer IP, PSK, IKE/IPsec proposal, lifetime, DPD và NAT-T.
- [ ] Bật Phase 1/2 cả hai tunnel; chỉ dùng PSK mạnh từ kênh bí mật.
- [ ] VPN Gateway và VPC có route tới `172.20.0.0/16`; CPE và IDC có route về `10.42.0.0/16`.
- [ ] Cho phép ECS API gọi `172.20.10.20:443`; ERP yêu cầu TLS và xác thực ứng dụng.
- [ ] Chạy TCP/HTTPS probe từ từng ECS, ghi baseline p95 latency và lỗi.
- [ ] Mô phỏng hỏng tunnel primary, đo failover rồi khôi phục, xác minh cả hai tunnel hoạt động.
- [ ] Bật cảnh báo trạng thái tunnel, metric bandwidth, thay đổi route/PSK và synthetic ERP probe.
- [ ] Ghi nhận chi phí dự kiến và phương án thu hồi/rollback tài nguyên lab.

### 16.4. Kết quả kiểm thử cần ghi lại

| Phép thử | Kỳ vọng | Bằng chứng |
|---|---|---|
Phase 1/Phase 2 hai tunnel | Cả hai có thể thương lượng thành công | Status/log theo tunnel |
Cloud ECS → ERP HTTPS | HTTP nghiệp vụ thành công, xác thực đúng | `curl`, ứng dụng, log ERP |
IDC → ECS trong phạm vi cho phép | Kết nối đúng host/port | CPE log + ECS log |
IDC → ECS cổng không cho phép | Bị từ chối | Firewall/SG log |
Mất primary tunnel | Backup nhận đường theo thiết kế | Route, metric, thời gian hồi phục |
Phục hồi primary | Hệ thống trở về trạng thái có dự phòng | Event, metric sau failback |
Tunnel Up nhưng route VPC bị bỏ (lab) | Nghiệp vụ lỗi và probe cảnh báo | VPN status khác với synthetic result |

Trong báo cáo bài tập, ghi rõ **thời gian, region, cấu hình thử nghiệm và kết quả thực đo**. Không công bố PSK, IP thật nhạy cảm, địa chỉ hạ tầng nội bộ chưa được phép chia sẻ hoặc log chứa dữ liệu khách hàng.

## 17. Các hiểu nhầm phổ biến

| Nhận định sai | Cách hiểu đúng |
|---|---|
“Đã tạo Customer Gateway là có tunnel.” | Customer Gateway chỉ khai báo peer IDC; còn phải tạo IPsec connection và cấu hình CPE. |
“Tunnel Up thì mọi subnet đã kết nối.” | Cần route đi/về, SG/NACL/firewall, DNS và dịch vụ thực tế. |
“Hai tunnel luôn active/active.” | VPN Gateway dual tunnel phổ biến primary/backup; gắn TR là active/active ECMP. |
“VPN thay thế toàn bộ TLS và IAM.” | IPsec bảo vệ đường mạng; ứng dụng vẫn cần xác thực, ủy quyền, quản lý secret. |
“VPC có route tới IDC thì IDC tự biết đường về.” | CPE và router IDC phải có return route chính xác. |
“BGP có thể hoạt động khi IPsec Phase 2 thất bại.” | BGP qua tunnel cần đường mạng/tunnel IPsec hoạt động theo cơ chế hỗ trợ. |
“Có thể dùng CIDR trùng nhau vì có VPN.” | CIDR overlap tạo mơ hồ và thường cần NAT/thiết kế đặc biệt. |
“Mở toàn bộ port giúp dễ vận hành.” | Mở rộng attack surface, vi phạm phân đoạn mạng và không giải quyết lỗi route. |
“Hai tunnel bảo đảm không bao giờ gián đoạn.” | Vẫn có điểm lỗi CPE/ISP, thời gian phát hiện/hội tụ và session reset. |
“Độ trễ của VPN bằng đường nội bộ cloud.” | Đường IDC ↔ cloud còn phụ thuộc ISP, khoảng cách địa lý và overhead mã hóa. |
“Dùng BGP sẽ tự động an toàn về route.” | Cần filter prefix, kiểm tra propagation, tránh leak route và bất đối xứng. |

## 18. Câu hỏi ôn tập

1. Vì sao doanh nghiệp đang có ERP tại IDC cần IPsec site-to-site VPN thay vì chỉ tạo ECS ở VPC?
2. Customer Gateway khác VPN Gateway ở vai trò và nơi vận hành như thế nào?
3. Khi nào nên gắn IPsec connection với VPN Gateway và khi nào nên dùng Transit Router?
4. Vì sao route đi từ VPC tới IDC và route về từ IDC tới VPC phải được kiểm tra riêng?
5. IKE Phase 1 và IPsec Phase 2 kiểm tra những thông số nào? Một tunnel lỗi Phase 2 có thể do đâu?
6. Sự khác biệt của dual tunnel primary/backup và active/active ECMP ảnh hưởng cách cấu hình CPE ra sao?
7. BGP mang lại lợi ích gì so với static route, và vì sao phải kiểm soát prefix quảng bá?
8. Một tunnel có trạng thái Up nhưng HTTPS ERP bị treo khi gửi payload lớn. Bạn sẽ kiểm tra MTU/MSS như thế nào?
9. Những điểm lỗi đơn lẻ nào còn tồn tại nếu chỉ có một CPE và một ISP dù cloud có hai tunnel?
10. Thiết kế một bộ metric và alert để phân biệt lỗi tunnel, lỗi route, lỗi firewall và lỗi ứng dụng.

## 19. Tài liệu tham khảo chính thức

Cần đối chiếu lại trang hỗ trợ theo **region, account, loại VPN Gateway/TR, firmware CPE và thời điểm triển khai**:

- [Alibaba Cloud — What is a VPN Gateway?](https://www.alibabacloud.com/help/en/vpn/product-overview/what-is-vpn-gateway)
- [Alibaba Cloud — Choose a binding mode: VPN Gateway or Transit Router](https://www.alibabacloud.com/help/en/vpn/sub-product-ipsec-vpn/product-overview/functions-and-features)
- [Alibaba Cloud — Customer Gateway](https://www.alibabacloud.com/help/en/vpn/sub-product-ipsec-vpn/user-guide/customer-gateway)
- [Alibaba Cloud — Manage VPN Gateway instances](https://www.alibabacloud.com/help/en/vpn/sub-product-ipsec-vpn/user-guide/vpn-gateway-instance/)
- [Alibaba Cloud — IPsec connection attached to a VPN Gateway](https://www.alibabacloud.com/help/en/vpn/sub-product-ipsec-vpn/user-guide/create-and-manage-an-ipsec-vpn-connection-in-dual-tunnel-mode)
- [Alibaba Cloud — IPsec connection attached to a Transit Router](https://www.alibabacloud.com/help/en/vpn/sub-product-ipsec-vpn/user-guide/create-and-manage-ipsec-vpn-connections-dual-tunnel)
- [Alibaba Cloud — Configure routes for VPN Gateway](https://www.alibabacloud.com/help/en/vpn/sub-product-ipsec-vpn/user-guide/manage-destination-based-routes)
- [Alibaba Cloud — Configure routes for IPsec connection attached to TR](https://www.alibabacloud.com/help/en/vpn/sub-product-ipsec-vpn/user-guide/configure-a-route-for-an-ipsec-vpn-connection)
- [Alibaba Cloud — Monitor IPsec-VPN](https://www.alibabacloud.com/help/en/vpn/sub-product-ipsec-vpn/monitor-an-ipsec-vpn-connection)
- [Alibaba Cloud — Troubleshoot IPsec-VPN](https://www.alibabacloud.com/help/en/vpn/sub-product-ipsec-vpn/support/troubleshoot-ipsec-vpn-connection-issues)
- [Alibaba Cloud — Verify IPsec connectivity and failover](https://www.alibabacloud.com/help/en/vpn/sub-product-ipsec-vpn/user-guide/verify-connection)

Site-to-site VPN giữa trung tâm dữ liệu và Alibaba Cloud là một **chuỗi phụ thuộc của mã hóa, địa chỉ, route, phân quyền, firewall, dịch vụ và vận hành**. Thiết kế tốt bắt đầu bằng CIDR và luồng nghiệp vụ cần kết nối, chọn đúng VPN Gateway hoặc TR, cấu hình đủ hai tunnel, kiểm thử cả đường đi lẫn đường về và quan sát hiệu quả thực tế của ứng dụng qua mọi tình huống failover.

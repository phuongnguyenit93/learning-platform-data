# Express Connect và đường truyền riêng

Khi một doanh nghiệp chạy hệ thống tại trung tâm dữ liệu riêng (on-premises IDC) và đồng thời triển khai ứng dụng trên Alibaba Cloud, hai môi trường cần trao đổi dữ liệu ổn định, có kiểm soát. Ví dụ, dịch vụ xử lý đơn hàng trên **Elastic Compute Service (ECS)** cần kết nối tới hệ thống ERP đang đặt tại IDC; nhóm dữ liệu đồng bộ cơ sở dữ liệu từ on-premises lên cloud; hoặc doanh nghiệp sử dụng **Container Service for Kubernetes (ACK)** tại Alibaba Cloud nhưng vẫn cần truy cập một số API nội bộ. Nếu tất cả kết nối đi qua Internet công cộng, tổ chức có thể khó kiểm soát biến động độ trễ, chất lượng đường truyền, đường đi và khả năng vận hành.

**Express Connect** của Alibaba Cloud cho phép kết nối mạng tại IDC với mạng Alibaba Cloud qua **đường truyền chuyên dụng (Express Connect circuit)**, sau đó chuyển tiếp traffic giữa **thiết bị mạng khách hàng**, **Virtual Border Router (VBR)** và các **Virtual Private Cloud (VPC)** bằng các thành phần kết nối phù hợp, thường là **Express Connect Router (ECR)** và/hoặc **Cloud Enterprise Network (CEN) Transit Router (TR)**.

Bài này thuộc chương **Kết nối lai và liên vùng** của module **CLOUD_PROVIDERS_ALIBABA**. Người học sẽ xây dựng mô hình mạng hybrid để triển khai và vận hành ứng dụng Alibaba Cloud từ RAM/VPC/ECS/OSS/cơ sở dữ liệu đến container, serverless, giám sát và kiểm soát chi phí. Mục tiêu là thiết kế được **một kết nối riêng có routing, bảo mật, khả năng dự phòng và quy trình kiểm thử rõ ràng**.

> Các địa chỉ IP, VLAN, ASN, tên tài nguyên và cấu hình trong ví dụ là dữ liệu giả lập dành cho học tập. Việc tạo **physical connection**, ký hợp đồng đường truyền và bật các kết nối liên vùng có thể phát sinh chi phí thực tế; trong lab có thể thực hiện đầy đủ phần thiết kế/kiểm chứng trên giấy trước khi triển khai.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt kết nối qua Internet, **IPsec VPN**, **đường truyền Express Connect dedicated** và **hosted/shared connection**.
2. Giải thích vai trò của **access point**, **physical connection**, **CPE**, **VBR**, **VLAN**, **BGP**, **ECR**, **CEN** và **Transit Router** trong mạng hybrid.
3. Thiết kế địa chỉ IP, liên kết point-to-point, route chiều đi/chiều về và chính sách lọc prefix để tránh xung đột.
4. Trình bày các bước từ đăng ký port, **Letter of Authorization (LOA)**, phối hợp nhà mạng, kích hoạt circuit đến cấu hình VBR và kết nối VPC.
5. Xây dựng mô hình **hai đường truyền độc lập**, BGP/BFD, active/standby hoặc cân bằng tải và phương án kiểm thử failover.
6. Kiểm soát truy cập, mã hóa khi cần, giám sát CloudMonitor/ActionTrail và tính chi phí vận hành.
7. Điều tra tình huống đường truyền `Up` nhưng ứng dụng vẫn không kết nối được từ ECS đến IDC.

## 2. Vì sao cần đường truyền riêng trong kiến trúc hybrid?

Một doanh nghiệp có thể có bốn loại lưu lượng chính:

| Lưu lượng | Ví dụ | Yêu cầu vận hành |
|---|---|---|
| **Ứng dụng → ứng dụng** | ECS/ACK gọi API ERP tại IDC | Độ trễ có thể dự đoán, route đối xứng, bảo mật |
| **Đồng bộ dữ liệu** | Sao chép dữ liệu RDS hoặc hệ thống backup | Thông lượng, băng thông và tốc độ phục hồi |
| **Quản trị** | Máy bastion tại IDC truy cập hệ thống nội bộ cloud | Giới hạn nguồn, xác thực, audit |
| **Kết nối nhiều vùng** | IDC kết nối VPC Singapore và vùng thứ hai | Định tuyến liên vùng, phân vùng lỗi, chi phí |

Điều doanh nghiệp mua khi dùng Express Connect không chỉ là “một dây cáp đến cloud”. Kiến trúc thực tế gồm nhiều lớp:

- **Lớp vật lý:** đường truyền từ IDC qua nhà mạng tới access point, port, cáp và thiết bị đầu cuối.
- **Lớp liên kết:** Ethernet, VLAN tagging và khả năng tương thích cổng.
- **Lớp IP/routing:** IP hai đầu kết nối, VBR, BGP hoặc static route, route propagation.
- **Lớp bảo mật:** security group, network ACL, firewall, lọc route, mã hóa dữ liệu nếu cần.
- **Lớp vận hành:** giám sát, cấu hình dự phòng, kiểm tra failover, SLA và phân bổ chi phí.

Một đường truyền vật lý đang **Up** chỉ chứng minh một phần của chuỗi này hoạt động. Nó không bảo đảm VPC đã biết route về mạng IDC hoặc ứng dụng đã mở đúng cổng.

### So sánh các phương án kết nối

| Phương án | Đường đi | Tình huống phù hợp | Cần lưu ý |
|---|---|---|---|
| **Internet + TLS** | Mạng Internet công cộng | Public API, lưu lượng nhỏ, triển khai nhanh | Latency/jitter phụ thuộc Internet; endpoint cần kiểm soát truy cập |
| **IPsec VPN** | Tunnel mã hóa thường qua Internet | Lab, kết nối giai đoạn đầu, mạng dự phòng | Băng thông và chất lượng phụ thuộc tunnel/Internet; cần quản lý khóa |
| **Express Connect dedicated** | Circuit chuyên dụng tới port riêng tại access point Alibaba Cloud | Workload cần private connectivity ổn định, băng thông cao, chính sách quản lý rõ | Thời gian triển khai vật lý, cam kết với carrier, phí port và phí lưu lượng |
| **Express Connect hosted/shared** | Kết nối qua đối tác đã có đường vào access point | IDC gần đối tác, muốn giảm thời gian kéo tuyến/cổng | Phụ thuộc năng lực, hợp đồng và băng thông đã phân bổ bởi đối tác |
| **Express Connect + CEN/TR/ECR** | Circuit riêng cộng với thành phần kết nối nhiều VPC/vùng | Hybrid có nhiều ứng dụng/account/region | Route propagation, giới hạn, quyền kết nối và phí mạng bổ sung |

**Đường riêng không tự có mã hóa đầu-cuối.** Express Connect giúp traffic tránh Internet công cộng trên phần circuit được triển khai; nếu yêu cầu bí mật dữ liệu cao, cần bổ sung TLS, IPsec overlay hoặc MACsec theo tính năng/đầu cuối hỗ trợ. Không dùng “private” đồng nghĩa với “encrypted”.

## 3. Các thành phần trong mạng Express Connect

### 3.1. Physical connection và access point

**Physical connection** là kết nối vật lý giữa thiết bị/router tại IDC và **Alibaba Cloud access point**. Access point là vị trí vật lý có thiết bị mạng của Alibaba Cloud, được nhà mạng hoặc đối tác cung cấp tuyến cáp kết nối.

Có hai hình thức thường gặp:

- **Dedicated connection:** khách hàng thuê tuyến từ IDC đến access point và sử dụng **port vật lý riêng** tại điểm kết nối Alibaba Cloud. Thời gian triển khai có thể kéo dài khoảng **1–3 tháng**, tùy địa điểm, nhà mạng, quy trình LOA và thi công.
- **Hosted connection:** khách hàng dùng kết nối của **network service provider/Express Connect partner** đã nối sẵn tới Alibaba Cloud; bên đối tác phân bổ kết nối cho khách hàng. Thời gian có thể ngắn hơn, nhưng phụ thuộc vùng và khả năng của đối tác.

**Port status = Up** thường biểu thị mức kết nối vật lý đã sẵn sàng sau các bước kích hoạt/thanh toán phù hợp. Nó không xác nhận mọi route và chính sách firewall đều đúng.

### 3.2. Customer Premises Equipment (CPE)

**CPE** là router hoặc thiết bị mạng tại IDC. CPE phải hỗ trợ cấu hình cổng, VLAN, IP point-to-point và định tuyến phù hợp. Trước khi đăng ký circuit, đội mạng cần kiểm tra:

- Loại optical port/module và khả năng ghép nối với nhà mạng.
- Tốc độ cổng và băng thông yêu cầu.
- BGP hoặc static routing, BGP MD5 nếu dùng xác thực peer.
- MTU, VLAN tagging và khả năng giám sát interface.
- Thiết kế HA cho router, nguồn điện, firewall và đường truyền của IDC.

### 3.3. Virtual Border Router (VBR)

**VBR** là router ảo của Alibaba Cloud gắn với circuit để trao đổi route với CPE tại IDC. VBR cung cấp lớp chuyển tiếp ở biên kết nối; có bảng định tuyến, cấu hình VLAN, IP gateway hai bên và hỗ trợ **BGP dynamic routing**.

VBR không phải VPC, không thay thế security group và không mặc định cấp quyền truy cập mọi tài nguyên cloud. Sau khi tạo VBR, cần **kết nối VBR với VPC qua ECR, CEN/TR hoặc mô hình được Alibaba Cloud hỗ trợ** và xác minh routes theo hai chiều.

### 3.4. ECR, CEN và Transit Router

**Express Connect Router (ECR)** cung cấp khả năng kết nối hiệu năng cao giữa IDC, VBR và các tài nguyên VPC/TR được hỗ trợ. **Cloud Enterprise Network (CEN)** là mạng kết nối các VPC và mạng hybrid; **Transit Router (TR)** là điểm trung chuyển/phân phối route giữa các network attachment.

Có thể gặp các mô hình khác nhau:

1. **VBR → CEN/TR → VPC:** mô hình phổ biến để kết nối IDC với một hoặc nhiều VPC.
2. **VBR → ECR → VPC:** dùng ECR để quản lý luồng mạng riêng tới VPC theo khả năng hỗ trợ.
3. **VBR → ECR → TR → VPC:** phù hợp một số kiến trúc có ECR làm lớp quản lý circuit và TR kết nối nhiều VPC/region.

Không giả định mọi trường hợp cần có đồng thời ECR và CEN. Cách chọn phụ thuộc sản phẩm, region, loại route, khả năng hỗ trợ, quyền cross-account và yêu cầu network governance.

~~~mermaid
flowchart LR
    subgraph DC["IDC / On-premises"]
      APP["ERP / Database 172.20.10.20"]
      CPE["CPE Router / Firewall"]
      APP --> CPE
    end
    CPE --> CARRIER["Carrier / leased line"]
    CARRIER --> POP["Alibaba Cloud Access Point"]
    POP --> VBR["Virtual Border Router"]
    VBR --> ECR["ECR (nếu sử dụng)"]
    VBR --> TR["CEN Transit Router"]
    ECR --> TR
    TR --> VPC["VPC: 10.60.0.0/16"]
    VPC --> ECS["ECS / ACK / Services"]
~~~

*Sơ đồ thể hiện các lựa chọn kết nối; không cần triển khai cả hai đường VBR → TR và VBR → ECR → TR trong cùng hệ thống. Chọn một nhánh tương ứng với cấu hình thực tế.*

## 4. Bài toán mẫu: IDC kết nối VPC ở Singapore

Giả sử một doanh nghiệp có hệ thống ERP trong IDC và ứng dụng xử lý đơn hàng ở Singapore:

| Thành phần | Địa chỉ/giá trị mẫu | Vai trò |
|---|---|---|
| CIDR mạng IDC | `172.20.0.0/16` | Hệ thống nội bộ |
| Máy ERP tại IDC | `172.20.10.20` | API/database phía on-prem |
| VPC Singapore | `10.60.0.0/16` | Mạng cloud |
| vSwitch ứng dụng | `10.60.1.0/24` | Subnet ứng dụng |
| ECS ứng dụng | `10.60.1.20` | Client gửi yêu cầu tới ERP |
| Circuit A | `pc-example-a` | Đường thuê riêng thứ nhất |
| VBR A | `vbr-example-a` | Biên Alibaba Cloud của circuit A |
| VLAN ID A | `101` | Định danh subinterface trên circuit |
| Liên kết point-to-point A | `172.31.255.0/30` | IP CPE và IP VBR |
| VBR gateway | `172.31.255.1` | IP Alibaba Cloud ở link A |
| CPE gateway | `172.31.255.2` | IP IDC ở link A |
| ASN VBR/ECR | `45104` trong ví dụ | ASN mẫu theo cấu hình mặc định tương ứng |
| ASN CPE | `65010` | Private ASN của IDC |
| Cổng nghiệp vụ | TCP `443` | HTTPS từ ECS đến ERP |

Hai CIDR `172.20.0.0/16` và `10.60.0.0/16` **không chồng lấp**. Dải point-to-point `172.31.255.0/30` cũng không trùng mạng IDC/VPC. Tài liệu Express Connect khuyến cáo **không dùng `100.64.0.0/10` cho mạng IDC hoặc IP kết nối VBR**, vì dải này được Alibaba Cloud dành cho mục đích nội bộ.

Đây chỉ là sơ đồ học tập. Khi triển khai phải lấy **IP, prefix length, ASN, VLAN và đặc tính port thật từ đơn đăng ký và cấu hình đã xác nhận**. Mỗi đầu phải gán đúng IP, mask, tagging và peer.

### Luồng gói tin kỳ vọng

~~~text
ECS 10.60.1.20
  -> route 172.20.0.0/16 qua VPC attachment / TR
  -> VBR A
  -> Express Connect circuit A
  -> CPE tại IDC
  -> ERP 172.20.10.20:443

ERP 172.20.10.20
  -> route 10.60.0.0/16 qua CPE / circuit A
  -> VBR A
  -> TR / VPC attachment
  -> ECS 10.60.1.20
~~~

**Hai chiều phải có route.** Nếu ECS gửi packet tới IDC thành công nhưng IDC không có route trở lại `10.60.0.0/16`, ứng dụng vẫn timeout. Router có route cũng chưa đủ nếu security group, network ACL hoặc firewall ở IDC từ chối traffic.

## 5. Lập kế hoạch trước khi đăng ký đường truyền

Đây là bước quyết định phần lớn sự ổn định của dự án: sai địa chỉ IP, thiếu carrier hoặc chọn access point không hợp lý có thể gây chậm triển khai hàng tuần.

### 5.1. Chọn access point và nhà mạng

Cần đối chiếu:

- **Vị trí địa lý:** access point gần IDC thường giúp giảm chiều dài tuyến và độ trễ, nhưng không thay thế đánh giá tuyến cáp thực tế.
- **Khả năng cung cấp:** địa điểm, nhà mạng, port speed, optical interface, phạm vi hỗ trợ region.
- **Ranh giới lỗi:** carrier có dùng chung tuyến cáp/thiết bị với đường dự phòng không?
- **Lộ trình thi công:** hợp đồng, kéo cáp, cross-connect, LOA, lịch vào phòng máy, nghiệm thu.
- **Chi phí:** phí cáp từ IDC, phí in-building cabling, port resource và lưu lượng chiều ra.
- **Tính sẵn sàng:** khả năng đặt hai circuit ở **hai access point khác nhau** nếu SLA/HA đòi hỏi.

Không chọn chỉ theo giá port: một đường rẻ nhưng chung tuyến với đường dự phòng có thể làm mất cả hai kết nối khi sự cố đào cáp hoặc thiết bị xảy ra.

### 5.2. Quy hoạch địa chỉ IP và VLAN

| Kiểm tra | Vì sao cần |
|---|---|
| CIDR IDC và VPC không trùng | Route không thể phân biệt hai đích có cùng prefix theo cách dự kiến |
| Không dùng `100.64.0.0/10` cho IDC/link | Tránh xung đột dải dành cho Alibaba Cloud |
| Link subnet point-to-point không đè lên route nghiệp vụ | Dễ quản trị BGP peer và chẩn đoán |
| VLAN trên CPE và VBR khớp | Sai VLAN có thể gây trạng thái vật lý Up nhưng không trao đổi IP |
| MTU thống nhất theo giới hạn dịch vụ | Tránh packet lớn bị drop/fragment sai |
| Định danh rõ source/target trong firewall | Chặn đúng hướng, giữ phạm vi tối thiểu |
| Dự phòng route khi IDC có nhiều site | Tránh quảng bá prefix quá rộng và loop |

Nếu CIDR đã chồng lấp do lịch sử công ty, không nên tự đưa toàn bộ dải chồng lấp vào CEN. Có thể cần tái đánh số mạng, phân vùng route, NAT hoặc kiến trúc riêng; mỗi phương án đều ảnh hưởng đến ứng dụng và quan sát mạng.

### 5.3. Băng thông và độ trễ mục tiêu

Tính nhu cầu theo traffic **cao điểm**, không chỉ trung bình. Nếu ứng dụng cần 300 Mbps giờ cao điểm, backup đồng bộ cần 200 Mbps và có khoảng 30% dự phòng, công thức tham khảo:

\[
B_{\mathrm{required}} = (B_{\mathrm{app}} + B_{\mathrm{backup}}) \times (1 + h)
\]

Với `B_app = 300 Mbps`, `B_backup = 200 Mbps`, `h = 0,3`:

\[
B_{\mathrm{required}} = (300 + 200) \times 1.3 = 650\,\mathrm{Mbps}
\]

Con số này chỉ là **ước tính capacity**. Cần thêm overhead, burst, giới hạn port/VBR/ECR/TR, chiều inbound/outbound, định tuyến khi failover và số circuit hoạt động song song. Một circuit 1 Gbps không bảo đảm ứng dụng luôn đạt throughput 1 Gbps nếu hệ thống khác giới hạn.

### 5.4. Phân biệt nhu cầu liên vùng

Nếu IDC nối vào Singapore nhưng ứng dụng có VPC ở vùng khác, phần **IDC → VBR** chỉ là đường vào một region. Để đi tới region thứ hai, kiến trúc thường cần **CEN/TR inter-region connection** và cấu hình băng thông/chi phí liên vùng phù hợp.

Đừng giả định dùng Express Connect tới một region nghĩa là các region Alibaba Cloud tự động kết nối với nhau hoặc có lưu lượng miễn phí.

## 6. Quy trình triển khai dedicated physical connection

Việc triển khai vật lý cần phối hợp **khách hàng**, **nhà mạng/ISP**, **đơn vị vận hành IDC** và **Alibaba Cloud**. Không thể hoàn thành toàn bộ quy trình chỉ bằng lệnh CLI trên máy cá nhân.

### Bước 1 — Lựa chọn access point

Từ **Express Connect Console**, xác định region, access point, phương thức kết nối và port specification. Kiểm tra phạm vi hỗ trợ, điều kiện mở dịch vụ, quota và yêu cầu phê duyệt/đăng ký. Nếu xây dựng HA, lựa chọn access point/circuit theo thiết kế dự phòng trước khi mua.

### Bước 2 — Tạo yêu cầu physical connection

Trong mục **Physical Connection**, lựa chọn một trong các phương thức tạo được hỗ trợ như classic/high reliability và gửi yêu cầu. Khai báo thông tin kết nối, access point, loại port, thông tin IDC và tùy chọn năng lực nâng cao nếu cần (ví dụ BFD, MPBGP, QoS, MACsec, VBR-HA) theo hàng tồn kho và hỗ trợ.

**Phí có thể bắt đầu theo trạng thái và chu kỳ thanh toán của từng thành phần**, vì vậy cần đọc điều khoản port, dữ liệu chiều ra và thời điểm tính tiền.

### Bước 3 — Xin Letter of Authorization (LOA)

**LOA** là giấy cho phép nhà mạng/đơn vị thi công thực hiện công việc tại access point. Sau khi yêu cầu được xét duyệt, người triển khai nhận LOA và chuyển cho đơn vị kéo cáp theo quy trình.

Theo tài liệu chính thức, một số bước xét duyệt LOA có thời gian xử lý theo ngày làm việc; lịch vào phòng máy và lắp đặt có thể thay đổi vì kỳ nghỉ hoặc lịch hạn chế bảo trì. Với dedicated circuit, **thời gian tổng thể có thể khoảng 1–3 tháng**, nên cần chuẩn bị trước cửa sổ chuyển đổi ứng dụng.

### Bước 4 — Thi công và nghiệm thu tuyến

Nhà mạng kéo cáp/kết nối đến port tại access point; đội vận hành kiểm tra thông số vật lý và báo hoàn tất thi công. Phía Alibaba Cloud thực hiện các bước kích hoạt tương ứng. Kiểm tra **cổng Up**, công suất quang/counters (theo thiết bị), tốc độ negotiated, lỗi CRC hoặc packet drop trước khi đi tiếp.

**Không xem trạng thái port Up là điều kiện nghiệm thu ứng dụng**: đây mới là xác minh lớp vật lý.

### Bước 5 — Tạo VBR

Tạo VBR liên kết với physical connection, điền VLAN (nếu dùng tagged subinterface), IP gateway phía Alibaba Cloud, IP gateway phía IDC và subnet mask. VBR có bảng route riêng; cấu hình phải khớp với CPE.

Trong ví dụ:

| VBR A | Giá trị minh họa |
|---|---|
| Physical connection | `pc-example-a` |
| VLAN ID | `101` |
| Alibaba Cloud side IPv4 address | `172.31.255.1` |
| Customer side IPv4 address | `172.31.255.2` |
| Subnet mask | `255.255.255.252` |
| Routing mode | BGP sau khi kiểm tra L3 |
| VBR ARN/ID | Ghi lại từ Console, không dùng ID ví dụ |

Nếu hai đầu nhập nhầm gateway địa chỉ hoặc mask, **ARP/IP connectivity** có thể lỗi dù port vật lý Up. Cần kiểm tra khả năng reachability giữa CPE và VBR trước khi mở route nghiệp vụ.

### Bước 6 — Cấu hình routing giữa IDC và VBR

Chọn **static route** hoặc **BGP** theo thiết kế. Với BGP, tạo BGP group/peer trên VBR, cấu hình AS number, peer address, authentication và phép lọc prefix phù hợp trên CPE. Chỉ quảng bá các mạng được phép.

### Bước 7 — Kết nối VBR đến VPC

Tùy kiến trúc, attach VBR và VPC vào **CEN Transit Router** hoặc sử dụng **ECR** để kết nối. Kiểm tra **route tables của cả VBR, TR/ECR, VPC và CPE**. Quyền RAM và cross-account authorization cần được thiết lập nếu tài nguyên thuộc account khác nhau.

### Bước 8 — Kiểm tra end-to-end và nghiệm thu

Từ host trong IDC, thử kết nối tới endpoint trong VPC; từ ECS thử kết nối ngược lại. Kiểm tra:

- Route chiều đi và chiều về, policy security group/NACL/firewall.
- MTU, packet loss, latency, tốc độ thực tế so với thiết kế.
- BGP neighbor, advertised/received prefixes và trạng thái failover nếu có dự phòng.
- Monitoring/alerting và thời gian phản ứng của các bên khi circuit Down.

Chỉ sau khi các phép thử vượt qua tiêu chí nghiệm thu, đội dự án mới chuyển lưu lượng production sang đường truyền này.

## 7. Định tuyến: VBR, BGP và static route

### 7.1. Static route đơn giản nhưng có giới hạn

Có thể bắt đầu bằng static route trong lab hoặc mạng nhỏ:

- Phía CPE: route `10.60.0.0/16` đến next hop `172.31.255.1`.
- Phía VBR/cloud: route `172.20.0.0/16` về next hop `172.31.255.2`, đồng thời bảo đảm route được phân phối sang VPC theo mô hình ECR/TR.
- VPC subnet chứa ECS phải có route/route propagation hợp lệ về IDC.
- Firewall ở IDC phải cho phép traffic nguồn `10.60.0.0/16` theo port nghiệp vụ.

**Static route không tự phát hiện lỗi end-to-end.** Khi đường vật lý mất nhưng route còn hiệu lực, traffic có thể bị blackhole cho đến khi người quản trị thay route hoặc một cơ chế theo dõi next-hop tác động.

### 7.2. BGP cho mạng hybrid thay đổi

**Border Gateway Protocol (BGP)** là giao thức định tuyến động trao đổi các prefix giữa CPE và VBR. Theo hướng dẫn Express Connect, BGP trên VBR hỗ trợ giao tiếp với peer phía IDC; ASN mặc định thường thấy ở phía Alibaba Cloud là **45104** (ECR có thể được cấu hình ASN phù hợp theo tính năng và ràng buộc sản phẩm).

Ví dụ các thông số:

| Thông số BGP | Mẫu |
|---|---|
| VBR/Alibaba side peer | `172.31.255.1` |
| CPE/on-premises peer | `172.31.255.2` |
| VBR ASN | `45104` |
| CPE ASN | `65010` |
| Prefix CPE quảng bá | `172.20.0.0/16` |
| Prefix cloud được nhận | `10.60.0.0/16` hoặc subset theo thiết kế |
| Xác thực | BGP MD5 nếu cấu hình/thiết bị hỗ trợ |
| Chính sách | Chỉ accept/advertise danh sách prefix được duyệt |

Khung cấu hình **giả mã** dưới đây diễn đạt ý nghĩa, không phải cú pháp triển khai có thể dán vào mọi router:

~~~yaml
# Minh họa thiết kế BGP trên CPE, KHÔNG phải config vendor-specific.
bgp:
  local_asn: 65010
  neighbor: 172.31.255.1
  remote_asn: 45104
  local_interface: 172.31.255.2/30
  advertise:
    - 172.20.0.0/16
  import_only:
    - 10.60.0.0/16
  authentication:
    md5_secret: "<sử dụng kho bí mật của tổ chức, không đưa vào Git>"
~~~

BGP không tự định nghĩa quyền truy cập ứng dụng. Nó chỉ quyết định **prefix nào có thể đi qua next hop nào**. Nếu quảng bá nhầm `0.0.0.0/0` hoặc một CIDR quá rộng, có thể hút lưu lượng ngoài dự kiến, gây mất kết nối hoặc lộ đường đi mạng. Cần **prefix filtering** ở cả hai phía.

### 7.3. Kiểm tra BGP theo tầng

1. **Link:** port ở hai đầu Up và đúng VLAN.
2. **Layer 3:** hai IP point-to-point reachability hợp lệ.
3. **BGP session:** neighbor ở trạng thái `Established`, ASN/MD5/địa chỉ peer đúng.
4. **Route import/export:** prefix cần thiết được gửi và được phía còn lại chấp nhận.
5. **Route installation:** prefix nằm trong route table được dùng để chuyển gói, không chỉ tồn tại trong BGP table.
6. **Data plane:** gói tin đi đúng next hop, qua security group/NACL/firewall và có hồi đáp.

Ví dụ BGP neighbor `Established` nhưng router IDC không nhận `10.60.0.0/16`: cần điều tra route advertisement/import policy và attachment TR/ECR. Không nên khắc phục bằng cách tắt toàn bộ route filtering.

### 7.4. BFD và hội tụ route

**Bidirectional Forwarding Detection (BFD)** giúp phát hiện lỗi đường đi nhanh hơn các khoảng kiểm tra BGP thông thường, hỗ trợ chuyển tuyến dự phòng. Tuy nhiên tốc độ failover thực tế phụ thuộc thiết bị, network topology, cấu hình route và tính năng hỗ trợ trên circuit/VBR/ECR.

Một số cấu hình **VBR failover group** được thiết kế để hội tụ dưới giây trong điều kiện hỗ trợ BFD, nhưng cần **đo thực tế bằng phép thử có kiểm soát**, không lấy mục tiêu sản phẩm làm thời gian đảm bảo cho mọi ứng dụng.

## 8. Kết nối tới nhiều VPC và nhiều region

### 8.1. Một IDC, nhiều VPC trong cùng region

Giả sử doanh nghiệp có các VPC:

| VPC | CIDR | Mục đích |
|---|---|---|
| `vpc-app` | `10.60.0.0/16` | ECS/ACK ứng dụng |
| `vpc-data` | `10.61.0.0/16` | Dịch vụ dữ liệu |
| `vpc-shared` | `10.62.0.0/16` | DNS, bastion, logging |

Dùng **CEN Transit Router** để kết nối VBR vào cùng fabric với các VPC có thể giúp tập trung quản trị route thay vì tạo từng kết nối point-to-point. Nhưng mỗi attachment có route table và chính sách propagation riêng; kết nối tất cả vào một TR **không đồng nghĩa mọi segment phải được truy cập lẫn nhau**.

Mô hình kiến trúc:

~~~mermaid
flowchart LR
    IDC["IDC: 172.20.0.0/16"] --> VBR["Express Connect → VBR"]
    VBR --> TR["CEN Transit Router Singapore"]
    TR --> AP["VPC app: 10.60.0.0/16"]
    TR --> DP["VPC data: 10.61.0.0/16"]
    TR --> SP["VPC shared: 10.62.0.0/16"]
~~~

Nên xác định **bộ prefix được IDC phép nhận** theo nhu cầu nghiệp vụ. Ví dụ IDC chỉ cần đi tới `vpc-app` và `vpc-shared`, không tự động nhận route tới toàn bộ `vpc-data`.

### 8.2. IDC đến VPC ở region khác

Muốn nối IDC Singapore sang VPC ở vùng thứ hai, mô hình có thể gồm:

~~~text
IDC -> Express Connect circuit -> VBR Singapore
    -> TR Singapore
    -> CEN inter-region connection
    -> TR region B
    -> VPC region B
~~~

Với các mô hình sản phẩm khác nhau, loại attachment và route propagation có thể khác. **Kết nối liên vùng cần cấu hình năng lực mạng và phí riêng theo mô hình CEN/TR đang dùng**; không đồng nhất với phí port Express Connect. Kiểm tra vị trí dữ liệu và yêu cầu tuân thủ trước khi tạo đường truyền liên vùng.

### 8.3. Nhiều Alibaba Cloud account

Một số tổ chức giữ hạ tầng mạng ở **network account**, ứng dụng ở **application account** và audit ở **security account**. Khi VBR/ECR/TR và VPC nằm ở các account khác nhau, phải thực hiện **cross-account authorization** theo tài liệu sản phẩm và phân quyền RAM tối thiểu.

Nếu một physical connection dùng chung cho nhiều account, cần thêm chính sách công bằng băng thông và giới hạn route. Sự tồn tại của một đường truyền riêng **không thay thế phân vùng an ninh** giữa application accounts.

## 9. Dự phòng và khả năng sẵn sàng cao

### 9.1. Vì sao một circuit là điểm lỗi đơn?

Một đường truyền duy nhất có thể ngừng hoạt động do đứt cáp, lỗi quang, cổng, router, POP, thay đổi routing hoặc sự cố nhà mạng. Dù Alibaba Cloud có thiết bị dự phòng tại access point, một circuit riêng vẫn có đường đi và hợp đồng vận hành nhất định.

Với ứng dụng quan trọng, cần thiết kế **hai circuit độc lập**:

~~~mermaid
flowchart TB
    IDC["IDC / Hai CPE hoặc router HA"]
    IDC --> A["Carrier A / Circuit A"]
    IDC --> B["Carrier B / Circuit B"]
    A --> PA["Access Point A"]
    B --> PB["Access Point B"]
    PA --> VA["VBR A"]
    PB --> VB["VBR B"]
    VA --> E["ECR hoặc CEN/TR"]
    VB --> E
    E --> VPC["VPC / ứng dụng Alibaba Cloud"]
~~~

**Hai circuit ở hai access point khác nhau** cung cấp ranh giới lỗi tốt hơn hai cổng tại một access point. Nếu có thể, dùng khác nhà mạng và khác tuyến cáp vật lý. Ngoài cloud, phải loại bỏ điểm lỗi đơn ở CPE, switch, điện và firewall tại IDC.

### 9.2. Active/standby và active/active

| Kiến trúc | Cách chạy | Ưu điểm | Điểm cần kiểm tra |
|---|---|---|---|
| **Active/standby** | Một đường ưu tiên; đường còn lại sẵn sàng nhận traffic khi lỗi | Đơn giản trong vận hành, dễ giới hạn tuyến chính | Ưu tiên BGP/route map, khả năng chuyển tuyến, công suất backup |
| **Active/active/ECMP** | Lưu lượng phân phối qua nhiều đường hợp lệ | Tận dụng băng thông, tăng khả năng chịu lỗi | Bất đối xứng, hashing theo flow, stateful firewall, QoS |
| **Dedicated + IPsec VPN dự phòng** | Circuit là đường chính; VPN làm backup nếu thiết kế hỗ trợ | Có kênh đi khác hạ tầng vật lý | Failover phức tạp hơn, latency/băng thông khác biệt, bảo mật/routing |

Khi dùng **VBR failover group**, theo tài liệu Alibaba Cloud, nhóm gồm **hai VBR** ở cùng region, có **BFD**, gắn cùng ECR hoặc CEN, và cần thỏa điều kiện hỗ trợ cụ thể. Đội vận hành phải kiểm chứng chế độ active/standby hoặc load balancing thực sự đã cấu hình.

### 9.3. Kiểm tra failover trước production

Một kịch bản kiểm chứng cần đo và ghi lại:

1. BGP neighbor ở trạng thái ổn định trên cả đường (nếu dùng).
2. Traffic normal đi theo tuyến dự kiến; app có chỉ số latency/error baseline.
3. Được phê duyệt, ngắt một circuit hoặc mô phỏng lỗi từ phía có quyền thao tác trong maintenance window.
4. Kiểm tra BFD/BGP detect Down, route mới được chọn và traffic khôi phục qua đường còn lại.
5. Đo **RTO thực tế**, packet loss và số request thất bại; xác nhận backup đủ bandwidth.
6. Khôi phục circuit và theo dõi trạng thái quay về; kiểm tra có route flapping hoặc luồng TCP bị gián đoạn thêm không.

**Không thử rút cáp/ngắt production circuit chỉ để học lab.** Nếu không có quyền thực thi, sử dụng sơ đồ và bảng route mô phỏng để đánh giá đường đi.

## 10. Bảo mật trên đường truyền riêng

Express Connect **đưa traffic qua đường riêng** nhưng lớp chuyển mạch/định tuyến vẫn phải kiểm soát quyền và vùng tin cậy. Các biện pháp thiết kế:

| Lớp | Kiểm soát | Vì sao |
|---|---|---|
| **Routing** | Prefix allowlist, không quảng bá default route tùy tiện, kiểm soát import/export | Tránh route leak và nối hai mạng ngoài dự kiến |
| **VPC/ECS** | Security group, network ACL, host firewall | Chỉ mở IP/port nghiệp vụ |
| **IDC** | Firewall nội bộ, segment, IDS/IPS khi phù hợp | Hạn chế lateral movement từ môi trường này sang môi trường khác |
| **Encryption** | TLS/mTLS, IPsec overlay hoặc MACsec nếu được hỗ trợ/cấu hình | Đảm bảo bảo mật dữ liệu trên đường truyền |
| **IAM/RAM** | Tách quyền tạo/sửa circuit, VBR, ECR/TR và quyền đọc monitor | Giảm sai sót thay đổi cấu hình |
| **Observability** | ActionTrail, CloudMonitor, log ứng dụng/Network Intelligence Service | Đối chiếu ai đổi route, khi nào xảy ra lỗi |
| **Operations** | Change review, secrets management, định kỳ thử failover | Duy trì khả năng phục hồi và tuân thủ |

### 10.1. MACsec và giới hạn cần hiểu

Alibaba Cloud hỗ trợ **MACsec** cho một số **physical connection/port** đáp ứng điều kiện năng lực. MACsec là mã hóa **Layer 2** theo chuẩn IEEE 802.1AE trên liên kết được hỗ trợ; endpoint cần dùng khóa/cấu hình tương ứng.

Tài liệu MACsec nêu **must-encrypt mode**: nếu việc thương lượng khóa với CPE thất bại, kết nối có thể bị gián đoạn và traffic bị chặn. Trong các điều kiện hiện hành, MACsec cần chọn **khi tạo cổng mới** và không thể bật trực tiếp như một tính năng tùy ý trên mọi port cũ. Cần kiểm tra model CPE, khả năng encryption, bảo quản khóa và quy trình thay đổi.

Ngay cả khi bật MACsec, **TLS/mTLS giữa ứng dụng** vẫn hữu ích để bảo vệ lưu lượng qua toàn bộ các chặng mạng, load balancer hoặc điểm trung gian. Không lấy tính năng mã hóa ở một đoạn circuit làm chứng cứ rằng mọi hop end-to-end đều được bảo vệ.

### 10.2. Ví dụ policy ở tầng ứng dụng

Ứng dụng ECS chỉ cần gọi ERP `172.20.10.20:443`. Chính sách hợp lý:

- Security group phía ECS cho outbound tới IP ERP/port TCP 443 theo mức chi tiết hỗ trợ.
- Firewall ở IDC cho phép inbound từ subnet ứng dụng `10.60.1.0/24` tới IP ERP/port TCP 443.
- DNS nội bộ giải quyết tên ERP đúng IP của IDC.
- TLS server identity được kiểm tra và bảo vệ bằng certificate phù hợp.
- IAM của backend chỉ cấp quyền cloud cần thiết; kết nối riêng không tự biến yêu cầu mạng thành quyền truy cập API Alibaba Cloud.

**Cần cho phép traffic phản hồi tương ứng** theo semantics stateful/stateless của từng thành phần; network ACL hoặc firewall không theo dõi session có thể cần rule chiều về riêng.

## 11. Giám sát hoạt động và truy vết sự cố

### 11.1. Các chỉ số nên theo dõi

| Nguồn quan sát | Thông tin | Phản ứng vận hành |
|---|---|---|
| **Express Connect Console** | Physical connection Port Status/đặc tính port | Phát hiện Down, kiểm tra tiến độ repair |
| **VBR Console** | Trạng thái VBR/route | Phân biệt physical với L3/routing |
| **CloudMonitor** | Băng thông, trạng thái circuit/VBR, cảnh báo theo hỗ trợ | Theo dõi lỗi, saturation và xu hướng |
| **BGP peer/event monitoring** | Peer Up/Down, thay đổi route count | Phát hiện mất route hoặc route leak |
| **ActionTrail** | Ai cập nhật physical connection/VBR/CEN và lúc nào | Xem thay đổi cấu hình trước sự cố |
| **ECS/VPC network telemetry** | Reachability, Flow Log, counters | Điều tra packet có đến ENI không |
| **Ứng dụng** | Error rate, latency, timeout, TLS/DB errors | Đánh giá tác động đến người dùng |
| **Carrier/NOC** | Interface counter, optical levels, carrier ticket | Xử lý lỗi vật lý ngoài Alibaba Cloud |

Cảnh báo chỉ phát sinh khi port `Down` là chưa đủ. Một VBR/BGP session có thể ngừng trao đổi route khi port vật lý vẫn Up; hoặc traffic vẫn được phép nhưng backup bị nghẽn khi failover.

### 11.2. Một bộ ngưỡng vận hành ví dụ

- Cảnh báo **critical** nếu cả hai circuit dự phòng đều mất, hoặc mọi route đến IDC biến mất.
- Cảnh báo **warning** khi BGP peer một đường Down, traffic chỉ còn chạy qua backup.
- Cảnh báo **capacity** khi bandwidth liên tục sát mức giới hạn đã thiết kế, không đợi đến lúc packet drop.
- Theo dõi **BGP flapping**, quá nhiều lần thay đổi route trong một khoảng thời gian.
- Cảnh báo **configuration change** khi route, VBR, ECR hoặc TR bị thay đổi ngoài lịch bảo trì.

Các ngưỡng số cụ thể phải dựa vào baseline thực tế, có tính đến tốc độ cổng, băng thông mua, mùa vụ traffic, chế độ active/standby và RTO mục tiêu.

## 12. Quy trình điều tra: Port Up nhưng ECS không gọi được ERP

**Sự cố giả định:** sau khi carrier xác nhận circuit A Up, ECS `10.60.1.20` gọi `https://erp.internal.example` nhưng bị timeout.

Đừng kết luận “Express Connect hỏng” chỉ từ một HTTP timeout. Đi theo từng lớp:

### Bước 1 — Xác minh DNS và endpoint

Trên ECS được phép kiểm tra:

~~~bash
# Chỉ tra cứu, không thay đổi hệ thống
getent hosts erp.internal.example

# Kiểm thử kết nối ứng dụng có giới hạn thời gian
curl --connect-timeout 5 --max-time 10 -vk https://erp.internal.example/
~~~

`-k` trong ví dụ chỉ phục vụ kiểm tra transport/TLS trong môi trường test, **bỏ `-k` khi kiểm tra chứng chỉ đúng cách ở production**. Nếu DNS trả IP công cộng hoặc IP sai, cần sửa DNS/split-horizon, không chỉnh route Express Connect vô căn cứ.

### Bước 2 — Kiểm tra route ở tất cả thiết bị

| Thiết bị/lớp | Cần thấy |
|---|---|
| ECS/VPC route table | Route `172.20.0.0/16` có next hop hợp lệ về mạng hybrid |
| TR/ECR | Đường đi đến VBR được chọn và được phép phân phối |
| VBR | Route về IDC có next hop/BGP peer hợp lệ |
| CPE | Route ngược `10.60.0.0/16` về circuit/VBR |
| Firewall ở IDC | Cho phép lưu lượng từ subnet ECS đến ERP/port 443 và chiều phản hồi |

**Lỗi thường gặp:** route về IDC có trong bảng BGP của VBR nhưng không được import/propagate sang TR; hoặc IDC nhận route mạng khác nhưng thiếu `10.60.0.0/16`.

### Bước 3 — Kiểm tra peer và liên kết vật lý

Xem port `Up`, BGP `Established`, các prefix nhận/gửi, counters và lỗi vật lý. Trạng thái link và BGP là hai lớp riêng biệt. Nếu BGP không Established, kiểm tra địa chỉ/ASN/MD5/VLAN/mask và firewall cho TCP/179 theo môi trường.

### Bước 4 — Kiểm tra security policy và data plane

Nếu route hai chiều hợp lệ nhưng traffic timeout:

- Kiểm tra security group của ECS, network ACL của vSwitch, host firewall.
- Kiểm tra firewall/NAT ở IDC và liệu địa chỉ nguồn thực tế có bị đổi.
- Đối chiếu VPC Flow Log trên ENI ECS nếu có thu thập, để nhận biết traffic ra vào có bị ACCEPT/REJECT ở điểm quan sát.
- Kiểm tra ERP đang lắng nghe TCP 443, TLS hợp lệ và log ứng dụng trên server IDC.

**Flow Log `ACCEPT` không chứng minh ứng dụng nhận HTTP 200.** Cũng không nên diễn giải không thấy Flow Log là bằng chứng đã drop nếu phạm vi log hoặc khoảng thời gian chưa đúng.

### Bước 5 — Thu thập bằng chứng và xác định chủ sở hữu

Ghi mốc UTC, trạng thái port, circuit/VBR ID, BGP peer, bảng route, số lần lỗi, IP nguồn/đích, ticket carrier và tác động. Phân loại:

- Lỗi **carrier/physical** → xử lý cùng nhà mạng và IDC.
- Lỗi **VBR/BGP/route** → đội mạng cloud và mạng IDC phối hợp.
- Lỗi **SG/NACL/firewall/DNS** → đội sở hữu policy hoặc ứng dụng.
- Lỗi **TLS/API/database** → đội ứng dụng và hệ thống đích.

## 13. Các vấn đề thường gặp và cách cô lập

| Triệu chứng | Nguyên nhân có thể | Bước tiếp theo |
|---|---|---|
| Physical port `Down` | Chưa hoàn tất kích hoạt/thanh toán, lỗi cáp/optical module/carrier | Kiểm tra trạng thái đơn, ticket ISP và tín hiệu cổng |
| Port `Up` nhưng không ping point-to-point | Sai VLAN, IP/mask, interface hoặc thiết bị chặn ICMP | Đối chiếu cấu hình link, peer và counters |
| Không tạo được BGP peer | ASN, peer IP, MD5 hoặc định tuyến TCP/179 sai | Đối chiếu BGP group và cấu hình CPE |
| BGP Established nhưng không có route IDC | CPE không advertise, prefix bị filter | Kiểm tra advertised/received routes, prefix policy |
| Có route VBR nhưng VPC không thấy IDC | Thiếu VBR/VPC attachment, propagation hoặc association TR/ECR | Kiểm tra các route table và trạng thái attachment |
| IDC không trả được traffic về ECS | Thiếu route ngược, firewall hoặc NAT không đúng | Kiểm tra route `10.60.0.0/16` trên CPE, firewall |
| Kết nối một chiều thành công | Asymmetric route, ACL stateless, firewall session | Trace theo hai chiều, đặc biệt khi có 2 circuit |
| Mạng hoạt động nhưng tải lớn bị chậm | Băng thông giới hạn, congestion, MTU, QoS | Quan sát utilization/drop, chạy test có kiểm soát |
| Hai circuit nhưng failover không hoạt động | Cùng failure domain, thiếu BFD/health check hoặc route preference | Kiểm tra path thực, test failover và route selection |
| Region B không truy cập IDC | Chưa có inter-region attachment/capacity hoặc route propagation | Kiểm tra CEN/TR và phí/liên kết liên vùng |
| ERP trả 401/403 | Xác thực ứng dụng, IAM hoặc policy API | Xem log ứng dụng/authorization thay vì thay physical link |

## 14. Thiết kế chi phí và kế hoạch triển khai

Express Connect có các khoản phí ở nhiều tầng. Theo tài liệu billing hiện hành, **đường dedicated có thể phát sinh phí bên thứ ba và phí Alibaba Cloud**, gồm:

| Nhóm phí | Khoản phí cần dự toán | Ai thường thu |
|---|---|---|
| **Đường truyền từ IDC tới POP** | Thuê circuit, kéo cáp, thi công | Carrier/ISP hoặc đối tác |
| **In-building cross-connect** | Kết nối trong IDC/access point, phí rack/đường nội bộ | Data center/third party |
| **Port resource** | Cổng Express Connect theo cấu hình và thời hạn | Alibaba Cloud |
| **Outbound data transfer** | Traffic **từ Alibaba Cloud về IDC** đi qua circuit theo bảng giá | Alibaba Cloud |
| **Hosted service** | Phí chia sẻ/thuê dịch vụ từ NSP, cộng phí cloud áp dụng | Partner/Alibaba Cloud theo hợp đồng |
| **ECR/CEN/TR và liên vùng** | Attachment, xử lý/forwarding, inter-region bandwidth/data transfer theo mô hình | Alibaba Cloud |
| **Giám sát/log** | SLS, CloudMonitor tùy dịch vụ, lưu log | Alibaba Cloud |
| **Dự phòng** | Circuit/port thứ hai, carrier độc lập, CPE phụ | Carrier/Alibaba Cloud/doanh nghiệp |

Không giả định “đường truyền riêng” có nghĩa **truyền dữ liệu miễn phí**, hoặc chỉ có phí một lần khi lắp đặt. Cần kiểm tra bảng giá theo account/region/circuit, chiều traffic, gói thuê và chi phí đối tác.

### Ví dụ lập dự toán không dùng đơn giá giả

\[
C_{\text{month}} \approx
C_{\text{carrier}} +
C_{\text{crossconnect}} +
C_{\text{ports}} +
C_{\text{outbound}} +
C_{\text{ECR/CEN}} +
C_{\text{monitoring}}
\]

Trong đó:

- `C_carrier` và `C_crossconnect` lấy từ hợp đồng nhà mạng/IDC.
- `C_ports` dựa vào tốc độ, số port và chu kỳ thuê.
- `C_outbound` phụ thuộc lượng dữ liệu từ cloud về IDC và đơn giá theo region.
- `C_ECR/CEN` tính thêm chi phí tính năng/đường liên vùng nếu sử dụng.
- `C_monitoring` phụ thuộc lượng log/metric và thời gian lưu.

Để có quyết định chính xác, cần so sánh **TCO 12–36 tháng**, kể cả thời gian triển khai, downtime do sự cố và chi phí dự phòng. Một circuit giá thấp chưa chắc tốt nếu mất nhiều tháng khắc phục khi sự cố hoặc không đủ băng thông khi backup chạy.

### Kế hoạch triển khai theo giai đoạn

1. **Thiết kế:** sơ đồ mạng, IP/CIDR, băng thông, vùng kết nối, routing và bảo mật.
2. **Phê duyệt/mua:** carrier, access point, LOA, SLA, ngân sách và chủ sở hữu.
3. **Provision:** circuit/port, VBR, ECR/TR/CEN, route và permissions.
4. **Kiểm thử:** L1/L2, BGP, route, security, HTTP/TCP, throughput và failover.
5. **Cutover:** chuyển một phần nhỏ traffic, quan sát, có rollback về đường cũ.
6. **Vận hành:** dashboard/alert, ticket carrier, runbook, capacity/chi phí và định kỳ review.

## 15. Thực hành thiết kế: kết nối hybrid hai đường

**Tình huống:** hệ thống đơn hàng đang chạy ECS trong VPC Singapore `10.60.0.0/16`, ERP tại IDC `172.20.0.0/16`. Dịch vụ phải dùng kết nối riêng, khôi phục được nếu một circuit lỗi và không cho phép toàn bộ máy IDC truy cập tự do vào mọi ECS.

### Phần A — Hoàn thành bảng địa chỉ và topology

Sử dụng thông số giả lập:

| Thành phần | Circuit A | Circuit B |
|---|---|---|
| Carrier | ISP A | ISP B |
| Access point | POP A | POP B, khác POP A |
| VBR | VBR A | VBR B |
| VLAN | `101` | `102` |
| Link subnet | `172.31.255.0/30` | `172.31.255.4/30` |
| VBR IP | `172.31.255.1` | `172.31.255.5` |
| CPE IP | `172.31.255.2` | `172.31.255.6` |
| VBR ASN | `45104` | `45104` |
| CPE ASN | `65010` | `65010` |
| Mode | Active | Standby |

Vẽ sơ đồ **IDC → 2 CPE/circuit → 2 VBR → ECR hoặc TR → VPC → ECS**. Nếu chỉ có một router IDC, ghi rõ **single point of failure** còn tồn tại.

### Phần B — Đề xuất bảng route

| Nơi xét route | Destination | Next hop / cách nhận route | Kỳ vọng |
|---|---|---|---|
| CPE A | `10.60.0.0/16` | BGP qua VBR A | Ưu tiên đường A |
| CPE B | `10.60.0.0/16` | BGP qua VBR B | Dự phòng |
| VBR A | `172.20.0.0/16` | BGP từ CPE A | Được chuyển đến TR/ECR |
| VBR B | `172.20.0.0/16` | BGP từ CPE B | Backup route |
| VPC/TR | `172.20.0.0/16` | VBR/attachment hợp lệ | ECS gửi được sang IDC |
| IDC firewall | `10.60.0.0/16` | Đúng route từ CPE | Cho phép phản hồi |

Lưu ý đây là **mô hình logic**: nơi thiết lập route, association, propagation và preference cụ thể phụ thuộc chế độ ECR/CEN/TR. Không áp cùng một bảng route vào mọi thành phần mà không đối chiếu tài liệu.

### Phần C — Viết checklist kiểm thử

Với hai tình huống, ghi **dự kiến và bằng chứng sẽ thu thập**:

**Tình huống 1: hoạt động bình thường.** Port A/B Up, BGP A/B Established, ECS truy cập `172.20.10.20:443` thành công, route A được ưu tiên, monitoring không có cảnh báo.

**Tình huống 2: circuit A lỗi.** BFD/BGP và monitoring báo lỗi đường A; route chuyển sang B, ứng dụng có thể bị gián đoạn ngắn nhưng khôi phục theo mục tiêu RTO. Kiểm tra backup đủ throughput, route chiều về cũng chuyển và firewall cho phép.

Điền kết quả:

| Hạng mục kiểm thử | Kết quả mong đợi | Quan sát thực tế / bằng chứng |
|---|---|---|
| Port A và B | `Up` trước thử | … |
| BGP peer A và B | `Established` | … |
| BGP advertised/received routes | Chỉ đúng prefix cho phép | … |
| ECS → ERP TCP 443 | Kết nối thành công | … |
| Circuit A down | Đường B nhận traffic | … |
| RTO khi failover | Trong mục tiêu thiết kế | … |
| Security group/firewall | Chặn các cổng ngoài allowlist | … |
| Alert và ActionTrail | Có trạng thái thay đổi/record liên quan | … |
| Chi phí dự toán | Có port/carrier/outbound/CEN | … |

### Phần D — Câu hỏi phân tích

1. Tại sao hai circuit cùng nhà mạng và cùng một access point có thể vẫn là một điểm lỗi chung?
2. Vì sao chỉ route `172.20.0.0/16` ở VPC mà không có route `10.60.0.0/16` ở CPE sẽ gây timeout?
3. Port `Up` và BGP `Established` đã đủ để kết luận ứng dụng ERP hoạt động chưa?
4. Một CPE nhận quá nhiều prefix không nằm trong thiết kế: nên kiểm tra policy nào?
5. Đường chính 1 Gbps, đường dự phòng 200 Mbps, traffic peak 650 Mbps: khi failover có thể xảy ra điều gì?
6. Vì sao traffic Express Connect dedicated vẫn cần TLS hoặc mã hóa phù hợp?
7. Nếu IDC Singapore truy cập VPC tại một region khác, cần thêm những thành phần và chi phí nào?
8. Khi API trả 403 dù TCP kết nối tốt, lớp nào cần kiểm tra tiếp?

**Tiêu chí hoàn thành:** bài lab có sơ đồ hai đường độc lập, CIDR không chồng lấp, mô tả rõ routing hai chiều, quyền truy cập giới hạn, phép thử failover đo được và bảng dự toán tất cả thành phần chính.

## 16. Các ngộ nhận cần tránh

| Ngộ nhận | Thực tế |
|---|---|
| “Express Connect là VPN qua Internet.” | Express Connect sử dụng circuit riêng; IPsec VPN là một giải pháp tunnel khác. |
| “Port Up nghĩa là ECS kết nối được IDC.” | Còn cần VLAN, IP, VBR, route hai chiều, firewall và ứng dụng. |
| “Private link thì luôn được mã hóa.” | Mã hóa cần cấu hình TLS/IPsec/MACsec nếu kiến trúc yêu cầu. |
| “Một VBR chính là VPC.” | VBR là router biên của circuit; VPC là mạng tài nguyên cloud. |
| “BGP Established nghĩa là prefix đã đi vào VPC.” | Route còn cần được phép quảng bá/nhận, install và propagate qua TR/ECR. |
| “Hai port là tự động HA.” | Cần đường đi độc lập, health check, route preference, capacity backup và kiểm thử. |
| “Đường thuê riêng có băng thông vô hạn.” | Còn giới hạn port, VBR, CEN/TR, QoS và contract carrier. |
| “Kết nối một region sẽ tự kết nối mọi region.” | Kết nối liên vùng cần attachment/routing và phí riêng theo cấu hình. |
| “Dùng riêng đường truyền là đủ để cho mọi subnet truy cập.” | Security group/firewall, phân quyền và phân vùng mạng vẫn cần thiết. |
| “Xóa circuit là hết mọi khoản phí ngay.” | Phải kiểm tra trạng thái port subscription, hợp đồng carrier và dịch vụ liên quan. |

## 17. Tài liệu chính thức và ứng dụng tiếp theo

**Nguồn Alibaba Cloud để đối chiếu khi triển khai thực tế:**

- [What is Express Connect](https://www.alibabacloud.com/help/en/express-connect/product-overview/what-is-express-connect/): vai trò của physical connection, VBR và ECR trong mạng hybrid.
- [Physical Connection](https://www.alibabacloud.com/help/en/express-connect/user-guide/what-is-a-physical-connection/): dedicated connection và hosted connection.
- [Dedicated connection provisioning process](https://www.alibabacloud.com/help/en/express-connect/user-guide/process-of-creating-a-dedicated-physical-connection/): đăng ký port, LOA, phối hợp carrier, nghiệm thu và tạo VBR.
- [Create and manage VBRs](https://www.alibabacloud.com/help/en/express-connect/user-guide/create-and-manage-a-vbr): VLAN, IP gateway, VBR routing.
- [Configure and manage BGP](https://www.alibabacloud.com/help/en/express-connect/user-guide/configure-and-manage-bgp): ASN, peer, cấu hình BGP.
- [Connect to a VPC](https://www.alibabacloud.com/help/en/express-connect/user-guide/connect-to-a-vpc): kết nối VBR, CEN và VPC.
- [Create and manage ECR](https://www.alibabacloud.com/help/en/express-connect/user-guide/create-and-manage-the-leased-line-gateway-ecr): kết nối qua Express Connect Router và điều kiện ASN.
- [Active/standby Express Connect circuits](https://www.alibabacloud.com/help/en/express-connect/use-cases/create-active-or-standby-physical-connections): mô hình hai circuit và failover.
- [Configure a VBR failover group](https://www.alibabacloud.com/help/en/express-connect/user-guide/configure-a-failover-group): BFD, điều kiện nhóm VBR, quy trình cấu hình.
- [MACsec](https://www.alibabacloud.com/help/en/express-connect/user-guide/macsec): mã hóa Layer 2 và hạn chế.
- [Billing overview](https://www.alibabacloud.com/help/en/express-connect/product-overview/billing-overview/): cước nhà mạng, port và outbound data transfer.
- [Monitor and create alerts for physical connections](https://www.alibabacloud.com/help/en/express-connect/user-guide/monitoring-and-alerting-for-connections-over-express-connect-circuits): giám sát port và cảnh báo.

Express Connect là nền tảng của nhiều kiến trúc **hybrid cloud** và **liên vùng**: IDC có thể trao đổi với ECS/ACK và dịch vụ dữ liệu trên VPC, trong khi CEN/TR/ECR phục vụ việc phân phối route, mở rộng nhiều VPC, account hoặc region. Khi đưa hệ thống thật vào vận hành, hãy luôn xác nhận **địa chỉ và route hai chiều, quyền truy cập, nguồn mã hóa, tính độc lập của đường dự phòng, monitoring và chi phí**. Các thông số sản phẩm, quota, phí và tính năng thay đổi theo region và thời điểm, nên dùng tài liệu chính thức và Console để kiểm tra trước khi mua hoặc cutover.

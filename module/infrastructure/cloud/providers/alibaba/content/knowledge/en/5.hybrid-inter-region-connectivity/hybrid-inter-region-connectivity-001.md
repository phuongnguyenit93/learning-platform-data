# Lựa chọn VPC Peering, CEN, VPN Gateway và Express Connect trên Alibaba Cloud

## 1. Bối cảnh và mục tiêu học tập

Ứng dụng trên Alibaba Cloud hiếm khi chỉ hoạt động trong một VPC duy nhất. Khi doanh nghiệp có VPC Production, VPC Development, dịch vụ dùng chung, nhiều Region hoặc trung tâm dữ liệu tại văn phòng, kiến trúc sư phải chọn cách kết nối phù hợp. Một kết nối sai có thể dẫn đến định tuyến khó kiểm soát, đường truyền không ổn định, bề mặt tấn công rộng hoặc chi phí liên vùng tăng mạnh.

Trong chương **Kết nối lai và liên vùng** của module **CLOUD_PROVIDERS_ALIBABA**, ta so sánh bốn lựa chọn quan trọng:

1. **VPC Peering Connection:** kết nối trực tiếp hai VPC qua mạng riêng của Alibaba Cloud.
2. **Cloud Enterprise Network (CEN):** nền tảng kết nối nhiều mạng dựa trên **Transit Router (TR)** và quản lý định tuyến tập trung.
3. **VPN Gateway / IPsec-VPN:** đường hầm VPN mã hóa, thường dùng kết nối site-to-site giữa trung tâm dữ liệu và cloud; IPsec cũng có chế độ gắn trực tiếp vào TR.
4. **Express Connect:** kết nối riêng qua mạch vật lý giữa mạng doanh nghiệp và điểm truy cập Alibaba Cloud, kết hợp các thành phần như Virtual Border Router (VBR), Express Connect Router (ECR) hoặc TR tùy kiến trúc.

Sau bài này, người học có thể chọn dịch vụ dựa trên topology, số lượng VPC, số Region, thông lượng, độ trễ, mã hóa, HA, vận hành và ngân sách; giải thích đường đi gói tin; lập bảng CIDR/route; và thiết kế mạng hybrid phục vụ ECS, OSS, RDS, ACK, serverless và hệ thống sự kiện.

**Nguyên tắc nền tảng:** Có kết nối ở lớp mạng không đồng nghĩa ứng dụng tự truy cập được. Đường đi còn chịu tác động từ routing hai chiều, Security Group, Network ACL, firewall, DNS, IAM và chính sách riêng của dịch vụ đích.

## 2. Phân loại nhu cầu trước khi chọn công nghệ

Một cách khởi đầu là xác định **hai đầu kết nối** và mức độ phức tạp của mạng.

| Nhu cầu | Ví dụ | Phương án đáng cân nhắc |
| --- | --- | --- |
| Hai VPC giao tiếp riêng, cùng Region | VPC ứng dụng gọi API nội bộ ở VPC dùng chung | VPC Peering |
| Hai VPC khác Region | Production ở hai Region đồng bộ dịch vụ riêng | VPC Peering liên Region hoặc CEN |
| Nhiều VPC, nhiều đơn vị, cần kết nối có quy tắc | Production, Analytics, Security, Shared Services | CEN với Transit Router |
| Một chi nhánh/trung tâm dữ liệu kết nối cloud qua Internet | Văn phòng truy cập ứng dụng private | IPsec-VPN qua VPN Gateway hoặc TR |
| Nhiều VPC phải tiếp cận cùng mạng on-prem | Dữ liệu tại IDC cung cấp cho nhiều VPC/Region | IPsec-VPN gắn TR + CEN, hoặc Express Connect + CEN/ECR |
| Lưu lượng hybrid lớn, ổn định, dự báo được | Đồng bộ dữ liệu lớn và giao dịch có yêu cầu ổn định | Express Connect, có thể bổ sung VPN dự phòng |

Đừng đánh đồng các trục lựa chọn: **VPC Peering/CEN** chủ yếu giải bài toán kết nối các mạng cloud; **VPN/Express Connect** giải bài toán đường vào Alibaba Cloud từ một mạng bên ngoài. Chúng có thể kết hợp: Express Connect đưa IDC vào cloud; CEN tiếp tục phân phối tuyến đến nhiều VPC.

## 3. VPC Peering: kết nối trực tiếp hai VPC

### 3.1. Cách hoạt động

Theo tài liệu Alibaba Cloud, VPC peering hỗ trợ **cùng tài khoản hoặc khác tài khoản**, **cùng Region hoặc khác Region**. Hai VPC mặc định tách biệt; sau khi tạo peering, cần cấu hình route đi và về để tài nguyên giao tiếp bằng địa chỉ IP private.

```text
VPC A 10.10.0.0/16                  VPC B 10.20.0.0/16
┌─────────────────┐                ┌─────────────────┐
│ ECS A           │                │ API B           │
│ Route:          │                │ Route:          │
│ 10.20.0.0/16    │                │ 10.10.0.0/16    │
│   → Peering AB  │<-- Peering --> │   → Peering BA  │
└─────────────────┘                └─────────────────┘
```

Nếu khác tài khoản, chủ sở hữu VPC bên nhận cần chấp nhận yêu cầu peering theo quy trình console/API. Route phải được thiết lập trên những route table áp dụng cho các vSwitch chứa workload. Sau đó kiểm tra Security Group/ACL, quyền ứng dụng và DNS ở cả hai đầu.

### 3.2. Đặc điểm quyết định

- **Point-to-point:** kết nối trực tiếp hai VPC; dễ hiểu và phù hợp topology nhỏ.
- **Không định tuyến chuyển tiếp (non-transitive):** nếu A peering với B và B peering với C, A **không** mặc nhiên đi tới C qua B. Muốn A–C kết nối bằng peering, phải thiết lập kết nối A–C riêng cùng các route cần thiết.
- **Không chồng lấn CIDR:** hai VPC được peering phải có dải CIDR phù hợp, không trùng nhau; cần xét cả CIDR phụ và dải dự kiến mở rộng theo khả năng sản phẩm hỗ trợ.
- **Không tự mở port:** connectivity private vẫn cần chính sách mạng cho từng workload.
- **Chi phí phụ thuộc vị trí:** theo tài liệu hiện hành, kết nối/trao đổi dữ liệu trong cùng Region có cách tính khác liên Region; traffic qua Region có thể chịu phí truyền dữ liệu. Luôn kiểm tra biểu phí/CDT tại thời điểm triển khai.

### 3.3. Khi nào nên dùng?

Chọn peering khi có **ít VPC**, mối quan hệ giao tiếp ít thay đổi, không cần kết nối chuyển tiếp và muốn cấu hình dễ kiểm soát. Ví dụ một VPC ứng dụng đọc một dịch vụ nội bộ đặt trong VPC khác cùng Region.

Nếu có (n) VPC và muốn mọi cặp đều kết nối trực tiếp, số kết nối đầy đủ là (n(n-1)/2). Với 2 VPC là 1 kết nối; 5 VPC là 10; 10 VPC là 45. Khi số VPC tăng, khối lượng cấu hình peering/route và xử lý sự cố tăng nhanh. Đây là dấu hiệu nên cân nhắc CEN.

### 3.4. Những lỗi thường gặp

- Tạo peering nhưng quên route chiều về.
- Nhầm route table của vSwitch nguồn/đích hoặc dùng đích CIDR sai.
- Hai VPC có CIDR trùng nhau nên không thể xây dựng đường đi rõ ràng.
- Giả định B là mạng trung chuyển giữa A và C dù peering không có tính transitive.
- Route đã thông nhưng Security Group, Network ACL hoặc firewall ứng dụng chặn lưu lượng.

## 4. CEN: kết nối quy mô lớn qua Transit Router

### 4.1. Thành phần của CEN

**Cloud Enterprise Network** cung cấp khả năng kết nối private giữa nhiều VPC, giữa các Region, và từ cloud đến on-premises qua các network attachment phù hợp. Trong mô hình hiện hành:

1. **CEN Instance** là phạm vi quản lý mạng doanh nghiệp.
2. **Transit Router (TR)** là thành phần định tuyến trong một Region, nhận attachment từ các network instance được hỗ trợ.
3. **Network Instance Connection/Attachment** kết nối VPC, VBR, ECR, IPsec-VPN hoặc loại mạng khác với TR khi Region/edition cho phép.
4. **Inter-region Connection** nối TR ở hai Region và có cấu hình băng thông/tính phí tương ứng.
5. **TR Route Table, association, route learning/propagation** kiểm soát mạng nào được nhìn thấy và có thể đi đến mạng nào.

```mermaid
flowchart LR
    subgraph R1["Region A"]
       VA["VPC Apps\n10.10.0.0/16"]
       VS["VPC Shared\n10.11.0.0/16"]
       TA["Transit Router A"]
       VA --- TA
       VS --- TA
    end
    subgraph R2["Region B"]
       VB["VPC Analytics\n10.20.0.0/16"]
       TB["Transit Router B"]
       TB --- VB
    end
    TA <-->|"Inter-region connection"| TB
```

Mỗi attachment và kết nối liên Region phải có route phù hợp. Sơ đồ không khẳng định mọi VPC sẽ tự thông nhau sau khi attach; kết quả phụ thuộc association, route learning, propagation, route policy và các giới hạn bảo mật. TR có bảng định tuyến hệ thống và, với edition hỗ trợ, có thể dùng bảng định tuyến tùy chỉnh để cô lập nhóm mạng.

### 4.2. Tại sao hub-and-spoke hữu ích?

Khi có nhiều VPC, CEN giúp giảm số liên kết logic phải quản lý bằng cách cho các mạng cùng kết nối vào TR theo mô hình hub-and-spoke. Một doanh nghiệp có thể có các nhóm `Production`, `NonProduction`, `Security` và `Shared Services` mà không bắt buộc tạo peering cho mọi cặp.

Tuy nhiên, **một hub kết nối không có nghĩa mọi spoke được giao tiếp tự do**. Kiến trúc tốt phải có quy tắc phân đoạn; chẳng hạn Dev chỉ được truy cập công cụ kiểm thử ở Shared Services nhưng không có route đến database Production.

| Thao tác CEN | Mục đích | Cần kiểm tra |
| --- | --- | --- |
| Attach VPC vào TR | Đưa mạng VPC vào miền kết nối | Đúng account, Region, vSwitch/subnet theo yêu cầu attachment |
| Associate attachment với route table | Xác định bảng tuyến dùng để chuyển tiếp traffic đến | Không gắn nhầm bảng route của nhóm nhạy cảm |
| Route learning/propagation | Nhận hoặc quảng bá CIDR giữa các thành phần | Không lan truyền prefix không được phép |
| Inter-region connection | Kết nối TR khác Region | Băng thông, quota, loại đường truyền, route hai chiều |
| Routing policy/segmentation | Cho phép hoặc hạn chế đường đi và kiểm soát quảng bá | Test cả đường đi hợp lệ và đường phải bị chặn |
| Monitoring/logging | Quan sát trạng thái, lỗi, công suất và biến động tuyến | Cảnh báo đúng team và dữ liệu đủ để điều tra |

Alibaba Cloud có các phiên bản/edition Transit Router với khả năng và vùng hỗ trợ khác nhau. **Enterprise Edition** phù hợp thiết kế cần route table tùy chỉnh và quản trị định tuyến nâng cao; phải kiểm tra edition đang có, khu vực triển khai, giới hạn attachment và yêu cầu vSwitch trước khi cấu hình.

### 4.3. CEN liên vùng

Để VPC ở hai Region giao tiếp qua CEN, thiết kế chung là:

```text
VPC A -> TR Region A -> Inter-region connection -> TR Region B -> VPC B
```

Cần có TR ở mỗi Region, attachment VPC ở hai phía, kết nối liên Region và route đạt yêu cầu. Dữ liệu đi qua mạng riêng theo khả năng dịch vụ; **CEN không tự tạo bản sao RDS, OSS, session hay dữ liệu ứng dụng**. Nếu cần DR, phải cấu hình replication, backup và chuyển lưu lượng của từng dịch vụ.

Chi phí thường có nhiều thành phần: attachment/kết nối trong Region, xử lý lưu lượng, và băng thông hoặc truyền dữ liệu liên Region tùy chế độ tính phí. Không chỉ so giá số kết nối mà bỏ qua volume dữ liệu thực tế.

### 4.4. Khi nào nên dùng?

CEN phù hợp khi:

- Có nhiều VPC, nhiều tài khoản hoặc nhiều Region; topology thay đổi thường xuyên.
- Có mạng dùng chung và cần cô lập các nhóm ứng dụng bằng bảng route/chính sách.
- Muốn kết nối tập trung với IDC qua VPN hoặc Express Connect, sau đó chuyển tiếp có kiểm soát đến nhiều VPC.
- Cần quản trị và quan sát route tập trung thay vì nhiều đường peering điểm-điểm.

Đổi lại, cần kỹ năng vận hành bảng tuyến TR, propagation, quyền cross-account, quota và chi phí. Một lỗi route ở hub có thể tác động nhiều workload; phải review kỹ và triển khai theo phạm vi hẹp.

## 5. VPN Gateway và IPsec-VPN: kết nối mã hóa với mạng ngoài

### 5.1. Bản chất của IPsec-VPN

IPsec-VPN tạo đường hầm mã hóa giữa thiết bị gateway của doanh nghiệp (**Customer Gateway**) và đầu kết nối ở Alibaba Cloud. Đây là cách thông dụng để nối data center hoặc văn phòng với VPC qua mạng Internet hoặc môi trường đường truyền mà chế độ IPsec hỗ trợ.

```text
Office / IDC 172.16.0.0/16
        |
  Customer Gateway
        |
   IPsec tunnels (IKE/IPsec, mã hóa)
        |
  Alibaba Cloud gateway / TR
        |
  VPC 10.10.0.0/16
```

Phải thống nhất tham số IKE/IPsec, khóa xác thực, địa chỉ peer, thuật toán và chế độ định tuyến. Ở hai đầu còn cần route tới CIDR bên kia, policy/firewall phù hợp, mạng Internet và thiết bị on-prem đủ khả năng vận hành.

### 5.2. Phân biệt hai chế độ gắn IPsec

Trong tài liệu hiện hành, IPsec-VPN của Alibaba Cloud có hai kiểu gắn kết chính, tránh coi chúng là một:

| Đặc điểm | IPsec gắn **VPN Gateway** | IPsec gắn **Transit Router** |
| --- | --- | --- |
| Điểm kết nối cloud | Một VPN Gateway instance gắn với VPC | IPsec connection trực tiếp gắn vào TR, **không cần tạo VPN Gateway instance** |
| Tình huống phù hợp | IDC tới một VPC hoặc topology tương đối gọn | IDC cần đến nhiều VPC, có CEN/route policy |
| Dual-tunnel hiện hành | Chủ động/dự phòng (active-standby) | Hai tunnel hoạt động theo ECMP khi đủ điều kiện |
| Điều phối route | Theo mô hình VPN Gateway, route và cấu hình tunnel liên quan | Qua TR route table/association/propagation và cấu hình IPsec |
| Tính năng/giới hạn | Phụ thuộc Standard/Enhanced và Region | Phụ thuộc Enterprise TR, Region và tính năng hỗ trợ |

Với VPN Gateway dual-tunnel, một đường thường mang lưu lượng và đường còn lại dự phòng. Với IPsec gắn TR dual-tunnel, hai đường có thể cùng mang lưu lượng ECMP; khi một đường lỗi, đường kia tiếp nhận theo khả năng định tuyến. **Cả hai tunnel phải được cấu hình và hoạt động** mới tận dụng khả năng dự phòng. Một số tài nguyên VPN cũ có mô hình single-tunnel và cần kế hoạch nâng cấp.

Khi Region có nhiều AZ, hai tunnel được thiết kế phân bố đa AZ theo chế độ hỗ trợ; nhưng độ sẵn sàng end-to-end vẫn phụ thuộc đường truyền Internet, Customer Gateway, ISP và thiết bị mạng on-prem.

### 5.3. Static routes và BGP

Với mạng nhỏ, static routing có thể đủ: định nghĩa CIDR tại mỗi đầu và trỏ đến VPN connection phù hợp. Khi nhiều prefix hoặc cần failover động, cân nhắc BGP nếu edition và chế độ VPN hỗ trợ. BGP không tự thay thế việc rà soát prefix; cần kiểm soát những mạng nào được quảng bá và mức ưu tiên đường đi để tránh routing loop hoặc nhận nhầm tuyến.

Ví dụ yêu cầu kết nối:

```yaml
# Hồ sơ thiết kế, không phải cấu hình API hay file dùng để triển khai
on_prem_cidr: 172.16.0.0/16
cloud_vpc_cidr: 10.10.0.0/16
connectivity: ipsec-vpn
cloud_attachment_mode: transit-router
routing: bgp-if-supported
security:
  - "Use approved IKE/IPsec algorithms and protect shared keys"
  - "Restrict traffic to approved destination ports and networks"
availability:
  - "Configure and test both tunnels"
  - "Check on-prem gateway and ISP redundancy"
```

Mẫu chỉ để ghi yêu cầu. Cấu hình thật phải theo đúng console/API của IPsec-VPN, và không nên đưa pre-shared key vào tài liệu hoặc mã nguồn.

### 5.4. Ưu và nhược điểm

IPsec-VPN triển khai linh hoạt, thường phù hợp làm kết nối ban đầu, kết nối chi nhánh hoặc phương án dự phòng cho đường riêng. Bù lại, khi chạy qua Internet, **độ trễ, jitter, packet loss và chất lượng ISP** khó bảo đảm như mạch riêng. Băng thông còn chịu ảnh hưởng của thiết bị mã hóa, thông số dịch vụ, số tunnel, overhead và đường truyền tại hai đầu.

Nếu yêu cầu là **mã hóa**, IPsec cung cấp cơ chế mã hóa tunnel. Nếu yêu cầu là **đường truyền riêng ổn định, thông lượng lớn**, xem xét Express Connect; hai yêu cầu này khác nhau và có thể cùng tồn tại.

## 6. Express Connect: kết nối riêng cho hệ thống hybrid

### 6.1. Cấu trúc kết nối

**Express Connect** cung cấp kết nối riêng qua hạ tầng đường truyền giữa on-premises và Alibaba Cloud, tránh đưa lưu lượng của mạch riêng qua đường Internet công cộng. Các thành phần quan trọng trong tài liệu hiện hành:

- **Express Connect Circuit / Physical Connection:** mạch/kết nối vật lý đến điểm truy cập của Alibaba Cloud.
- **Access Point:** vị trí đặt thiết bị truy nhập do Alibaba Cloud hỗ trợ; phải chọn theo Region, nhà mạng, vị trí và yêu cầu cổng.
- **Virtual Border Router (VBR):** thành phần định tuyến biên ở phía cloud gắn với physical connection.
- **Express Connect Router (ECR)** hoặc **CEN Transit Router**: thành phần có thể được kết hợp để tiếp tục nối mạng on-prem tới các VPC theo topology được dịch vụ hỗ trợ.

```text
On-prem IDC 172.16.0.0/16
     |
Customer Router (BGP / route)
     |
Private physical circuit (carrier / colocated link)
     |
Alibaba Cloud Express Connect access point
     |
VBR ---- ECR / TR (tùy kiến trúc)
               |
       VPC A / VPC B / liên Region qua CEN
```

Express Connect hỗ trợ thiết kế đường truyền tốc độ cao, độ trễ ổn định hơn phương án Internet thông thường và phù hợp hệ thống hybrid thường trực. Tuy vậy, **đường riêng không mặc định đồng nghĩa dữ liệu được mã hóa end-to-end**. Nếu yêu cầu bảo mật đòi hỏi mã hóa trên đường truyền, hãy áp dụng TLS/HTTPS hoặc cơ chế mã hóa phù hợp ở lớp ứng dụng/mạng.

### 6.2. Thiết kế định tuyến và dự phòng

Khi có mạch riêng, team network thường phải phối hợp địa chỉ kết nối, BGP/ASN hoặc routing được hỗ trợ, cấu hình cổng, VLAN và đường đi đến VBR/ECR/TR. Các chi tiết này phụ thuộc loại circuit, nhà mạng và Region.

Đối với hệ thống quan trọng, một circuit duy nhất vẫn là điểm lỗi đơn lẻ. Cân nhắc:

1. Hai đường vật lý khác nhau, có khả năng đi qua thiết bị/access point/nhà mạng độc lập nếu khả thi.
2. Hai Customer Router và nguồn điện/port dự phòng.
3. BGP và quy tắc route preference/failover được thiết kế, thử nghiệm rõ.
4. IPsec-VPN làm kết nối dự phòng hoặc dùng đường riêng thứ hai, với băng thông đủ duy trì dịch vụ tối thiểu.
5. Giám sát trạng thái circuit, BGP, packet loss, độ trễ, thông lượng và tuyến thực tế.

Phải lập test failover thực tế: ngắt một circuit trong môi trường được phép và kiểm tra gói tin có chuyển sang đường còn lại, thời gian hội tụ, bảo mật và băng thông đạt mục tiêu không.

### 6.3. Khi nào chọn Express Connect?

Phù hợp khi IDC và cloud trao đổi dữ liệu thường xuyên, lưu lượng lớn/ổn định, có yêu cầu độ trễ thấp và quy trình mạng doanh nghiệp sẵn có. Đổi lại, chi phí và thời gian triển khai thường bao gồm cả dịch vụ cloud, phần cứng/cổng, mạch nhà mạng, phí đường truyền và quản trị vận hành. Không phải kết nối thử nghiệm một lần cũng cần đường vật lý riêng.

## 7. Bảng so sánh bốn lựa chọn

| Tiêu chí | VPC Peering | CEN + TR | IPsec-VPN | Express Connect |
| --- | --- | --- | --- | --- |
| Đối tượng chủ yếu | VPC ↔ VPC | Nhiều VPC/mạng, nhiều Region, hybrid | IDC/chi nhánh ↔ cloud | IDC ↔ cloud qua mạch riêng |
| Kết nối cùng Region | Có | Có | Có, theo topology | Có khi gắn đến VPC/TR phù hợp |
| Kết nối liên Region | Có | Có, qua inter-region connection | Có thể kết hợp TR/CEN để tới Region khác | Có thể kết hợp TR/CEN để tới Region khác |
| Truyền tuyến qua trung gian | Không qua peering | Có theo route/attachment được phép | Qua cloud attachment và routing được thiết kế | Qua ECR/TR/CEN khi cấu hình |
| Phụ thuộc Internet công cộng cho data path | Không theo mô hình peering private | Không theo mô hình mạng private CEN | Thường có với IPsec public; một số chế độ private được hỗ trợ | Không, dùng mạch riêng |
| Mã hóa sẵn theo cơ chế được mô tả | Không mặc định là VPN mã hóa | Không mặc định là VPN mã hóa | Có, qua IKE/IPsec | Mạch riêng không mặc định cung cấp mã hóa đầu cuối |
| Tập trung quản lý routing | Ít, các cặp VPC | Cao, qua TR route table/policy | Tùy gắn VPN Gateway hay TR | Qua các router kết hợp |
| Phù hợp topology | Nhỏ, ít thay đổi | Lớn, phức tạp, mở rộng | Một/nhiều điểm hybrid cần tunnel bảo mật | Hybrid lưu lượng lớn, ổn định |
| Chi phí nổi bật | Truyền dữ liệu liên Region nếu có | Kết nối, xử lý lưu lượng, liên Region | Gateway/IPsec, băng thông và dữ liệu | Circuit, cổng, nhà mạng, các thành phần router |

**Lưu ý đọc bảng:** đây là so sánh vai trò kiến trúc. Chi tiết về kết nối cross-account, số VPC tối đa, băng thông, loại mã hóa, Region hỗ trợ và biểu phí khác nhau theo edition, thời điểm, thị trường và điều kiện dịch vụ. Không dùng bảng này thay cho tra cứu quota và bảng giá hiện hành.

## 8. Cây quyết định lựa chọn

```mermaid
flowchart TD
    A["Cần kết nối những mạng nào?"] --> B{"Có IDC / chi nhánh on-prem?"}
    B -->|Không| C{"Chỉ vài VPC, topology đơn giản?"}
    C -->|Có| P["Cân nhắc VPC Peering"]
    C -->|Không| N["Cân nhắc CEN + Transit Router"]
    B -->|Có| D{"Cần mạch riêng ổn định / lưu lượng lớn?"}
    D -->|Có| E["Cân nhắc Express Connect"]
    D -->|Không| V["Cân nhắc IPsec-VPN"]
    E --> F{"IDC phải đi tới nhiều VPC/Region?"}
    V --> F
    F -->|Có| H["Bổ sung CEN / TR theo topology"]
    F -->|Không| G["Kiểm tra route, HA, security và chi phí"]
    H --> G
    P --> G
    N --> G
```

Sơ đồ gợi ý **lựa chọn ban đầu**, không có ý nghĩa thay thế thiết kế chi tiết. Ví dụ một công ty ít VPC nhưng có yêu cầu quản trị route nghiêm ngặt vẫn có thể chọn CEN; một công ty có Express Connect vẫn có thể dùng IPsec-VPN làm dự phòng.

## 9. Các kiến trúc tham khảo

### 9.1. Hai VPC cần kết nối trực tiếp

**Bối cảnh:** Production `10.10.0.0/16`, Shared Services `10.20.0.0/16`, cùng Region. Production cần gọi API nội bộ tại Shared Services.

**Chọn:** VPC Peering.

**Cấu hình logic:**

```text
VPC-Prod route table:
  Destination 10.20.0.0/16 -> VPC Peering Connection

VPC-Shared route table:
  Destination 10.10.0.0/16 -> VPC Peering Connection

Security controls:
  Shared API 10.20.1.10:443 chỉ nhận từ nguồn Production được duyệt
  Các cổng và máy chủ còn lại giữ bị chặn theo chính sách
```

Hai VPC phải dùng CIDR không chồng; cả route đi/về và Network ACL/Security Group đều hợp lệ. Không cần CEN cho topology đơn giản nếu peering đáp ứng yêu cầu.

### 9.2. Nhiều VPC qua hai Region

**Bối cảnh:** Region A có `Prod-App 10.10.0.0/16`, `Security 10.11.0.0/16`; Region B có `Analytics 10.20.0.0/16`, `Shared-Tools 10.21.0.0/16`.

**Chọn:** CEN, TR tại mỗi Region và inter-region connection.

**Thiết kế routing:** cho Prod-App gửi dữ liệu tổng hợp đến Analytics trên cổng được duyệt; Security được đọc dữ liệu log từ các VPC; Dev/Shared-Tools không có route trực tiếp đến cơ sở dữ liệu nhạy cảm của Prod. Mô tả rõ bảng route gắn attachment nào, prefix nào được learn/advertise, và quy tắc cấm tiếp cận giữa các nhóm.

**Bảo mật:** mỗi VPC còn cần Security Group, policy dịch vụ, IAM và mã hóa ứng dụng. **CEN cung cấp đường đi private, không tạo cơ chế sao chép dữ liệu**; đồng bộ dữ liệu ứng dụng phải triển khai riêng.

### 9.3. Từ IDC vào một VPC với IPsec-VPN

**Bối cảnh:** Văn phòng `172.16.0.0/16` phải truy cập các API private ở VPC `10.10.0.0/16`, dữ liệu vừa phải, ưu tiên triển khai linh hoạt.

**Chọn:** IPsec-VPN gắn VPN Gateway.

**Cấu hình logic:** tạo Customer Gateway với địa chỉ public của thiết bị on-prem, chọn IPsec dual-tunnel, thiết lập tham số IKE/IPsec tương ứng, quảng bá hoặc đặt static routes hai đầu, giới hạn destination/port từ văn phòng đến API. Xác nhận hai tunnel, kiểm thử chuyển tuyến và sự cố thiết bị tại IDC. Không tự giả định băng thông Internet là băng thông hữu dụng của tunnel.

### 9.4. IDC kết nối nhiều VPC và mở rộng liên Region

**Bối cảnh:** IDC `172.16.0.0/16` phục vụ `Orders-Prod`, `Payments` và `Analytics` ở hai Region; yêu cầu vận hành lâu dài, lượng dữ liệu cao.

**Chọn:** Express Connect đến Alibaba Cloud, VBR/ECR và/hoặc TR/CEN để kết nối những VPC đã được phê duyệt. Cân nhắc hai circuit độc lập hoặc đường VPN dự phòng theo RTO.

```text
IDC / Core Router
    |           \
    |            \  IPsec VPN dự phòng (nếu thiết kế)
Express Connect  \
    |             \
VBR / ECR -------- TR Region A ------ VPC Orders
                     |
              Inter-region
                     |
                 TR Region B -------- VPC Analytics
```

**Điều kiện vận hành:** phối hợp ISP, circuit, routing/BGP; route filter theo từng nhóm; xác minh ưu tiên đường chính/đường dự phòng, khả năng mã hóa dữ liệu nhạy cảm và ảnh hưởng chi phí cross-region.

## 10. Những nguyên tắc thiết kế chung

### 10.1. CIDR không chồng lấn

Trước khi kết nối, lập IP plan cho mọi VPC, chi nhánh và IDC:

| Mạng | CIDR ví dụ | Vai trò |
| --- | --- | --- |
| VPC Prod Region A | `10.10.0.0/16` | Ứng dụng Production |
| VPC Security Region A | `10.11.0.0/16` | Audit và giám sát |
| VPC Analytics Region B | `10.20.0.0/16` | Phân tích dữ liệu |
| VPC Tools Region B | `10.21.0.0/16` | CI/CD và công cụ |
| On-premises | `172.16.0.0/16` | Trung tâm dữ liệu |

Các mạng trong bảng không trùng nhau. Trên thực tế, còn phải xét dải IPv4 phụ, IPv6, NAT, địa chỉ pod/container, remote office và các dải CIDR tương lai. Với peering, chồng CIDR là vấn đề trực tiếp; với mạng hub CEN hoặc hybrid, chồng CIDR làm route nhập nhằng hoặc bị giới hạn theo khả năng của dịch vụ.

**Không giải quyết xung đột CIDR chỉ bằng cách thêm route có prefix rộng hơn.** Nếu không thể đổi địa chỉ, cần đánh giá kỹ cơ chế NAT/translation hoặc cách ly luồng dựa trên khả năng dịch vụ, với hậu quả về DNS và vận hành.

### 10.2. Routing hai chiều và tính bất đối xứng

Khi gói tin đi từ IDC đến ECS trong VPC, phải xác nhận:

1. IDC có route đến VPC/endpoint đích.
2. Gateway VPN/VBR/TR chấp nhận và quảng bá được tuyến theo thiết kế.
3. Route table của VPC/vSwitch có tuyến về CIDR của IDC.
4. Firewall, Security Group, Network ACL và ứng dụng cho phép cả các chiều cần thiết.
5. Đường trả lời không đi lệch sang một kết nối khiến thiết bị stateful hoặc kiểm soát tunnel bỏ gói tin.

Điểm quan trọng là **forward path và return path**. Trong mô hình multi-homed, ECMP hoặc có đường primary/backup, routing bất đối xứng có thể làm kết nối thất bại dù mỗi đường truyền riêng lẻ đều hoạt động.

### 10.3. Hạn chế quyền truy cập

- Chỉ mở network path đến service cần thiết; không quảng bá mặc định toàn bộ mạng nếu không có lý do.
- Security Group và Network ACL tại VPC vẫn phải giới hạn source/destination/port.
- Cấp RAM role/policy tối thiểu cho tài khoản tạo/xóa peering, TR attachment, VPN, VBR hoặc thay đổi route.
- Bảo vệ pre-shared key của IPsec, cấu hình BGP, thông tin thiết bị và chứng cứ kiểm toán.
- Đánh giá lại khi thêm VPC, Region hoặc thay đổi ownership giữa tài khoản.

Đối với kết nối giữa hai tài khoản Alibaba Cloud, cần xử lý **ủy quyền cross-account** của dịch vụ tương ứng, không mặc định vì các tài khoản cùng Resource Directory nên có thể kết nối tự do.

### 10.4. DNS và endpoint

Private routing chỉ bảo đảm một lớp kết nối. Tên miền như `api.orders.internal` vẫn cần được phân giải thành đúng địa chỉ hoặc endpoint private. Khi nối các VPC và IDC, xem xét PrivateZone, DNS resolver/forwarder và khả năng phân giải liên mạng được dịch vụ hỗ trợ.

Nhiều dịch vụ managed có endpoint riêng với ràng buộc Region/VPC; không phải cứ kết nối mạng tới VPC là truy cập được mọi dịch vụ OSS, RDS, serverless hoặc API quản trị. Kiểm tra endpoint, resource policy, TLS và cơ chế auth của từng dịch vụ.

### 10.5. MTU, băng thông và độ trễ

VPN có overhead mã hóa và đóng gói; các thành phần đường truyền có thể có MTU nhỏ hơn kỳ vọng của ứng dụng. Nếu tải lớn bị treo nhưng request nhỏ vẫn chạy, kiểm tra path MTU, MSS, fragmentation, firewall và tunnel settings. Với liên Region, độ trễ mạng vật lý cũng ảnh hưởng replication và giao dịch đồng bộ.

Không thiết kế database đồng bộ đa Region chỉ vì một đường CEN có thông lượng cao; cần đánh giá RPO/RTO, consistency, đặc tính engine và cơ chế replication phù hợp.

## 11. Khả năng sẵn sàng cao và phương án chuyển tuyến

Khả năng chịu lỗi phải được thiết kế theo từng lớp:

| Lớp | Điểm lỗi cần xem | Biện pháp |
| --- | --- | --- |
| Cloud Region/AZ | Workload hoặc endpoint chỉ có một AZ | Multi-AZ theo dịch vụ, kiểm thử failover và capacity |
| VPC Peering | Thay đổi route hoặc cấu hình một trong hai VPC | Quản lý IaC, bảo vệ quyền thay route, kiểm tra kết nối |
| CEN/TR | Attachment/route table/propagation cấu hình sai | Phân đoạn route, review thay đổi, giám sát và rollback |
| VPN | Một tunnel, một ISP, một Customer Gateway | Dual-tunnel, thiết bị/ISP dự phòng, DPD và diễn tập |
| Express Connect | Một circuit, một access point hoặc một router | Hai circuit/thiết bị/ISP độc lập theo khả năng, VPN backup |
| Ứng dụng | Không có replica, database single-AZ | HA/DR ở lớp app và data, backup, replica, health checks |

**Failover không chỉ là đường dự phòng tồn tại.** Phải đo được thời gian hội tụ, khả năng duy trì phiên và băng thông lúc còn một đường. Nếu đường chính là Express Connect 1 Gbps còn VPN backup nhỏ hơn nhiều, không thể tự kỳ vọng khi lỗi vẫn giữ nguyên thông lượng.

Đặt mục tiêu thực nghiệm: ví dụ ứng dụng chấp nhận mất kết nối không quá ngưỡng RTO đã thỏa thuận, các luồng critical phục hồi đúng tuyến và không vượt quyền truy cập sau khi chuyển đường. Giá trị cụ thể phải do yêu cầu nghiệp vụ quyết định.

## 12. Kiểm soát chi phí và vận hành

Chi phí mạng hybrid và liên Region có thể nằm ở nhiều sản phẩm, không chỉ ở hóa đơn VPC.

| Phương án | Nhóm chi phí cần kiểm tra | Cách giảm rủi ro vượt chi |
| --- | --- | --- |
| VPC Peering | Lưu lượng liên Region và cơ chế tính phí CDT nếu áp dụng | Đo lưu lượng thực, tối ưu đồng bộ chéo Region |
| CEN | Phí attachment/kết nối, traffic processing, inter-region bandwidth/data transfer | Thiết kế số kết nối hợp lý, tránh quảng bá dữ liệu không cần qua Region |
| VPN Gateway/IPsec | Gateway/connection, băng thông, dữ liệu và nguồn Internet/ISP | Giới hạn traffic, theo dõi sử dụng và mô hình dự phòng |
| Express Connect | Circuit, port/access, ISP, VBR/ECR/TR và đường truyền dự phòng | So sánh tổng chi phí theo tháng, công suất và nhu cầu SLA |

Một hồ sơ ngân sách mạng nên có: số lượng VPC/Region/IDC, traffic peak và trung bình, tỷ lệ cross-region, nhu cầu HA, mô hình giá, chi phí triển khai ban đầu, chi phí duy trì và phương án mở rộng.

Theo dõi metric tunnel, BGP/route change, thông lượng, dropped packets, độ trễ, lỗi kết nối và hóa đơn. Định kỳ kiểm tra kết nối không còn dùng, route không còn cần và thiết bị hay VPN gateway quá công suất. Phân quyền ai được thay đổi route/circuit và lưu log thay đổi để điều tra khi lỗi phát sinh.

## 13. Quy trình triển khai và xác minh

### Bước 1: Thu thập yêu cầu

Ghi rõ nguồn–đích, account, Region, CIDR, volume dữ liệu, độ trễ, băng thông, mã hóa, RTO/RPO, quy định lưu trữ và ngân sách. Phân biệt cần kết nối đến **một VPC** hay **nhiều VPC**.

### Bước 2: Chọn topology

Nếu hai VPC đơn giản, cân nhắc peering. Nếu mạng nhiều VPC hoặc liên Region phức tạp, cân nhắc CEN/TR. Nếu đi từ IDC, chọn IPsec-VPN, Express Connect hoặc kết hợp. Vẽ hai đầu và mọi hop trung gian, đánh dấu trách nhiệm vận hành từng thành phần.

### Bước 3: Kiểm tra điều kiện sản phẩm

Xác nhận Region, edition, hỗ trợ cross-account, loại attachment, hai AZ/vSwitch nếu VPN dual-tunnel yêu cầu, khả năng của thiết bị on-prem, địa điểm Express Connect và ISP. Kiểm tra quota/băng thông/biểu phí. Với kết nối xuyên biên giới, tuân thủ các yêu cầu áp dụng tại Region và loại tài khoản.

### Bước 4: Thiết kế IP plan và bảng route

Lập danh sách CIDR không chồng lấn, bảng route dự kiến trên từng VPC/TR/VBR/gateway và route filters. Có bảng riêng cho các luồng **được phép** và **phải bị chặn**. Đặt trách nhiệm phê duyệt thay đổi prefix và policy.

### Bước 5: Triển khai theo phạm vi nhỏ

Tạo kết nối ở lab hoặc mạng ít ảnh hưởng, cấu hình route và bảo mật từng phía, sau đó kiểm chứng TCP/UDP theo luồng thực tế. Với IPsec, xác minh trạng thái từng tunnel và thông số IKE; với Express Connect, xác minh circuit/VBR/BGP; với CEN, xác minh association/route learning và propagation.

### Bước 6: Kiểm thử kết nối và failover

Thu thập IP nguồn/đích, cổng, request ID/log, trace/path analysis nếu khả dụng. Kiểm tra cả tuyến đi/về, DNS, Security Group, network ACL, stateful firewall. Sau đó diễn tập mất tunnel/circuit/backend trong phạm vi được phép và xác minh chuyển tuyến.

### Bước 7: Giám sát, vận hành và rollback

Thiết lập dashboard, cảnh báo ngắt tunnel/BGP, lỗi route, băng thông cao, packet loss và chi phí. Lưu phiên bản cấu hình, tài liệu chuyển đường dự phòng và phương án khôi phục route trước khi thay đổi Production.

## 14. Bài thực hành: chọn phương án cho doanh nghiệp đa Region

**Bài toán:** Doanh nghiệp có một văn phòng chính và ứng dụng Orders trên Alibaba Cloud:

- IDC/văn phòng: `172.16.0.0/16`; có firewall/router hỗ trợ IPsec, đường Internet doanh nghiệp.
- Region A: VPC Orders Production `10.10.0.0/16`, VPC Shared Services `10.11.0.0/16`.
- Region B: VPC Analytics `10.20.0.0/16`.
- Developer không được truy cập trực tiếp database Production từ mạng phát triển.
- Đội Finance yêu cầu phân tích chi phí và đội Security cần kiểm tra route/thay đổi mạng.

**Yêu cầu 1 – So sánh phương án:** đề xuất phương án cho (a) chỉ hai VPC cùng Region, (b) ba VPC hai Region, (c) IDC tới một VPC, (d) IDC tới mọi VPC với traffic lớn. Giải thích tại sao chọn peering/CEN/VPN/Express Connect và nêu giới hạn của phương án.

**Yêu cầu 2 – Vẽ topology:** vẽ ít nhất hai thiết kế: (1) peering giữa Orders và Shared Services; (2) CEN có TR hai Region và IDC nối vào bằng IPsec hoặc Express Connect. Chú thích VPC CIDR, route và điểm kiểm soát bảo mật.

**Yêu cầu 3 – Bảng route logic:** lập bảng như sau (chỉ thay next hop sau khi chọn topology):

| Nguồn | Destination CIDR | Next hop dự kiến | Mục đích |
| --- | --- | --- | --- |
| VPC Orders | `10.11.0.0/16` | Peering hoặc TR attachment | Gọi dịch vụ nội bộ Shared Services |
| VPC Shared | `10.10.0.0/16` | Peering hoặc TR attachment | Return traffic về Orders |
| IDC | `10.10.0.0/16` | IPsec tunnel hoặc private circuit | Truy cập dịch vụ Orders được duyệt |
| VPC Orders | `172.16.0.0/16` | VPN/TR/VBR theo kiến trúc | Return traffic về IDC |
| VPC Analytics | `10.10.0.0/16` | TR inter-region path | Kênh dữ liệu tổng hợp được duyệt |

**Yêu cầu 4 – Bảo mật:** liệt kê hai luồng cần cho phép, hai luồng phải chặn và các control tại lớp route, firewall/SG và IAM. Nêu rõ kết nối private không tự cấp quyền đọc dữ liệu OSS/RDS.

**Yêu cầu 5 – HA và chi phí:** đề xuất cách dự phòng cho IPsec/Express Connect, đường đo failover, bảng so sánh chi phí theo số kết nối, băng thông và lượng dữ liệu liên Region. Không cần tự bịa giá cụ thể; điền số từ bảng giá chính thức tại thời điểm lab.

**Yêu cầu 6 – Kế hoạch kiểm chứng:** có ít nhất sáu test gồm TCP hợp lệ, luồng cấm, return path, DNS, route propagation và failover. Dùng môi trường lab, không thử ngắt kết nối của hệ thống Production thật.

### Mẫu kiểm thử

| Test | Phép thử | Tiêu chí đạt |
| --- | --- | --- |
| T01 | VPC Orders gọi API Shared qua port cho phép | Kết nối thành công, route hai chiều đúng |
| T02 | VPC Dev thử kết nối DB Production | Bị chặn theo chính sách |
| T03 | IDC gọi API private ở VPC Orders | Thành công qua IPsec hoặc circuit được chọn |
| T04 | Truy vấn DNS của API private từ IDC | Trả đúng endpoint private và kết nối được |
| T05 | Kiểm tra CEN route propagation | Chỉ prefix được phê duyệt xuất hiện ở bảng route đích |
| T06 | Vô hiệu hóa một tunnel/circuit trong lab | Lưu lượng thiết yếu phục hồi qua đường dự phòng trong mục tiêu |
| T07 | Tăng traffic vượt mức dự kiến ở lab | Có metric/cảnh báo, xác định được giới hạn và nguyên nhân |

**Đầu ra mong đợi:** sơ đồ mạng, ma trận quyết định công nghệ, IP plan, bảng route, policy luồng truy cập, bảng giả định chi phí, biên bản test/rollback và danh sách chủ sở hữu vận hành.

## 15. Những điều cần ghi nhớ

- **VPC Peering** phù hợp một số ít cặp VPC, hỗ trợ cùng hoặc khác Region nhưng **không transitive**, cần route hai chiều và CIDR không chồng lấn.
- **CEN với Transit Router** dành cho nhiều VPC/Region và kiến trúc hybrid cần định tuyến/phân đoạn tập trung; attachment và inter-region connection vẫn phải được cấu hình đúng.
- **IPsec-VPN** tạo đường hầm mã hóa; gắn VPN Gateway thường dùng active-standby dual-tunnel, còn gắn TR dùng mô hình ECMP dual-tunnel theo khả năng dịch vụ.
- **Express Connect** cung cấp đường kết nối riêng giữa IDC và Alibaba Cloud; thường kết hợp VBR/ECR/TR/CEN cho topology nhiều VPC. Đường riêng không tự thay thế mã hóa end-to-end.
- **Không có công nghệ nào tự bảo đảm HA hoặc bảo mật toàn hệ thống**. Cần IP plan, route hai chiều, network policy, IAM, DNS, quan sát, failover test và ngân sách.

## 16. Tài liệu Alibaba Cloud tham khảo

- [VPC Peering Connection](https://www.alibabacloud.com/help/en/vpc/vpc-peer-to-peer-connection) — kết nối cùng/khác Region, khác tài khoản và định tuyến.
- [CEN — What is Cloud Enterprise Network?](https://www.alibabacloud.com/help/en/cen/product-overview/what-is-cen/) — CEN instance, TR, attachment và kết nối liên Region.
- [CEN — How transit routers work](https://www.alibabacloud.com/help/en/cen/product-overview/how-transit-routers-work) — chuyển tiếp gói tin, route table, tính năng edition.
- [CEN — Inter-region connections](https://www.alibabacloud.com/help/en/cen/user-guide/manage-inter-region-connections) — tạo kết nối, cấp băng thông và route learning/propagation.
- [CEN — Billing overview](https://www.alibabacloud.com/help/en/cen/product-overview/billing-rules) — các khoản phí kết nối và lưu lượng.
- [IPsec-VPN — Choose a binding mode](https://www.alibabacloud.com/help/en/vpn/sub-product-ipsec-vpn/product-overview/functions-and-features) — VPN Gateway so với Transit Router, dual-tunnel và ECMP.
- [VPN Gateway — Manage VPN gateway instances](https://www.alibabacloud.com/help/en/vpn/sub-product-ipsec-vpn/user-guide/vpn-gateway-instance/) — gateway, vSwitch và dự phòng.
- [Express Connect — What is Express Connect](https://www.alibabacloud.com/help/en/express-connect/product-overview/what-is-express-connect) — mạch riêng, access point, VBR và ECR.

**Ghi chú triển khai:** Giá, loại Transit Router, Region hỗ trợ, hạn mức, mô hình thanh toán, IPsec tunnel mode và tính năng route có thể thay đổi. Khi triển khai hệ thống thật, đối chiếu với tài liệu/quota/biểu phí Alibaba Cloud cập nhật cho Region, edition và tài khoản sử dụng; luôn thử route và failover trong phạm vi được phép trước khi đưa vào Production.

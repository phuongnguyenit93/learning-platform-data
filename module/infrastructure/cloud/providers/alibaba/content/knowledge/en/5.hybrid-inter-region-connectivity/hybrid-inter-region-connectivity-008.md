# Thiết kế dự phòng đường truyền và tránh vòng lặp định tuyến trên Alibaba Cloud

Một kết nối từ trung tâm dữ liệu doanh nghiệp đến Alibaba Cloud có thể hoạt động ổn định nhiều tháng nhưng bị gián đoạn khi một cổng vật lý, thiết bị biên, nhà mạng hoặc phiên định tuyến gặp sự cố. Thêm đường truyền dự phòng giúp giảm rủi ro, song cấu hình không kiểm soát có thể khiến route quay trở lại chính nguồn phát, làm tuyến liên tục đổi trạng thái (*route flapping*), tạo đường vòng (*routing loop*) hoặc khiến chiều đi và chiều về chọn hai đường không tương thích.

Bài học thuộc chương **Kết nối lai và liên vùng** của mô-đun **CLOUD_PROVIDERS_ALIBABA**. Người học sẽ vận dụng **Express Connect, Virtual Border Router (VBR), Express Connect Router (ECR), IPsec-VPN, Cloud Enterprise Network (CEN) và Transit Router (TR)** để thiết kế kết nối giữa hệ thống tại chỗ, VPC và các region. Đây là nền tảng để chạy ứng dụng ECS, OSS, cơ sở dữ liệu, container, serverless và dịch vụ sự kiện trên hạ tầng có khả năng mở rộng, giám sát được và kiểm soát chi phí.

> **Phạm vi và nguyên tắc:** đây là bài thiết kế, không phải tập lệnh triển khai trực tiếp trên router sản xuất. Cấu hình cụ thể phụ thuộc phiên bản TR/ECR/VPN, region hỗ trợ, phần mềm CPE, nhà mạng và quy tắc route đang tồn tại. Các CIDR, ASN và tên trong ví dụ là giả định của phòng lab; cần thay bằng địa chỉ được quy hoạch và xác minh bảng route trước khi áp dụng.

## 1. Kết quả cần đạt

Sau bài học, người học có thể:

1. Phân biệt **dự phòng thiết bị**, **dự phòng tuyến vật lý**, **dự phòng VPN**, **dự phòng định tuyến** và **dự phòng liên vùng**.
2. Chọn giữa **active/standby** và **active/active (ECMP)** dựa trên nhu cầu băng thông, độ ổn định phiên và miền lỗi.
3. Đọc được quan hệ giữa VPC route table, TR association, TR route learning/propagation, VBR/ECR và BGP trên CPE.
4. Thiết kế **chính sách công bố/nhận route** để ngăn việc quảng bá lại route về đúng nguồn, kể cả khi có nhiều data center hoặc VPN dự phòng.
5. Giải thích **longest prefix match**, route preference, BGP AS_PATH, local preference, MED, health check và BFD ở đúng phạm vi chúng có hiệu lực.
6. Lập kế hoạch thử lỗi từng đường, đo thời gian hội tụ, kiểm tra traffic hai chiều và phát hiện tình huống blackhole, bất đối xứng hoặc flapping.

## 2. Hiểu đúng về dự phòng và vòng lặp

| Khái niệm | Ý nghĩa | Hậu quả nếu bỏ qua |
| --- | --- | --- |
| **Single point of failure (SPOF)** | Thành phần duy nhất khiến kết nối sập khi hỏng | Một router hoặc một sợi cáp làm mất toàn bộ dịch vụ |
| **Failure domain** | Nhóm thành phần có thể hỏng cùng lúc | Hai cáp đi chung nhà mạng, cùng POP vẫn có lỗi đồng thời |
| **Active/standby** | Một đường chính nhận traffic, đường phụ được ưu tiên thấp hơn | Phải chứng minh route phụ sẵn sàng và hội tụ khi đường chính chết |
| **Active/active / ECMP** | Hai hay nhiều next hop ngang ưu tiên cùng chuyển traffic | Có thể bị chia phiên không đều hoặc bất đối xứng qua firewall |
| **Route convergence** | Quá trình thay đổi route khi topology/peer thay đổi | Gián đoạn, packet loss, timeout trong lúc failover |
| **Blackhole** | Có route nhưng next hop không còn chuyển tiếp được | Không đến đích dù route vẫn hiển thị |
| **Routing loop** | Gói tin bị chuyển qua lại giữa các router | TTL giảm, tốn bandwidth, dịch vụ không truy cập được |
| **Route flapping** | Route bị quảng bá rồi rút liên tục | CPU điều khiển tăng, phiên gián đoạn, tuyến không ổn định |
| **Asymmetric path** | Chiều đi và về qua những đường khác nhau | Có thể hợp lệ nhưng làm hỏng phiên qua firewall/NAT stateful |

**Hai loại vòng lặp cần phân biệt:** vòng lặp lớp 2 (*Ethernet bridging loop*) cần cơ chế như STP, thiết kế VLAN và split horizon ở lớp 2; **vòng lặp lớp 3** trong bài này xuất phát từ route/next hop/BGP và phải được giải quyết ở **bảng định tuyến, cấu hình quảng bá, kiểm soát AS_PATH**. Bật thêm kết nối mà không xét hướng quảng bá route không sửa được vòng lặp.

### Vì sao hai tuyến chưa chắc đã là HA?

Hai Express Connect circuit cắm vào hai cổng trên **cùng thiết bị CPE**, cùng một điểm hiện diện nhà mạng và cùng máng cáp vẫn có nhiều điểm lỗi chung. Dự phòng tốt cần phân tán càng nhiều **miền lỗi độc lập** càng hợp lý:

- Hai thiết bị biên/firewall được cấu hình HA phù hợp.
- Hai Express Connect circuit dùng các đường vật lý/điểm truy cập và, khi khả thi, nhà mạng khác nhau.
- VBR tương ứng, BGP peer và chính sách route cho từng kết nối.
- IPsec-VPN được dựng qua đường Internet độc lập nếu cần sống sót khi cả tuyến riêng bị lỗi.
- VPC application và các phụ thuộc thiết yếu có phương án khả dụng theo zone/region phù hợp; kết nối mạng dự phòng không tự làm ứng dụng HA.

Không có kiến trúc nào bảo đảm chuyển tuyến **không mất gói và không ngắt kết nối** trong mọi điều kiện; cần xác định RTO mạng, độ trễ cho phép và yêu cầu kết nối của ứng dụng trước khi lựa chọn.

## 3. Sơ đồ mẫu: hai Express Connect, một VPN dự phòng, hai region

Giả sử doanh nghiệp chạy hệ thống đơn hàng tại data center (IDC) và Alibaba Cloud ở Singapore, đồng thời có một VPC dự phòng tại Tokyo.

| Vùng / hệ thống | CIDR giả định | Chức năng |
| --- | --- | --- |
| IDC nội bộ | **172.20.0.0/16** | Người dùng nội bộ và hệ thống nghiệp vụ |
| VPC Singapore | **10.40.0.0/16** | ECS, ACK, RDS của hệ thống đơn hàng |
| VPC Tokyo | **10.50.0.0/16** | Dịch vụ phụ hoặc kịch bản khôi phục liên vùng |
| Router IDC | **ASN 65020** | Quảng bá mạng IDC theo BGP |
| Router cloud qua ECR/VBR | **ASN theo cấu hình được hỗ trợ** | Peering BGP với IDC |

Các mạng trong ví dụ **không trùng CIDR**. Khi vận hành thật, phải kiểm tra cả mạng phụ của VPN, subnet, mạng đối tác, vùng đang kết nối qua CEN, địa chỉ NAT và mạng dự kiến sau này. Chồng lấn CIDR làm route không rõ ràng ngay cả khi BGP hoạt động tốt.

~~~mermaid
flowchart LR
    subgraph IDC["IDC - 172.20.0.0/16"]
      R1["CPE/Router A"]
      R2["CPE/Router B"]
      LAN["Servers / Firewall"]
      LAN --- R1
      LAN --- R2
    end
    R1 == "Express Connect 1" ==> VBR1["VBR-1"]
    R2 == "Express Connect 2" ==> VBR2["VBR-2"]
    R2 -. "IPsec VPN dự phòng" .-> VPN["VPN attachment (2 tunnels)"]
    VBR1 --> ECR["ECR hoặc VBR trực tiếp"]
    VBR2 --> ECR
    ECR --> TRSG["CEN Enterprise TR Singapore"]
    VPN --> TRSG
    TRSG --> VPCSG["VPC Singapore - 10.40.0.0/16"]
    TRSG == "CEN inter-region" ==> TRJP["CEN TR Tokyo"]
    TRJP --> VPCJP["VPC Tokyo - 10.50.0.0/16"]
~~~

**Cách đọc sơ đồ:**

- Express Connect mang đường truyền riêng. Mỗi circuit gắn với VBR; có thể tập trung qua **ECR** trước khi kết nối tới **CEN Enterprise Edition TR**, hoặc dùng kiểu kết nối VBR trực tiếp khi kiến trúc/sản phẩm hỗ trợ.
- IPsec-VPN là **đường dự phòng khác phương tiện truyền dẫn**, thường có độ trễ và throughput khác đường chuyên dụng. Với kết nối VPN gắn vào TR, chỉ **Enterprise Edition TR** hỗ trợ và phải xác minh region khả dụng.
- TR Singapore nối VPC nội vùng và TR Tokyo qua inter-region connection. **Dự phòng Express Connect không đồng nghĩa có dự phòng cho CEN inter-region, VPC hoặc ứng dụng**.
- Đường của VPN trong sơ đồ là một **IPsec connection dạng hai tunnel**; hai tunnel không thay thế hoàn toàn hai ISP độc lập nếu vẫn chia sẻ cùng một CPE/đường Internet.

## 4. Chọn active/standby hay active/active

| Yếu tố | Active/standby | Active/active (ECMP) |
| --- | --- | --- |
| Đường đi bình thường | Ưu tiên primary, backup giữ sẵn | Phân phối flow qua các next hop ngang giá |
| Băng thông tận dụng | Backup thường nhàn rỗi | Có thể dùng tổng công suất nhiều đường khi phân bố phù hợp |
| Khả năng vận hành | Dễ giải thích luồng, cần test failover/failback | Cần kiểm tra hash theo flow, MTU và firewall state |
| Sai khác chất lượng tuyến | Hợp với Express Connect chính + VPN phụ | Hợp với các đường gần tương đương, hỗ trợ ECMP |
| Giảm SPOF | Phụ thuộc độc lập vật lý và thiết bị | Vẫn phụ thuộc độc lập vật lý và thiết bị |
| Rủi ro | Backup không đủ công suất khi takeover | Bất đối xứng, mất phiên nếu firewall/NAT không chia sẻ state |

**Khuyến nghị thực hành:** nếu Express Connect có độ trễ ổn định và VPN chỉ là phương án khẩn cấp, hãy bắt đầu từ **Express Connect primary / IPsec standby**. Nếu có **hai circuit Express Connect** cùng công suất, khác POP và cần tận dụng cả hai, đánh giá **ECMP** sau khi xác nhận hỗ trợ của VBR/ECR/TR và CPE. Tránh coi ECMP là một cờ có thể bật đồng loạt cho mọi phiên bản sản phẩm.

## 5. Định tuyến hai chiều: điểm quyết định có failover thật hay không

Kết nối vật lý/tunnel **UP** mới chỉ xác nhận được một phần của hệ thống. Để IDC và ECS giao tiếp, phải có route đúng **ở cả chiều đi lẫn chiều về**, đồng thời security group, ACL, firewall và ứng dụng phải cho phép.

### 5.1 Mô hình các bảng route

| Vị trí | Route tối thiểu cần thấy | Ý nghĩa |
| --- | --- | --- |
| Router IDC | **10.40.0.0/16** hướng tới Express Connect/VPN, **10.50.0.0/16** theo chính sách liên vùng | IDC có đường đi tới VPC |
| VBR/ECR hoặc VPN | **172.20.0.0/16** từ IDC | Alibaba Cloud biết mạng tại chỗ qua kết nối nào |
| CEN TR Singapore | **172.20.0.0/16** → ECR/VBR hoặc VPN; **10.40.0.0/16** → VPC Singapore; **10.50.0.0/16** → inter-region | TR chọn next hop khả dụng |
| VPC Singapore route table liên quan | **172.20.0.0/16** → TR và **10.50.0.0/16** → TR khi cần | ECS trả lời về IDC và truy cập Tokyo |
| CEN TR Tokyo | **10.40.0.0/16**, **172.20.0.0/16** → inter-region; **10.50.0.0/16** → VPC Tokyo | Định tuyến ngược ở region thứ hai |
| VPC Tokyo route table liên quan | **172.20.0.0/16**, **10.40.0.0/16** → TR nếu thiết kế cho phép | Không bị blackhole ở chiều trả lời |

**Cảnh báo:** bảng trên mô tả **kết quả mong muốn**, không có nghĩa các route tự xuất hiện ở mọi chế độ kết nối. Trên **Enterprise Edition TR**, cần xét riêng **association**, **route learning/propagation**, **route synchronization** và route table của từng VPC/VBR/VPN. CEN có thể tự thêm một số route khi chọn tùy chọn nâng cao lúc tạo attachment; phải kiểm tra trạng thái thực tế thay vì giả định.

### 5.2 Association khác route propagation như thế nào?

Trên Enterprise Edition TR:

1. **Associated forwarding (association)**: mỗi attachment gắn với **một** TR route table để tra next hop khi traffic đi **vào** TR.
2. **Route learning/propagation**: một TR route table có thể **học** route từ một hoặc nhiều attachment; mỗi attachment có thể cung cấp route cho nhiều TR route table nếu được bật.
3. **Route synchronization / route distribution**: quyết định route từ TR được đẩy về các mạng/connection liên quan khi tính năng và tùy chọn sản phẩm hỗ trợ.
4. **Routing policy**: lọc và chỉnh thuộc tính của các route được công bố, theo **Ingress Regional Gateway** (vào TR) hoặc **Egress Regional Gateway** (rời TR), áp dụng trên TR route table có liên quan.

Ví dụ: VPC Singapore attachment có association tới bảng **prod**, nhưng bảng **prod** chưa học **172.20.0.0/16** từ VBR/VPN. ECS vẫn có thể gửi packet tới TR và bị blackhole. Hoặc TR đã biết 172.20.0.0/16 nhưng VPC không có route quay về TR; lỗi xảy ra trước khi TR tham gia chuyển tiếp.

### 5.3 Longest prefix match trước route preference

Một router thường ưu tiên route có **prefix dài hơn** trước khi chọn đường ưu tiên khác, ví dụ:

~~~text
Destination: 172.20.10.15

172.20.0.0/16   -> Express Connect (primary)
172.20.10.0/24  -> VPN (backup)

Kết quả: /24 qua VPN được chọn cho đích 172.20.10.15.
~~~

Đó là lý do không thể thiết kế failover bằng câu “Express Connect ưu tiên hơn VPN” nếu **hai đường không quảng bá cùng một tập prefix với độ dài tương ứng**. Phải kiểm tra route aggregation, more-specific prefixes và route filtering.

## 6. Dự phòng Express Connect và IPsec-VPN bằng BGP

### 6.1 Đường chính Express Connect

**BGP** giúp VBR/ECR và CPE trao đổi route động. Khi BGP adjacency mất hoặc route bị rút, bảng route có cơ sở để bỏ đường chính. Với hai đường riêng, nên cấu hình mỗi circuit/VBR theo quy hoạch và xác nhận peering cùng các prefix thực tế.

Các thành phần cần kiểm tra:

- **BGP peer state** phải ổn định, thông số ASN, peer IP, authentication nếu dùng và maximum prefix phù hợp.
- **Danh sách prefix outbound từ IDC** chỉ chứa mạng IDC thực sự sở hữu, ví dụ **172.20.0.0/16**; không quảng bá bừa default route **0.0.0.0/0** hoặc toàn bộ RFC1918.
- **Danh sách prefix inbound tại IDC** chỉ nhận VPC mà IDC được phép truy cập, ví dụ **10.40.0.0/16** và **10.50.0.0/16**, nếu chính sách liên vùng cho phép.
- **BGP route không mặc nhiên bằng đường khỏe**: next hop có thể còn nhưng dịch vụ ở đầu kia lỗi, hoặc vấn đề MTU, ACL, firewall làm application health check thất bại.
- **ECR** hỗ trợ route map để lọc, sửa thuộc tính và điều khiển primary/backup. Nếu dùng kết nối VBR trực tiếp, các cơ chế kiểm soát và route preference cần đối chiếu tài liệu chính xác của topology đó.

### 6.2 VPN gắn TR làm backup

Alibaba Cloud hỗ trợ kiến trúc **Express Connect primary + IPsec-VPN backup**. Trong hướng dẫn sản phẩm cho **TR**:

- IPsec attachment sử dụng **BGP hoặc static routing**; nhà cung cấp khuyến nghị BGP.
- Với cùng một IPsec connection, nên **chỉ dùng một phương pháp định tuyến**, không trộn static và BGP; hai tunnel nên dùng cùng phương pháp. Nếu chọn BGP, cả hai tunnel có cùng local ASN phía tương ứng.
- Với **static routing**, on-prem CPE cần hỗ trợ **static ECMP** cho hai tunnel; nếu không có thể tạo đường bất đối xứng.
- Kết nối IPsec mới dùng **dual-tunnel mode mặc định từ ngày 26/11/2024**, nhưng tunnel chỉ bảo vệ đường VPN và không bảo đảm tính độc lập của hai ISP.

Với các route cùng destination prefix qua Express Connect (VBR/ECR) và IPsec attachment, **TR ưu tiên VBR/ECR hơn IPsec theo quy tắc chọn tuyến trong bài toán primary/backup do Alibaba Cloud hướng dẫn**. Phía IDC cần **cấu hình preference độc lập** để chọn Express Connect làm đường chính cho chiều IDC → cloud. Tài liệu sản phẩm gợi ý:

~~~text
IDC -> Cloud:
  Preferred: BGP route học qua Express Connect
  Standby  : BGP route hoặc static route qua IPsec

Cloud -> IDC (trên TR, khi prefix tương đồng):
  Preferred: route VBR/ECR
  Standby  : route IPsec

Khi primary mất:
  Route primary bị rút / đánh dấu không khả dụng
  -> TR và IDC chọn next hop backup còn khả dụng
  -> Packet đi qua VPN với các giới hạn mới
~~~

**Không kết luận dự phòng thành công chỉ từ trạng thái tunnel.** Phải thử truy cập ứng dụng hai chiều, kiểm tra Next Hop thực tế ở TR và IDC, và xem có firewall state/MTU làm mất phiên sau chuyển tuyến hay không.

### 6.3 Hai circuit Express Connect: cùng lúc hay primary/standby?

Với hai VBR nối ECR/CEN, có thể thiết kế:

- **Primary/standby:** dùng route policy priority hoặc BGP path attributes hỗ trợ để làm một VBR ưu tiên hơn; đường thứ hai sẵn sàng nhận traffic khi primary rút route.
- **ECMP:** chọn nhiều đường đồng chi phí để phân phối lưu lượng theo flow khi topology/sản phẩm hỗ trợ. Đường đi/đường về không nhất thiết trùng circuit; các thiết bị stateful phải chịu được phương án định tuyến.
- **Fast failover group:** khi hai VBR cùng region, cùng ECR/CEN và bật **BFD** theo yêu cầu, có thể dùng nhóm chuyển tuyến nhanh để hỗ trợ hội tụ sau lỗi. Phải đáp ứng hạn chế của sản phẩm và test thực tế.

Ví dụ **ECR route map** có thể dùng **AS_PATH prepend** trên một đường để làm nó kém ưu tiên hơn trong lựa chọn route. Không triển khai prepend mù quáng: tác động phụ thuộc chính sách so route ở cả hai đầu; với CEN TR, route policy cũng có thể điều chỉnh thuộc tính và **Route Priority**, nhưng cần quan sát route effective sau áp dụng.

### 6.4 Chọn cơ chế phát hiện lỗi

| Cơ chế | Phát hiện điều gì? | Phạm vi và lưu ý |
| --- | --- | --- |
| **BGP peer state/hold timer** | Phiên BGP bị mất | Không tự xác nhận được ứng dụng hoặc DNS khỏe |
| **BFD** | Mất reachability nhanh giữa hai thiết bị BFD | Hai đầu phải hỗ trợ và cấu hình tương thích; tối ưu timer tránh false positive |
| **VBR health check** | ICMP probe qua Express Connect từ Alibaba Cloud tới IDC | Có thể kết hợp **Switch Route** để chuyển giữa các circuit Express Connect đủ điều kiện |
| **Fast failover group** | Hỗ trợ chuyển tuyến VBR với BFD theo cấu hình sản phẩm | Hai VBR cùng region, cùng ECR/CEN, đúng điều kiện group |
| **VPN tunnel/DPD/BGP monitoring** | IPsec tunnel hoặc peer không còn phản hồi | Không thay thế kiểm thử end-to-end qua đường backup |
| **Synthetic application probe** | Truy cập endpoint ứng dụng từ hai phía | Giúp phát hiện lỗi lớp ứng dụng và route return path |

**Giới hạn quan trọng:** tính năng **VBR health check + Switch Route** được tài liệu mô tả để chuyển giữa **các circuit Express Connect**, **không tự dùng cơ chế đó để chuyển trực tiếp Express Connect ↔ IPsec-VPN**. Với EC/VPN hybrid, chuyển tuyến dựa trên **TR route selection, trạng thái route/BGP và preference IDC** theo kiến trúc đã chọn.

## 7. Tránh vòng lặp định tuyến và route flapping

### 7.1 Cách vòng lặp hình thành

Giả sử IDC-A và IDC-B đã có WAN riêng, sau đó cả hai kết nối CEN:

~~~mermaid
flowchart LR
    A["IDC-A / AS 65020"] -->|"Quảng bá prefix A"| VA["VBR-A"]
    VA --> TR["CEN TR"]
    TR --> VB["VBR-B"]
    VB -->|"Tái quảng bá prefix A"| B["IDC-B / AS 65030"]
    B -->|"WAN liên IDC quảng bá ngược prefix A"| A
~~~

Nếu IDC-B quảng bá lại prefix A về IDC-A qua WAN và các router ưu tiên route gián tiếp hơn route gốc, mạng có thể liên tục **thu hồi và quảng bá lại prefix**. Khi một số access device/VBR **không bảo toàn toàn bộ AS_PATH ban đầu**, không thể chỉ trông chờ BGP phát hiện ASN của chính mình trong AS_PATH để ngăn vòng lặp. Alibaba Cloud đã có tài liệu cảnh báo riêng về trường hợp nhiều IDC, VBR và VPN kết nối CEN gây **route flapping**.

Vấn đề cũng xảy ra khi một prefix on-prem được học qua **VBR-1**, được CEN xuất qua **VBR-2/VPN** rồi quay lại cùng IDC như một route từ cloud, nhất là lúc Express Connect vừa hồi phục sau khi VPN backup hoạt động.

### 7.2 Các nguyên tắc phòng tránh

1. **Một nguồn sở hữu rõ ràng cho mỗi prefix**: prefix IDC chỉ được quảng bá từ các kết nối chính thức của IDC; prefix VPC chỉ do VPC/đầu mối cloud công bố theo phạm vi được phép.
2. **Không quảng bá ngược route của mạng on-prem tới chính mạng on-prem qua đường khác**, trừ khi đó là chức năng transit được thiết kế, kiểm chứng và có policy riêng.
3. **Lọc nhập và xuất bằng prefix list/route map/policy**: kiểm tra origin, source instance type, source/destination attachment, region, CIDR và ASN; áp dụng whitelist rõ ràng.
4. **Đảm bảo mọi đường dự phòng quảng bá cùng tập prefix dự định**: tránh route backup cụ thể hơn route chính gây lấn át do longest-prefix match.
5. **Kiểm tra AS_PATH và AS_PATH prepend**, nhưng **không giả định cloud luôn bảo toàn AS_PATH** qua mọi VBR/access device/ECR/TR.
6. **Đừng tự động redistribute mọi route giữa BGP, OSPF, static, CEN và VPN**. Nếu cần redistribute, phải có prefix filter, route tagging và chính sách chống re-import.
7. **Không dùng default route như phương án tắt nhanh** cho toàn bộ mạng hybrid; chỉ công bố 0.0.0.0/0 ở vị trí và sản phẩm hỗ trợ, với thiết kế egress/firewall được xác minh.
8. **Kiểm soát route tự sinh của CEN/TR** khi tạo attachment, bật propagation, prefix list hoặc inter-region sync. Mọi thay đổi phải được so bảng route **trước và sau**.

### 7.3 Default Reject policy giữa VBR/VPN có tác dụng gì?

Trong CEN **Enterprise Edition TR**, khi gắn VBR hoặc IPsec, hệ thống có thể tự tạo **routing policy Egress Regional Gateway** với **Policy Priority 5000 / Reject** để ngăn một số đường **VBR/VPN → VBR/VPN**. Đây là lớp bảo vệ chống tình huống quảng bá route lẫn nhau gây vòng lặp.

**Không xóa hoặc override mặc định chỉ vì hai data center muốn thấy nhau.** Nếu nghiệp vụ thật sự yêu cầu IDC-A ↔ IDC-B qua cloud, phải thiết kế mạng transit có chủ đích, lọc prefix, kiểm soát chính sách và thử route loop. Các custom routing policy trong TR có mức ưu tiên xử lý nhỏ hơn, có thể ghi đè kết quả mặc định trong những trường hợp cho phép; cần kiểm tra ảnh hưởng của **Ingress vs Egress**, source instance type và destination attachments.

Một **ma trận route authorization** nên được phê duyệt trước:

| Source | Destination được phép | Route được export | Route cần chặn |
| --- | --- | --- | --- |
| IDC | VPC Singapore | 172.20.0.0/16 ↔ 10.40.0.0/16 | Mọi prefix không thuộc phạm vi |
| IDC | VPC Tokyo (nếu được phê duyệt) | 172.20.0.0/16 ↔ 10.50.0.0/16 | Các mạng VPC Tokyo không được cấp quyền |
| IDC qua VBR-1 | IDC qua VBR-2 | **Không làm transit ngược mặc định** | Prefix 172.20.0.0/16 học lại từ chính IDC |
| VPC Singapore | VPC Tokyo | 10.40.0.0/16 ↔ 10.50.0.0/16 nếu cần | Route tới mạng khác |

Đây là **ma trận mục tiêu**, không phải cấu hình tự triển khai. **Routing policy** giúp lọc route; **security group, ACL và firewall** vẫn quyết định packet được đi qua hay không. Việc một route được quảng bá không cấp quyền truy cập ứng dụng.

### 7.4 Ví dụ thiết kế route filter không phụ thuộc vendor

~~~text
Prefix thuộc IDC       : 172.20.0.0/16
Prefix thuộc VPC-SG    : 10.40.0.0/16
Prefix thuộc VPC-Tokyo : 10.50.0.0/16

Tại CPE, outbound về cloud:
  ALLOW: 172.20.0.0/16 (nguồn IDC sở hữu)
  DENY : Các route học từ cloud, default route và prefix ngoài whitelist

Tại CPE, inbound từ cloud:
  ALLOW: 10.40.0.0/16
  ALLOW: 10.50.0.0/16 (nếu region Tokyo được phép)
  DENY : 172.20.0.0/16 quay về từ cloud và các prefix không có quyền

Tại TR, egress về VBR/VPN:
  ALLOW: VPC prefixes được phê duyệt
  DENY : Prefix IDC học từ VBR/VPN rồi xuất về chính VBR/VPN
         (giữ default anti-loop policy trừ khi có thiết kế riêng)
~~~

Các dòng **ALLOW/DENY** trên là **pseudo-policy** để thiết kế/đánh giá. Không chép thành CLI của router hoặc JSON CEN API. Thứ tự chính sách, ngữ nghĩa match và độ dài prefix chính xác phải xác minh ở CPE/vendor và sản phẩm Alibaba Cloud đang dùng.

## 8. Kết nối nhiều region: tránh vô tình biến CEN thành mạng transit

Mở rộng sang Tokyo làm tăng số đường đi tiềm năng. Ví dụ IDC có thể tới Tokyo **qua TR Singapore ↔ TR Tokyo**, nhưng một ngày khác doanh nghiệp triển khai thêm Express Connect trực tiếp tại Tokyo. Khi đó có thể tồn tại hai đường đến cùng **172.20.0.0/16** hoặc **10.50.0.0/16**.

Các quyết định phải ghi rõ:

- **CEN có được phép chuyển traffic xuyên region không?** Route learning và synchronization chỉ mở cho các route cần thiết; không mặc định quảng bá toàn bộ IDC/VPC sang tất cả region.
- **Region nào là đường vào ưu tiên cho mạng tại chỗ?** Nếu có hai cửa vào IDC, chọn theo chính sách locality, latency, AS_PATH/MED/ECR/TR preference **được sản phẩm hỗ trợ**, và kiểm thử route thực tế.
- **Route dự phòng có tạo đường vòng xuyên nhiều region không?** Ví dụ Tokyo → Singapore → IDC → Tokyo sẽ vừa tốn tiền vừa tăng độ trễ và có nguy cơ loop.
- **CIDR có trùng giữa các VPC và on-prem không?** Không giải quyết bằng quảng bá thêm route; cần điều chỉnh quy hoạch địa chỉ, proxy/NAT phù hợp hoặc thay kiến trúc.
- **Kết nối liên vùng và dữ liệu qua biên giới** có phù hợp chính sách lưu dữ liệu, độ trễ và mức phí CEN/CDT không?

Trong topo có **ECR kết nối nhiều TR/region**, ECR có cơ chế điều khiển đường ưu tiên, chẳng hạn **MED/default path** theo hướng dẫn sản phẩm. Tuy nhiên quy tắc chọn route có thứ tự thuộc tính riêng ở **TR** và **ECR**: không giả định “MED thấp là luôn thắng” hoặc tất cả BGP thuộc tính của CPE được bảo toàn trên mọi hop. Dùng **Route Entry, Route Attributes, Next Hop, trạng thái Candidate/Available** và tài liệu đúng phiên bản để chứng minh đường đi.

## 9. Quy trình triển khai an toàn từng bước

### Bước 1 — Chốt mục tiêu và miền lỗi

Ghi SLO/RTO mạng, traffic giờ cao điểm, băng thông tối thiểu khi VPN takeover, MTU, latency, loại giao thức cần giữ phiên và loại lỗi phải chịu được. Kiểm tra rằng backup **không phụ thuộc cùng ISP/CPE/POP** như primary, hoặc ghi nhận rủi ro còn lại.

### Bước 2 — Quy hoạch prefix và ASN

Liệt kê tất cả prefix tại IDC, VPC, các region, đối tác và tunnel; loại bỏ trùng lắp. Ghi ASN mỗi phía, peer IP, trạng thái sử dụng ASN riêng, chính sách export/import và maximum prefix. **Không dùng một route tổng quát để che việc chưa kiểm kê địa chỉ**.

### Bước 3 — Tạo kết nối và gắn route table

Tạo Express Connect circuit, VBR, ECR (nếu dùng), CEN Enterprise Edition TR, VPC attachments, inter-region connection và VPN attachment theo tài liệu sản phẩm. Trên TR, xác minh rõ:

1. Attachment nào **associated** với route table nào.
2. Route table nào **learns** route từ VBR/ECR, IPsec, VPC và inter-region.
3. Route nào được **propagate/synchronize** về từng attachment/VPC.
4. Route nào bị **routing policy** permit/reject.
5. Route mặc định chống **VBR/VPN-to-VBR/VPN** còn hiệu lực.

### Bước 4 — Chọn primary/backup ở hai phía

Đảm bảo các prefix được quảng bá đồng nhất về phạm vi. Xác minh Cloud → IDC sử dụng đường Express Connect theo route selection hiện tại; IDC → Cloud ưu tiên Express Connect theo cấu hình CPE. Khi down primary, cả hai bên phải chuyển qua VPN; khi phục hồi, kiểm tra failback và ảnh hưởng tới các phiên đang chạy.

### Bước 5 — Cấp chính sách traffic

Security group, network ACL, CPE firewall, VPN encryption domain/traffic selector và DNS cần phù hợp. Chỉ mở các port và CIDR thực sự cần; kiểm thử các luồng **có quyền** và **không có quyền**, kể cả sau khi failover.

### Bước 6 — Kiểm tra route trước khi đưa lên production

Một bảng thay đổi tối thiểu:

| Kiểm tra | Kết quả mong đợi |
| --- | --- |
| IDC → Singapore | Primary qua Express Connect |
| Singapore → IDC | Return path qua Express Connect |
| IDC → Tokyo | Theo inter-region route đã phê duyệt |
| Route IDC học qua VPN | Có như backup, không lấn primary vì more-specific |
| VBR/VPN export về IDC | Chỉ VPC prefixes; không nhận lại IDC prefix của chính mình |
| CEN TR route table | Không có route bất ngờ hoặc blackhole cho prefix mục tiêu |
| Nền tảng quan sát | BGP state, tunnel, link traffic, route change và application probe có metric |

## 10. Thực hành diễn tập lỗi và chứng minh failover

**Không nên dùng ping một chiều làm bằng chứng duy nhất.** Ping có thể đi được trong khi TLS session, kết nối RDS, RPC hoặc hàng đợi sự kiện bị lỗi do MTU, stateful firewall hoặc policy.

### Kịch bản kiểm thử đề xuất

| Kịch bản | Hành động có kiểm soát | Quan sát bắt buộc |
| --- | --- | --- |
| **F0: Bình thường** | Đo baseline trước khi cắt đường | BGP UP, Next Hop primary, RTT/loss/throughput, ứng dụng OK |
| **F1: Mất Express Connect chính** | Ngắt phiên BGP hoặc circuit trong lab / cửa sổ bảo trì | Route primary rút, VPN active, IDC và cloud đổi next hop, RTO đo được |
| **F2: Lỗi một tunnel VPN** | Ngắt một IPsec tunnel khi đang chạy VPN backup | Tunnel còn lại tiếp tục, bảng route và session ổn định |
| **F3: Lỗi cả hai Express Connect** | Mô phỏng hỏng cả đường riêng theo kế hoạch | VPN duy trì tải tối thiểu; không blackhole |
| **F4: Phục hồi primary** | Khôi phục BGP/circuit | Traffic chuyển về Express Connect như thiết kế; không flapping hoặc route loop |
| **F5: Route leak** | Trong lab thử công bố một prefix không nằm whitelist | Router/TR reject, không lan sang VPC hoặc IDC khác |
| **F6: Liên vùng gián đoạn** | Trong lab cô lập inter-region connection | Route Tokyo rút hoặc không khả dụng; ứng dụng có phương án xử lý |
| **F7: Firewall bất đối xứng** | Cho phép hai đường không đồng chất khi thay route | Không có session drop ngoài ngưỡng SLO; log chỉ rõ đường đi/về |

**Đo thời gian hội tụ:**

~~~text
t0 = thời điểm đường chính được làm lỗi
t1 = lúc BGP/health detector xác nhận lỗi
t2 = lúc route best path đổi sang backup ở hai phía
t3 = lúc synthetic application probe thành công ổn định

Thời gian phát hiện   = t1 - t0
Thời gian đổi route   = t2 - t1
Thời gian phục hồi E2E = t3 - t0
~~~

Không đồng nhất **BGP convergence time** với **RTO của ứng dụng**. Một truy vấn có thể timeout hoặc phải retry ngay cả sau khi route mới đã vào FIB. Cần ghi packet loss, latency, RTO ứng dụng và tác động tới connection pool.

### Checklist phê duyệt diễn tập

- Kiểm thử trên lab/staging trước; production phải có thời điểm bảo trì và người điều hành được ủy quyền.
- Chụp lại **route table/next hop/propagation/routing policy** trước khi thay đổi.
- Có đường quản trị out-of-band để không mất quyền điều khiển thiết bị khi cắt tuyến.
- Có điều kiện dừng và rollback: ví dụ lỗi vượt RTO hoặc mất cả chiều trả lời.
- So sánh packet capture/flow logs trên cả hai phía khi có blackhole/asymmetry; không chứa dữ liệu nhạy cảm trong log chia sẻ.

## 11. Giám sát, cảnh báo và chi phí

| Nguồn quan sát | Tín hiệu nên thu thập | Hành động khi bất thường |
| --- | --- | --- |
| **Express Connect/VBR/ECR** | Port/circuit UP-DOWN, BGP neighbor, health check, traffic từng circuit | Xác định lỗi vật lý, peer hay route selection |
| **VPN** | Tunnel UP/DOWN, Phase 1/2, BGP neighbor, packet loss/throughput | Xem backup còn tải được không; cảnh báo sớm khi backup hỏng |
| **CEN/TR** | Route entry Available/Candidate, source/next hop, route propagation, route policy match | So route giữa trước/sau và tìm route leak/blackhole |
| **CloudMonitor** | Bandwidth, packets, connection và alarm theo sản phẩm | Phát hiện traffic dồn sang backup, nghẽn hoặc giảm throughput |
| **Network Intelligence Service (NIS)** | Path analysis và connection diagnostics nếu được hỗ trợ | Truy tìm hop/route/firewall làm gãy kết nối |
| **CPE/IdP/Firewall logs** | BGP notification, ASN/prefix rejected, session drop, NAT state | Tìm nguyên nhân và đối chiếu hai chiều |
| **Application synthetic probes** | Availability, RTO, RTT, lỗi TLS/DB/RPC | Chứng minh dịch vụ phục hồi, không chỉ link UP |
| **Billing** | Giờ sử dụng Express Connect, TR attachment, VPN, CDT liên vùng và data processing | Kiểm soát tổng chi phí HA và traffic lúc failover |

Các luồng reroute qua VPN có thể chịu **throughput thấp hơn, latency cao hơn và Internet charges**. Kết nối liên vùng qua CEN có thể phát sinh **connection fee, data processing fee, inter-region traffic/bandwidth charges** theo cấu hình. Thiết kế dự phòng phải tính **công suất đường backup và chi phí khi hoạt động kéo dài**, không chỉ chi phí ngày bình thường.

Đối với vận hành liên tục, tạo cảnh báo cho cả **primary down** lẫn **backup down khi primary vẫn chạy**; trường hợp thứ hai dễ bị bỏ qua cho đến ngày cần failover. Theo dõi tần suất route change/flap và cảnh báo route bất ngờ hoặc route table tăng số lượng prefix vượt chuẩn.

## 12. Các lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân có thể xảy ra | Cách xác minh / sửa |
| --- | --- | --- |
| VPN tunnel UP nhưng không ping được ECS | TR chưa học route, VPC thiếu return route, SG/ACL chặn | Đối chiếu route table IDC → VPN → TR → VPC và chiều ngược |
| Cắt Express Connect, traffic không chuyển sang VPN | IDC không có backup route, TR chưa học VPN route, preference sai | Kiểm tra BGP, next hop và hai chiều route đồng prefix |
| Chỉ một subnet thất bại | More-specific prefix ở route khác, VPC custom table hoặc policy khác | So longest prefix, không chỉ so route aggregate |
| Kết nối chập chờn sau khi primary hồi phục | Route được tái quảng bá về nguồn, AS_PATH không được giữ, flap | Chặn quảng bá VBR/VPN-to-VBR/VPN, rà prefix filter và ASN |
| Bật propagation làm đổi đường production | CIDR overlap hoặc static route xung đột; route selection đổi | So diff route table, kiểm tra active/candidate, rollback theo kế hoạch |
| VBR không học route của VBR khác | Default Egress Reject policy của CEN | Chỉ override khi thật sự cần transit; thiết kế whitelist và kiểm thử loop |
| ECMP gây rớt phiên RDS hoặc TLS | Return path khác firewall state, MTU/MSS không đồng nhất | Kiểm tra flow pinning, session synchronization, symmetry, MSS/MTU |
| BGP Established nhưng application vẫn lỗi | Route chưa có trong FIB, ACL/firewall, DNS, đường quay về, lỗi app | Dùng path analysis + probes từ cả IDC và ECS |
| Tokyo đi vòng qua Singapore khi có đường trực tiếp | Route preference/MED/default path chưa phù hợp | Xem ECR/TR route attributes, kiểm tra chính sách và đo latency |
| Hóa đơn tăng đột biến sau failover | Traffic tăng qua VPN/CEN liên vùng hoặc logs | Dùng CloudMonitor + billable item theo connection, region, GB |

## 13. Bài tập thiết kế kiến trúc

**Bối cảnh:** doanh nghiệp có IDC tại Việt Nam với prefix **172.20.0.0/16**, hai circuit Express Connect do hai ISP cung cấp vào Singapore, và IPsec-VPN qua Internet để dự phòng. VPC production Singapore là **10.40.0.0/16**, VPC phục hồi Tokyo là **10.50.0.0/16**. IDC còn kết nối với một data center thứ hai bằng WAN riêng.

**Nhiệm vụ:**

1. Vẽ sơ đồ ít nhất **hai miền lỗi vật lý độc lập**; giải thích trường hợp hai circuit vẫn cùng SPOF do cắm chung một CPE.
2. Chọn **active/standby** hay **ECMP** cho hai Express Connect circuit; xác định VPN đứng ở đâu và băng thông tối thiểu cần có khi takeover.
3. Lập bảng route yêu cầu trên **IDC CPE, VBR/ECR, TR Singapore, VPC Singapore, TR Tokyo và VPC Tokyo** cho cả chiều đi và chiều trả lời.
4. Đề xuất **prefix allowlist inbound/outbound** để **172.20.0.0/16** không được học lại từ đường VBR thứ hai hoặc WAN IDC thứ hai.
5. Giải thích tại sao route **172.20.5.0/24 qua VPN** sẽ có thể thắng route **172.20.0.0/16 qua Express Connect**, dù Express Connect được ưu tiên ở cùng prefix.
6. Ghi rõ vai trò của **CEN default Egress Reject policy**, hệ quả nếu override sai và cách kiểm tra route flapping khi primary trở lại.
7. Lập kịch bản test khi **một Express Connect down**, **cả hai Express Connect down**, **một VPN tunnel down**, **route leak** và **liên vùng Tokyo gián đoạn**. Đặt tiêu chí đo RTO và tối thiểu hai phép thử ứng dụng end-to-end.
8. Liệt kê chi phí có thể tăng khi traffic chuyển qua VPN/inter-region và metric cần lấy để chứng minh điều đó.

**Tiêu chí hoàn thành:** người học giải thích được *vì sao* đường backup được chọn, chứng minh được **route hai chiều**, chặn được **route quay lại nguồn**, biết tính giới hạn đường backup, quan sát route state và có kế hoạch khôi phục khi failover không thành công.

### Gợi ý đáp án kiểm tra

- Prefix IDC **172.20.0.0/16** được công bố ra cloud trên các kết nối được phép; khi IDC nhận từ cloud prefix chính mình, **reject** để tránh phản hồi route ngược.
- Prefix VPC **10.40.0.0/16**, **10.50.0.0/16** được công bố về IDC nếu chính sách cho phép; liên vùng chỉ đồng bộ đúng tập CIDR này.
- Khi Express Connect primary rút route, **TR và CPE** đều cần chọn VPN còn hoạt động. Nếu chỉ một phía đổi đường, ứng dụng có thể lỗi do blackhole hoặc firewall state.
- **Longest prefix match** khiến **172.20.5.0/24** cụ thể hơn được chọn trước **172.20.0.0/16**, dù hai tuyến có độ ưu tiên BGP khác nhau.
- **Default Reject** VBR/VPN-to-VBR/VPN được giữ trừ khi đã thiết kế rõ transit giữa data center; nếu phải override, bổ sung allowlist, giám sát và test route loop.

## 14. Tài liệu chính thức để tra cứu và cập nhật cấu hình

- [Cloud Enterprise Network — How transit routers work](https://www.alibabacloud.com/help/en/cen/product-overview/how-transit-routers-work) — route tables, association, learning, propagation, và default Egress Reject policy.
- [CEN — Route propagation](https://www.alibabacloud.com/help/en/cen/user-guide/route-learning) — route nào được học từ VPC/VBR/VPN/inter-region và ảnh hưởng khi bật propagation.
- [CEN — Routing policies](https://www.alibabacloud.com/help/en/cen/user-guide/routing-policy-overview/) và [Use routing policies](https://www.alibabacloud.com/help/en/cen/user-guide/work-with-routing-policies) — Ingress/Egress, permit/reject, priority, AS_PATH và community.
- [VPN Gateway — Express Connect and IPsec-VPN as primary and backup links](https://www.alibabacloud.com/help/en/vpn/sub-product-ipsec-vpn/use-cases/express-connect-as-primary-and-ipsec-vpn-as-backup) — kiến trúc hybrid, thứ tự ưu tiên hai chiều, diễn tập failover/failback.
- [VPN Gateway — Configure routes for an IPsec-VPN connection (Transit Router)](https://www.alibabacloud.com/help/en/vpn/sub-product-ipsec-vpn/user-guide/configure-a-route-for-an-ipsec-vpn-connection) — dynamic BGP/static route, dual tunnel và yêu cầu ECMP.
- [CEN — Create VPN connection](https://www.alibabacloud.com/help/en/cen/user-guide/attach-an-ipsec-vpn-connection-to-a-transit-router) — VPN gắn Enterprise Edition TR và dual-tunnel mode.
- [Express Connect — Configure health checks](https://www.alibabacloud.com/help/en/cen/user-guide/configure-health-checks-1) và [Configure a failover group](https://www.alibabacloud.com/help/en/express-connect/user-guide/configure-a-failover-group) — VBR probe, Switch Route, BFD và fast failover.
- [Express Connect — Route map for ECR](https://www.alibabacloud.com/help/en/express-connect/user-guide/ecr-route-map) — route filtering và AS_PATH prepend.
- [Express Connect — Scenarios in which you need to avoid attaching VBRs to CEN](https://www.alibabacloud.com/help/en/express-connect/scenarios-in-which-you-need-to-avoid-attaching-vbrs-to-cen) — cảnh báo BGP loop/route flapping khi một số thiết bị không bảo toàn AS_PATH.
- [Express Connect — FAQ](https://www.alibabacloud.com/help/en/express-connect/support/faq-about-connections-over-express-connect-circuits) — dự phòng hai circuit và ECMP.
- [Express Connect — Configure multi-path routing with MED](https://www.alibabacloud.com/help/en/express-connect/use-cases/multi-path-routing-between-ecr-and-tr-by-setting-med) — điều khiển tuyến giữa ECR và nhiều TR/region.

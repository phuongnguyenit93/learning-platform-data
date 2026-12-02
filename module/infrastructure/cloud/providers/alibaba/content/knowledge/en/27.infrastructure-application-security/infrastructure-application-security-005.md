# Cloud Firewall và kiểm soát lưu lượng qua biên mạng

Một hệ thống Java trên Alibaba Cloud có thể dùng ECS hoặc ACK để chạy Spring Boot, ALB để nhận HTTPS, RDS để lưu dữ liệu, OSS để chứa tệp và NAT Gateway để kết nối tới dịch vụ ngoài. Dù đã đặt các máy chủ trong VPC và gắn security group, hệ thống vẫn có các **biên mạng** cần kiểm soát: Internet vào tài nguyên công khai, ứng dụng đi ra Internet, kết nối giữa các VPC và các luồng giao tiếp nội bộ. Nếu thiếu kiểm soát, máy bị xâm nhập có thể gọi máy chủ điều khiển bên ngoài, quét những VPC khác hoặc tải dữ liệu ra ngoài; nếu cấu hình chính sách quá rộng hoặc áp sai thứ tự, dịch vụ Java có thể mất kết nối tới dependency hợp lệ.

**Alibaba Cloud Cloud Firewall** là dịch vụ firewall quản lý tập trung, hỗ trợ kiểm soát kết nối và phát hiện/phòng ngừa xâm nhập tại các điểm biên phù hợp với topology. Bài học thuộc chương **Bảo vệ hạ tầng và ứng dụng** của module **CLOUD_PROVIDERS_ALIBABA**, gắn với mục tiêu thiết kế và vận hành tài khoản, RAM, VPC, ECS, OSS, cơ sở dữ liệu, container, serverless và tích hợp sự kiện một cách an toàn, mở rộng được, quan sát được và có chi phí kiểm soát. Trọng tâm không phải “mở cổng rồi test cho chạy”, mà là **định nghĩa luồng hợp lệ, áp chính sách ở đúng biên, quan sát trước khi chặn và xác minh đường đi thật**.

Các chức năng, Region và loại firewall được hỗ trợ phụ thuộc **edition, billing mode và kiến trúc mạng**. Ví dụ là kịch bản học tập trong sandbox, không phải playbook thay đổi production mà không cần đánh giá rủi ro.

## 1. Mục tiêu học tập

Sau khi hoàn thành bài, người học có thể:

1. Phân biệt **north–south traffic** (Internet ↔ hệ thống cloud), **east–west traffic** (giữa các mạng/tài nguyên nội bộ) và lưu lượng **egress** qua NAT.
2. Chọn Internet Firewall, NAT Firewall, VPC Firewall hoặc security group/“internal firewall” phù hợp từng đường đi, nhận ra trường hợp lưu lượng **không đi qua** Cloud Firewall.
3. Hiểu thứ tự xét ACL, hành động Allow/Monitor/Deny, quy tắc ưu tiên và điểm đặc biệt: **Cloud Firewall ACL mặc định cho phép traffic không khớp chính sách**.
4. Phân biệt ACL với IPS/threat intelligence, WAF, Anti-DDoS, security group, Kubernetes NetworkPolicy và quyền RAM.
5. Thiết kế tập chính sách inbound/outbound theo quyền tối thiểu, không làm gián đoạn đường quản trị, DNS, update, monitoring và các dịch vụ phụ thuộc.
6. Triển khai thay đổi có kiểm soát: inventory → đo traffic → Monitor → rule cụ thể → deny có phạm vi → xác minh → rollback.
7. Sử dụng traffic logs, IPS events, operation logs và SLS để điều tra việc allow/drop, theo dõi rủi ro và kiểm soát chi phí.
8. Thực hành bảo vệ một ứng dụng Spring Boot trên ECS/ACK, kiểm thử các trường hợp bình thường và bị chặn, giải thích sự cố theo từng tầng.

## 2. Biên mạng là gì và tại sao cần bảo vệ?

Trong môi trường cloud, địa chỉ IP riêng không tự bảo đảm an toàn. Một ECS không có public IP vẫn có thể **chủ động kết nối Internet qua NAT Gateway**; hai VPC riêng có thể liên lạc qua Cloud Enterprise Network (CEN), VPC peering hoặc đường kết nối hybrid; một Pod ACK có thể đi tới RDS bằng địa chỉ riêng. Cần hỏi **ai khởi tạo phiên, qua đâu và truy cập tài nguyên nào**.

| Loại traffic | Ví dụ | Mục tiêu bảo vệ |
|---|---|---|
| **Inbound north–south** | Client Internet → EIP/ALB/CLB/ECS public | Giảm bề mặt lộ dịch vụ; chỉ công khai port/nguồn cần thiết |
| **Outbound north–south** | ECS/Pod → dịch vụ public, OSS public endpoint, package registry | Chặn domain/IP nguy hiểm, hạn lưu lượng ra ngoài và exfiltration |
| **NAT egress** | ECS không public IP → Internet NAT Gateway → SaaS API | Quản lý đường ra chung của private workloads |
| **East–west liên VPC** | VPC ứng dụng → VPC dữ liệu qua CEN | Chặn truy cập ngang trái phép, phân đoạn các trust zone |
| **Đường hybrid** | VPC ↔ IDC/on-prem qua VBR/CEN | Kiểm soát kết nối qua biên cloud–datacenter |
| **Nội bộ cùng VPC** | ECS API → RDS cùng VPC, Pod → Pod | Ưu tiên security group/NetworkPolicy/NACL và các cơ chế nội bộ phù hợp |

**Không được suy luận rằng mọi packet trong cùng VPC đều đi qua VPC Firewall.** Phạm vi VPC Firewall cụ thể phụ thuộc topology CEN/transit router/peering và cách đưa traffic qua firewall. Đối với giao tiếp trực tiếp cùng VPC không qua điểm được bảo vệ, dùng security group, NACL hoặc Kubernetes NetworkPolicy tùy lớp. Một số khả năng phân đoạn trong VPC có điều kiện hỗ trợ riêng; luôn kiểm tra sơ đồ đường đi và tài liệu Region/edition.

## 3. Tổng quan các loại Cloud Firewall

Theo tài liệu Alibaba Cloud Cloud Firewall, bốn nhóm kiểm soát cần phân biệt:

| Loại | Đường lưu lượng điển hình | Cần có | Không được kỳ vọng |
|---|---|---|---|
| **Internet Firewall** | Lưu lượng đi qua ranh giới Internet của public assets được bảo vệ | Bật protection cho từng asset/IP được hỗ trợ; rule inbound/outbound | Tự quản lý mọi packet riêng trong VPC hoặc mọi asset chưa bật protection |
| **NAT Firewall** | Private ECS/ACK/ECI ra Internet **qua Internet NAT Gateway đã gắn NAT Firewall** | Gateway, route/Region hỗ trợ, firewall active | Quan sát egress không đi qua NAT Gateway này |
| **VPC Firewall** | Liên VPC, VPC–IDC/hybrid qua CEN/VBR/peering theo topology hỗ trợ | Edition, route/attachment và traffic diversion đúng; quyền cross-account nếu có | Tự phân đoạn mọi kết nối Pod–Pod/cùng VPC không qua biên |
| **Internal firewall / Security Group Control** | Lưu lượng vào/ra ECS theo security group | Security group được áp đúng ENI/instance; rule publish | Đồng nghĩa với một firewall VPC inline cho mọi giao tiếp nội bộ |

Ngoài ra sản phẩm có thể cung cấp **DNS firewall**, explicit proxy và các tính năng mở rộng theo phiên bản/edition. Chúng không nên được tính là đã bảo vệ chỉ vì tài khoản mua Cloud Firewall. Chọn chức năng dựa vào luồng traffic và điều kiện hỗ trợ thực tế.

### 3.1. Sơ đồ luồng mạng

~~~mermaid
flowchart LR
    NET["Internet"] -->|"Inbound HTTPS"| IF["Internet Firewall"]
    IF --> ALB["Public ALB/CLB hoặc ECS public"]
    ALB --> API["Spring Boot trên ECS/ACK"]
    API -->|"Private SQL"| RDS["RDS private"]
    API -->|"Egress qua NAT"| NAT["Internet NAT Gateway"]
    NAT --> NF["NAT Firewall"]
    NF --> EXT["External SaaS / update repository"]
    API -->|"CEN / TR"| VF["VPC Firewall"]
    VF --> OTH["VPC khác / IDC"]
    SG["Security Group / NetworkPolicy"] -. "Kiểm soát tài nguyên nội bộ" .-> API
    SG -. "Bảo vệ đường RDS" .-> RDS
~~~

Sơ đồ mô tả **điểm kiểm soát logic**, không cam kết thứ tự thiết bị trong mọi topology. Với một số sản phẩm public load balancer, danh sách asset/đường chuyển tiếp và khả năng bật Internet Firewall phải được xác minh trong console. NAT Firewall có thể được triển khai theo cơ chế redirect/attachment do sản phẩm quản lý. Không tự sửa route table trên production dựa vào sơ đồ minh họa.

### 3.2. Các lớp cùng phối hợp

- **RAM/STS**: ai có quyền tạo/chỉnh firewall, ECS, VPC, NAT, route và đọc log.
- **VPC route/vSwitch/NACL**: lưu lượng có đường đi nào, phân đoạn subnet.
- **Security group**: lọc inbound/outbound ở ENI/instance, quy định port và nguồn/đích.
- **Cloud Firewall ACL**: kiểm soát luồng tại biên đã bật bảo vệ; cho phép, giám sát hoặc chặn.
- **Cloud Firewall IPS**: nhận diện hành vi/tấn công theo threat intelligence và signatures; có mode riêng.
- **WAF**: phòng vệ ở ứng dụng web (HTTP/HTTPS L7), ví dụ bot, SQL injection, request bất thường.
- **Anti-DDoS**: xử lý lưu lượng tấn công quy mô lớn, ưu tiên bảo toàn khả dụng của kết nối public.
- **Ứng dụng Java**: JWT/OIDC, RBAC/ABAC, validation, rate limit, secure headers, query authorization.

**Một rule firewall Allow không chứng minh endpoint ứng dụng đã an toàn.** Ngược lại, firewall Deny có thể làm một API “không gọi được RDS” nhưng nguyên nhân khác vẫn là security group, route, DNS hoặc JDBC credential.

## 4. Khả năng hỗ trợ và lựa chọn edition

Alibaba Cloud Cloud Firewall có nhiều phương thức mua:

| Loại cung cấp | Phạm vi thường gặp theo tài liệu 2026 | Cảnh báo |
|---|---|---|
| **Pay-as-you-go** | Internet/NAT và VPC Firewall có thể dùng theo tính năng/đơn vị đã mua | Phí theo instance, traffic, chức năng và chính sách áp dụng |
| **Premium subscription** | Phù hợp tập trung north–south; Internet và NAT Firewall | **Không hỗ trợ VPC Firewall** theo bảng so sánh edition |
| **Enterprise subscription** | Internet/NAT/VPC, phạm vi enterprise và kết nối liên VPC | Chi phí, quota và bandwidth cao hơn, cần thiết kế topology |
| **Ultimate subscription** | Khả năng enterprise và quy mô lớn hơn | Không phải mọi tính năng/Region đều mặc định khả dụng |

Từ **15/10/2025**, bảng tài liệu mô tả Billing 2.0 cho các giao dịch mua mới; khách hàng cũ có thể còn Billing 1.0. Vì vậy phải đọc đúng **billing mode, instance specification, bandwidth/traffic, rule quota, log analysis và supported Regions** trên account đang sử dụng. Không dùng giá niêm yết từ một Region hay bản cũ để cam kết chi phí.

Một cách tính **số firewall instances** trong Billing 2.0 phụ thuộc loại: Internet Firewall thường theo Region được bảo vệ; NAT Firewall theo NAT Gateway; VPC Firewall theo kết nối/transit router/VPC peering tương ứng; multi-account có thể cộng thêm instance theo thành viên. Điều này khiến thiết kế mạng, số gateway và số Region ảnh hưởng tới hóa đơn.

### 4.1. Những câu hỏi phải trả lời trước khi mua/bật

1. Đang cần bảo vệ public IP, NAT egress hay CEN/peering?
2. Vùng triển khai của ECS/ACK/NAT/Transit Router có nằm trong danh sách **Region supported** không?
3. Loại instance ALB/CLB/EIP/NAT/VPC topology có được kiểm tra trong Cloud Firewall console không?
4. Quy mô bandwidth peak thực tế bao nhiêu, có spike vào giờ khuyến mãi hoặc batch transfer không?
5. Hạn mức policies, IP address books, log analysis/SLS và số member accounts ra sao?
6. Có đường quản trị dự phòng và rollback đã được duyệt khi bật VPC/NAT firewall không?

## 5. Quy tắc sống còn: bật firewall không có nghĩa là default-deny

Đây là điểm dễ hiểu sai nhất: tài liệu Cloud Firewall nêu rõ **nếu chưa cấu hình ACL**, lưu lượng đi qua Internet/NAT/VPC firewall **được cho phép mặc định**. Với ACL đã cấu hình, firewall xét rule theo **độ ưu tiên**; gặp rule khớp thì thực thi action và dừng; **không khớp rule nào thì vẫn Allow**. <u>Do đó muốn “chỉ cho phép nguồn/port cần thiết” phải có các rule từ chối thích hợp ở cuối.</u>

~~~mermaid
flowchart TD
    PK["Traffic đi qua firewall đang bảo vệ"] --> RULE["Xét ACL theo thứ tự ưu tiên"]
    RULE --> MATCH{"Có rule khớp?"}
    MATCH -->|"Có"| ACT["Allow / Monitor / Deny theo rule"]
    MATCH -->|"Không"| NEXT{"Còn rule?"}
    NEXT -->|"Có"| RULE
    NEXT -->|"Không"| ALLOW["Allow mặc định của ACL"]
    ACT --> STOP["Dừng xét ACL"]
~~~

**Lưu ý quan trọng:** “ACL default-Allow” là cơ chế xét **access-control policies**, không có nghĩa **IPS** sẽ không chặn malicious traffic. Threat engine IPS có mode và quy tắc riêng; một request cũng có thể bị security group, WAF hoặc hệ thống khác chặn. Không dùng một câu “Cloud Firewall mặc định Allow” để suy ra toàn bộ đường mạng luôn thông.

### 5.1. Các thành phần của rule

| Trường | Ý nghĩa | Ví dụ minh họa |
|---|---|---|
| Source | IP/CIDR, IP address book, và một số mode có region | `198.51.100.0/24` |
| Destination | IP/CIDR, address book, domain hoặc region tùy biên/mode | `203.0.113.20/32` |
| Protocol | TCP, UDP, ICMP, ANY hoặc app protocol khi được hỗ trợ | TCP |
| Destination port | Một port, khoảng port hoặc ANY | TCP 443 |
| Application | HTTP/HTTPS/TLS hoặc nhận diện protocol khác nếu engine hỗ trợ | HTTPS |
| Direction/boundary | Inbound/outbound tại Internet, NAT hoặc liên VPC | Internet Inbound |
| Action | Allow, Monitor, Deny/Drop | Monitor |
| Priority | Giá trị/nhóm ưu tiên, số nhỏ hơn ưu tiên cao hơn trong mô hình policy | 1 trước 50 |
| Validity/enable | Rule active, theo lịch hoặc khoảng hiệu lực nếu hỗ trợ | Enabled, Always |
| Owner/change ID | Mục đích, ticket, chủ sở hữu | `SEC-CHG-001` |

Các IP `198.51.100.0/24` và `203.0.113.0/24` thuộc dải **dành cho tài liệu**, không phải IP production thật. Trong tài khoản thực, thay bằng CIDR đã xác minh và áp allowlist rõ ràng. Các trường rule hỗ trợ không giống nhau ở mọi firewall: chẳng hạn Internet inbound và NAT outbound khác khả năng dùng region; domain matching còn phụ thuộc khả năng nhận diện application.

### 5.2. Hành động Allow, Monitor và Deny

| Action | Traffic có đi qua không? | Dùng khi nào? |
|---|---|---|
| **Allow** | Có, nếu các lớp khác cũng cho phép | Luồng được duyệt rõ ràng |
| **Monitor** | **Có**; chỉ giám sát/ghi nhận match | Canary/quan sát trước khi chặn, phát hiện luồng phụ thuộc |
| **Deny / Drop** | Không, nếu rule khớp và có hiệu lực | Cấm destination, port, nguồn hoặc toàn bộ lưu lượng ngoài allowlist |

**Monitor không phải “bật protection nhẹ” chặn dần một phần**. Đây là chế độ cho phép traffic và thu thập bằng chứng, sau đó có thể đổi sang Deny nếu đã đánh giá tác động. Trong màn hình UI, Deny/Drop có thể hiển thị tên khác nhau theo biên và phiên bản; hãy đọc đúng hành động được lưu.

### 5.3. Thứ tự rule và thời gian áp chính sách

Theo tài liệu ACL, **priority nhỏ hơn được xét trước**; các rule cụ thể/thường khớp nên đứng trước rule tổng quát. Ví dụ:

| Priority | Source | Destination | Port | Action |
|---:|---|---|---|---|
| 1 | IP gateway được duyệt | Public service IP | TCP 443 | Allow |
| 10 | IP giám sát được duyệt | Public service IP | TCP 443 | Allow |
| 50 | ANY | Public service IP | ANY | Deny |

**Không được đảo thứ tự** thành Deny ANY ở priority 1 rồi Allow ở 10 vì rule đầu sẽ chặn mọi traffic trước khi xét rule cụ thể. Rule Deny trong ví dụ có phạm vi đích là **public service IP**, không phải toàn bộ cloud account, để tránh chặn nhầm asset khác.

Việc tạo/chỉnh/xóa ACL cần thời gian để deploy vào engine: tài liệu nêu thời gian ở mức **vài phút** (trang overview khoảng ba phút; trang cấu hình rule có thể nêu ba đến năm phút). Đừng test ngay tức khắc rồi coi kết quả là chính sách không hiệu lực; kiểm tra trạng thái rule, thời gian propagation và actual traffic log.

## 6. Internet Firewall: kiểm soát public asset

Internet Firewall dành cho **biên public Internet** của tài nguyên được hỗ trợ và đã **bật protection**. Một IP hiển thị trong bảng asset nhưng trạng thái **Unprotected** có thể không chịu ACL/IPS dự kiến và không xuất hiện trong traffic logs của firewall.

### 6.1. Kịch bản public HTTPS

Giả sử một Spring Boot service đứng sau public ALB; chỉ cần công khai HTTPS 443. Thiết kế:

1. Liệt kê tài nguyên public thực sự: ALB/EIP/CLB/ECS và IP nhận ingress; kiểm tra danh sách asset được hỗ trợ.
2. Bật firewall protection cho **đúng tài nguyên/Region**.
3. Quan sát inbound traffic 7–14 ngày (thời gian chỉ gợi ý; thực tế theo chu kỳ nghiệp vụ).
4. Cho phép TCP 443 vào public frontend, giám sát health check/monitor nguồn tin cậy khi thật sự cần.
5. Chặn các port không được phép bằng Deny ở mức thích hợp; không để database/JMX/SSH/Actuator public.
6. Áp **security group** cho backend chỉ nhận traffic từ thành phần ingress đáng tin, không mở trực tiếp port 8080 tới Internet.
7. Dùng WAF cho kiểm soát L7 nếu có yêu cầu chặn bots, SQLi/XSS/HTTP abuse; dùng Anti-DDoS theo mức rủi ro availability.

**Không giả định** inbound HTTP traffic luôn có thể allow theo domain bằng cách đọc `Host` của một request HTTPS mã hóa. Những matching field cần được firewall nhận diện, và với encrypted traffic phải xem mode TLS inspection/application identification.

### 6.2. Cấu hình theo console

Tài liệu sản phẩm hiện hành dùng đường điều hướng đại loại:

- **Firewall → Internet Firewall**: xem asset/protection status.
- **Protect → Access Control → Policy Configuration → Internet Border**: tạo inbound/outbound ACL và chọn priority.
- **Prevention Configuration → IPS Configuration**: cấu hình threat engine mode theo phạm vi.
- **Detection & Response → Log Audit / Log Analysis**: xem traffic/security events.

Tên mục có thể thay đổi theo giao diện/edition. **Rule mới không thay thế việc bật protection cho asset**. Nếu traffic vẫn thông sau Deny, bước đầu tiên là xác minh asset **Protected**, rule **Enabled** và rule đã deploy.

## 7. NAT Firewall: kiểm soát luồng ra Internet của private assets

ECS hoặc ACK không có public IP vẫn có thể tải dữ liệu ra ngoài thông qua **Internet NAT Gateway**. NAT Firewall bảo vệ **traffic đi qua NAT Gateway được gắn firewall**, đặc biệt hữu ích để hạn truy cập domain độc hại, khai thác dữ liệu ra ngoài và các kết nối C2.

~~~mermaid
flowchart LR
    POD["ACK Pod / private ECS"] --> ROUTE["VPC route"]
    ROUTE --> NAT["Internet NAT Gateway"]
    NAT --> FW["NAT Firewall"]
    FW --> API["HTTPS SaaS API"]
    FW -. "Deny" .-> BAD["Known malicious host"]
    LOG["NAT traffic logs"] -. "Quan sát" .-> FW
~~~

Đây là đường **egress qua NAT Gateway**. Nếu service dùng endpoint nội bộ, kết nối khác gateway, egress proxy khác hoặc internet path khác, NAT Firewall ở gateway này **không chắc nhìn thấy** traffic đó. Chỉ có policy thì chưa đủ: cần xác minh **route table/egress topology** và firewall status.

### 7.1. Vì sao egress allowlist khó hơn inbound?

Một ứng dụng Java có thể gọi:

- Alibaba Cloud OSS theo endpoint public hoặc internal.
- Alibaba Cloud OpenAPI như STS, KMS hoặc các endpoint quản trị.
- Dịch vụ thanh toán/SaaS webhook và APIs của đối tác.
- Docker/container registry, package repository, thời gian NTP/DNS theo kiến trúc.
- Endpoint báo lỗi/observability và hệ thống kiểm thử certificate/CRL/OCSP tùy client/policy.
- API của model hoặc dịch vụ AI trong Region khác, theo cấu hình sản phẩm.

Nếu lập Deny ANY quá sớm, Pod có thể khởi động được nhưng **pull image, rotate key, gửi log, thanh toán hoặc lấy token** không thành công. Vì vậy cần inventory đích theo FQDN/IP/port, owner, criticality và sự thay đổi IP.

### 7.2. Domain allowlist không đồng nghĩa IP cố định

Dịch vụ SaaS thường dùng CDN, DNS load balancing và IP thay đổi. Domain matching tại firewall phụ thuộc DNS/application visibility, engine mode và khả năng nhận diện TLS. Nếu domain không được nhận diện, **ACL engine Loose** có thể cho phép traffic nhằm ưu tiên availability. Chỉ bật **Strict** sau khi hiểu ảnh hưởng tới traffic unknown và triển khai kiểm thử; không khẳng định Strict luôn an toàn hơn với mọi protocol.

Không “đóng đinh” IP của dịch vụ public động từ kết quả `nslookup` một lần rồi coi là giải pháp bền vững. Ưu tiên cơ chế domain/IP address books được sản phẩm hỗ trợ; với egress cần kiểm soát chặt HTTP host/path, có thể dùng egress proxy/gateway chuyên dụng nếu yêu cầu pháp lý/technical vượt khả năng NAT ACL.

### 7.3. Quy trình đề xuất cho NAT egress

1. Xác nhận SNAT entry và đường đi traffic của ECS/ACK qua đúng Internet NAT Gateway.
2. Bật NAT Firewall trong sandbox, xem asset sync, status, traffic logs.
3. Tạo rule **Monitor** cho các destination dự kiến, thu bằng chứng domain/IP/port và error rate.
4. Tạo Allow rules cho danh sách đích approved, port cần thiết.
5. Cài Deny rule ở phạm vi phù hợp cho destination ngoài allowlist, ưu tiên thấp.
6. Kiểm tra thực tế các lệnh gọi OSS/STS/SaaS và cập nhật IP/domain không bị nhận diện.
7. Giám sát 403/connection timeout và traffic log Drop; rollback theo runbook nếu phát sinh lỗi ngoài dự kiến.

Lưu ý: Nếu mục tiêu là cô lập cụm ACK để không gọi được Internet, cấu hình NAT Firewall chỉ có ý nghĩa với **đường egress qua NAT**; nên dùng thêm Kubernetes NetworkPolicy, SG/NACL và egress architecture tương ứng.

## 8. VPC Firewall: biên kết nối liên VPC và hybrid

VPC Firewall giúp kiểm soát **east–west traffic** ở các luồng liên VPC, VPC–on-prem qua CEN/transit router, VBR và VPC peering theo topology hỗ trợ. Các loại firewall có cách triển khai và phạm vi khác nhau:

| Kiến trúc | Ví dụ luồng | Điểm cần đánh giá |
|---|---|---|
| CEN Enterprise Edition Transit Router | VPC App ↔ VPC Data hoặc ↔ IDC | TR attachment, Region, route/traffic diversion, đường bất đối xứng |
| CEN Basic Edition Transit Router | VPC A ↔ VPC B/VBR theo hỗ trợ | Quota/route, phương án enable/rollback |
| VPC peering / Express Connect | VPC App ↔ VPC Shared Services | Điều kiện cùng/khác Region, cross-account, route propagation |
| Tài nguyên cùng VPC | ECS ↔ RDS, Pod ↔ Pod | **Không mặc định đi qua VPC Firewall này**; dùng SG/NetworkPolicy/NACL |

### 8.1. Kịch bản phân đoạn theo ứng dụng

Giả sử có các trust zones:

~~~text
VPC-APP     10.10.0.0/16  : Spring Boot API / ACK
VPC-DATA    10.20.0.0/16  : RDS/Redis/data services
VPC-SHARED  10.30.0.0/16  : DNS, monitoring, bastion/management

Cho phép (ví dụ, sau khi xác nhận topology):
- APP application subnet -> DATA RDS endpoint TCP 3306
- APP -> SHARED monitoring endpoint TCP 443
- Authorized admin -> SHARED bastion (đúng port quản trị)
- Phản hồi của phiên được stateful engine xử lý theo điều kiện sản phẩm

Từ chối có kiểm soát:
- APP -> DATA ngoài các dịch vụ đã duyệt
- APP -> SHARED quản trị/SSH trực tiếp không qua bastion
- VPC không được phê duyệt -> DATA
~~~

IP và subnet là **minh họa**, không phải cấu hình hiện hữu. Với RDS managed service, hostname/IP có thể thay đổi khi failover; firewall phải được thiết kế để không chặn sai địa chỉ sau failover. Cần xem **khả năng hỗ trợ domain matching tại đúng biên**, database endpoint, routing và SG.

**Không tự đưa toàn bộ lưu lượng giữa các VPC qua firewall bằng cách sửa route tay** khi không chắc topology: nếu forward/reverse paths không đối xứng, connection state có thể bị đánh giá sai. Một số thao tác enable/disable VPC Firewall cần thời gian và có thể ngắt **long-lived connections** ngắn hạn; lập change window và thử trong sandbox trước.

### 8.2. VPC Firewall không thay thế security group

Security group vẫn quyết định quyền truy cập instance/ENI. Cloud Firewall VPC can thiệp vào biên, nhưng rule SG hiện hữu không biến mất khi bật VPC Firewall. Một kết nối có thể được **CFW Allow nhưng SG Deny**. Trong quá trình troubleshooting cần xem cả:

1. DNS resolve hostname đích.
2. Route table và CEN/TR peering attachment.
3. Firewall status/ACL/IPS logs.
4. Security group/NACL của nguồn và đích.
5. Port listener trên instance/database, TLS và auth.

Không dùng lý do “CFW đã Allow” để mở SG `0.0.0.0/0` vào database.

## 9. Internal Firewall và security groups

Với ECS, một security group là lớp bảo vệ gần ENI/instance; ingress/egress rules có thể hạn chế IP/port/protocol. Cloud Firewall cung cấp **security group management/internal firewall** theo edition; cấu hình được đồng bộ thành rules của ECS security group thay vì tự trở thành một dòng firewall inline tương đương VPC Firewall.

Ví dụ nhu cầu:

- Public frontend/ALB nhận 443 từ Internet.
- Backend ECS Spring Boot chỉ nhận 8080 **từ security group/nguồn được duyệt**.
- RDS cho phép 3306 chỉ từ subnet hoặc security group backend theo điều kiện sản phẩm.
- SSH/RDP không mở công khai; dùng bastion/Session Manager và MFA theo policy.

Chính sách nên dựa trên **resource identities, security group references hoặc CIDR được quản lý** khi dịch vụ hỗ trợ, không dựa vào một IP tạm của Pod trong ACK. Với Kubernetes, SG/NACL và **NetworkPolicy** có phạm vi khác nhau: SG kiểm soát ENI/node/pod networking tùy CNI, còn NetworkPolicy áp chọn Pod và network flows khi CNI hỗ trợ thực thi. Không mặc định ACK cluster nào cũng thực thi NetworkPolicy.

## 10. Cloud Firewall IPS và chính sách ACL là hai cơ chế riêng

**ACL** kiểm tra traffic theo source/destination/protocol/port/domain/application và quyết định Allow/Monitor/Deny theo rule. **IPS** kiểm tra dấu hiệu tấn công, threat intelligence, vulnerability exploitation và một số hành vi bất thường khi traffic đi qua engine.

| Khía cạnh | ACL | IPS |
|---|---|---|
| Câu hỏi | Kết nối này có nằm trong chính sách truy cập đã duyệt? | Traffic này có dấu hiệu độc hại/khai thác? |
| Dữ liệu chính | IP, CIDR, port, protocol, domain, application, direction | Signatures, threat intelligence, behavior, virtual patch |
| Action phổ biến | Allow, Monitor, Deny/Drop | Monitor hoặc Block theo threat mode/rule |
| Cấu hình mặc định | Không có policy khớp → **Allow** | Engine có thể mặc định **Block** khi protection được bật theo edition/config |
| Rủi ro sai | Chặn nhầm dịch vụ cần thiết hoặc cho phép quá rộng | False positive IPS có thể ảnh hưởng request hợp lệ |

Theo tài liệu IPS, engine có **Monitor** và **Block** với các mức **Loose/Medium/Strict**. Với một số thiết lập, IPS mặc định bật cơ chế Block khi Cloud Firewall được kích hoạt; phải xác minh cấu hình asset/rule thật, không đoán từ trạng thái license. Nếu đang điều tra vì sao một traffic bị chặn, xem log rule module — **Access Control**, **Threat Intelligence**, **Basic Protection** hoặc **Virtual Patching**.

### 10.1. Tín hiệu IPS khác rule ACL

- ACL Deny 443 có thể chặn cả HTTPS hợp lệ và tấn công, không kiểm tra nội dung.
- IPS Block có thể chặn một pattern khai thác trên TCP 443 đã Allow.
- WAF có khả năng giải mã/kiểm tra HTTP L7 theo cơ chế triển khai; không giả định CFW sẽ thấy toàn bộ request body HTTPS.
- Với outbound Internet, có tính năng **TLS inspection** theo điều kiện sản phẩm; cần đánh giá vấn đề certificate, dữ liệu nhạy cảm, hiệu năng và tuân thủ.
- Theo tài liệu hiện tại, **VPC Firewall không hỗ trợ TLS/SSL decryption inspection như biên Internet**; không xem firewall là giải pháp DLP đầy đủ cho mọi kết nối mã hóa.

Một IPS event không đồng nghĩa nguồn đã chiếm được máy; cần điều tra với Security Center, system logs, Java logs, ARMS traces và các thay đổi deployment.

## 11. WAF, Anti-DDoS, Security Center và Cloud Firewall phối hợp ra sao?

~~~mermaid
flowchart TD
    PUBLIC["Public traffic"] --> DDOS["Anti-DDoS: volumetric protection"]
    DDOS --> CF["Cloud Firewall: network ACL + IPS"]
    CF --> WAF["WAF: web/API traffic inspection"]
    WAF --> ALB["ALB / API Gateway / Ingress"]
    ALB --> APP["Java Spring Boot"]
    APP --> SG["SG / NetworkPolicy"]
    SG --> DB["RDS / internal dependencies"]
~~~

Sơ đồ thể hiện **lớp phòng thủ logic**; **đường đi thật và thứ tự WAF/CFW/Anti-DDoS** phụ thuộc CNAME/DNS, proxy forwarding, public IP mapping, product attachment và cấu hình theo sản phẩm. Không cho rằng cứ mua đủ ba dịch vụ thì mọi request đều đi qua cả ba.

| Nhu cầu | Lớp thường phù hợp | Vì sao |
|---|---|---|
| Chỉ công khai TCP 443 | CFW Internet ACL + SG | Kiểm soát port/nguồn đích |
| Chống SQLi/XSS/bot vào API | WAF + application validation | Ngữ nghĩa HTTP và request content |
| Chống flood DDoS lưu lượng lớn | Anti-DDoS + CDN/ALB capacity | Xử lý volumetric traffic |
| Chặn C2 egress từ private ECS | NAT Firewall IPS/ACL | Kiểm soát đường ra NAT |
| Giới hạn App VPC chỉ gọi Data VPC | VPC Firewall + SG | Phân đoạn mạng liên VPC |
| Khóa quyền gọi OSS/RDS | RAM/STS, SG, database auth | Identity/data permission không phải ACL |
| Bảo vệ Pod trong cùng cluster | Kubernetes NetworkPolicy, service auth, mTLS | Cloud Firewall không tự kiểm tra mọi Pod–Pod flow |
| Phát hiện malware trên host | Security Center, EDR và hardening | Network firewall không thay thế host detection |

## 12. Thiết kế tập chính sách từ ma trận luồng truy cập

Trước khi tạo rule, viết **traffic matrix** có owner và mục đích. Ví dụ cho ứng dụng Java quản lý đơn hàng:

| Flow ID | Source | Destination | Protocol/port | Direction/boundary | Mục đích | Quyết định |
|---|---|---|---|---|---|---|
| F01 | Internet clients | Public ALB | TCP 443 | Internet inbound | HTTPS API | Allow |
| F02 | Internet clients | Public ECS SSH | TCP 22 | Internet inbound | Không cho SSH public | Deny |
| F03 | ACK/ECS backend | RDS private | TCP 3306 | Internal SG/VPC path | SQL | Allow theo SG/DB allowlist |
| F04 | Private app subnet | Payment SaaS | TCP 443 | NAT outbound | Thanh toán | Allow theo đích đã duyệt |
| F05 | Private app subnet | Unknown external IP | ANY | NAT outbound | Không có nghiệp vụ | Monitor → Deny sau đánh giá |
| F06 | App VPC | Data VPC | TCP 3306 | CEN VPC firewall | Truy cập DB service | Allow |
| F07 | App VPC | Data VPC | TCP 22 | CEN VPC firewall | Không cho SSH ngang | Deny |
| F08 | Monitoring agent | SLS/ARMS endpoint | TCP 443 | Outbound path thực | Telemetry | Allow |
| F09 | Bastion | Private backend admin | Port đã duyệt | SG/internal | O&M khẩn cấp | Allow với MFA/audit |

Cần bổ sung **DNS, NTP, image registry, key/token rotation, health check, database failover, STS/KMS và egress của sidecars** nếu tồn tại. Ma trận không được giả định mọi request Java đều qua NAT; nếu gọi OSS internal endpoint thì flow có thể nằm trong VPC và không trùng F04.

### 12.1. Đặc tả chính sách dạng dữ liệu

Có thể lưu quyết định đã phê duyệt trong code review/ticket:

~~~yaml
# POLICY CATALOG MINH HỌA - KHÔNG PHẢI YAML/API CHÍNH THỨC CỦA CLOUDFW
policyId: cfw-nat-prod-allow-payment
environment: production
boundary: nat
direction: outbound
sourceCidr: 10.10.20.0/24
destination: approved-payment.example.invalid
protocol: TCP
port: 443
application: HTTPS
action: Monitor
priority: 10
owner: team-payments
changeTicket: SEC-2026-001
expiresOn: "2026-12-31"
rollbackAction: disable-policy
~~~

Tên miền `approved-payment.example.invalid` không tồn tại, chỉ để minh họa. Đây là **catalog nội bộ**, không được đưa trực tiếp vào `aliyun` CLI hay Cloud Firewall API vì field schema không khớp. Tạo policy qua console/API/Infrastructure-as-Code **theo API thực** sau khi được duyệt.

Bản review nên ghi rõ: account, Region, asset/gateway/VPC firewall ID, source/destination cụ thể, direction, action, priority, effect window, person approving, test plan và rollback plan.

## 13. Quy trình triển khai: inventory → monitor → allow → deny

Thực hành an toàn thường có 7 giai đoạn:

### 13.1. Giai đoạn 1: lập inventory và hiện trạng

- Liệt kê public EIP/ALB/CLB/ECS, Internet NAT Gateway, VPC/CEN/TR/peering.
- Xác định cặp IP/dịch vụ, port, owner, traffic volume, schedule và Region.
- Kiểm tra Cloud Firewall edition, quota, status và Region support.
- Xuất chính sách SG/NACL/network; thiết kế đường emergency management.
- Đối chiếu hệ thống monitoring và alert để phát hiện gián đoạn sau đổi rule.

### 13.2. Giai đoạn 2: bật bảo vệ và quan sát

- Trên sandbox, bật protection cho asset/gateway/firewall phù hợp.
- Xác nhận trạng thái Protected, topology/routing và service health.
- Thu traffic logs và các kết nối ứng dụng hợp lệ theo chu kỳ đủ dài.
- Dùng **Monitor** cho luồng nghi vấn trước khi đổi sang Deny.
- Với VPC Firewall, chọn maintenance window và review route risk; một số thao tác enable/disable có thể ảnh hưởng long-lived sessions.

### 13.3. Giai đoạn 3: xây allowlist cụ thể

- Cho phép nguồn/port/destination đã duyệt; tài liệu ghi rõ owner và change request.
- Đặt rule cụ thể/ưu tiên cao hơn rule deny tổng.
- Đối chiếu IP động, FQDN/CDN và domain identification mode.
- Giữ rule riêng cho observability, authentication, deployment và failover.

### 13.4. Giai đoạn 4: chặn theo phạm vi nhỏ

- Tạo Deny cho một asset/subnet/destination rõ ràng thay vì áp tài khoản toàn cục ngay.
- Phân tích traffic nào sẽ match; kiểm tra thứ tự ưu tiên và rule quota.
- Bật theo đợt/canary, đợi propagation vào engine rồi test.
- Tăng dần phạm vi khi tỉ lệ false positive và mất kết nối thấp.

### 13.5. Giai đoạn 5: xác minh ở nhiều tầng

- Java API health/readiness, RDS query, OSS GET/PUT, payment sandbox, telemetry.
- CFW traffic log và IPS event, SG/NACL log (nếu có).
- ARMS trace/HTTP p95/p99/error rate và CloudMonitor network/RDS metrics.
- DNS resolution, TCP handshake, HTTP/TLS app-layer response.
- Synthetic negative test tới port bị chặn **chỉ trong sandbox**.

### 13.6. Giai đoạn 6: rollout và rollback

- Có snapshot/versioned policy catalog và điểm mốc trước đổi.
- Nếu API mất kết nối, ưu tiên **disable rule cụ thể mới** hoặc revert change đã được phê duyệt; không tắt cả firewall hoặc mở `0.0.0.0/0` vô thời hạn.
- Với VPC Firewall, rollback network/traffic diversion có semantics riêng, có thể không phải click tức thì và có thể làm ngắt kết nối; không dùng unplanned route edit.
- Ghi lại lý do, time window, người chịu trách nhiệm và kết quả sau rollback.

### 13.7. Giai đoạn 7: vận hành định kỳ

- Rà soát rules không có hit, rules quá rộng, exceptions hết hạn.
- Review Internet exposure, outbound anomaly, attack events, false positives.
- Kiểm tra thay đổi topology khi thêm NAT/Region/VPC/peering hay member account.
- Re-test sau thay đổi DNS/CDN, RDS failover, EIP hoặc AKS/ACK network architecture.
- Giám sát chi phí firewall instances, bandwidth/traffic, log retention và quotas.

## 14. Kiểm thử thực tế bằng công cụ mạng và ứng dụng Java

Các lệnh dưới đây **chỉ là phép đo từ máy khách/Pod sandbox được cấp quyền**; không thay đổi security policy và không phải kỹ thuật quét ngoài phạm vi.

### 14.1. Đo DNS và kết nối TCP/HTTPS

~~~bash
# Từ ECS Linux hoặc pod debug được phép trong sandbox
getent hosts api.example.invalid

# Kiểm tra endpoint HTTPS hợp lệ; thay host bằng đích kiểm thử thực
curl -v --connect-timeout 3 --max-time 10 \
  https://api.example.invalid/health

# Kiểm tra kết nối TCP với host đã phê duyệt
nc -vz -w 3 db.test.internal 3306

# Ghi lại địa chỉ nguồn thực nếu đi qua NAT
# (dùng một dịch vụ echo IP do tổ chức tin cậy/kiểm soát)
curl -sS --max-time 5 https://egress-check.example.invalid/
~~~

Các domain `*.example.invalid` là placeholder, **không thể kết nối nếu chưa được thay**. Lệnh `nc` chỉ kiểm tra TCP port mở, không chứng minh JDBC credentials/TLS thành công. `curl -v` có thể in URL/query/header nhạy cảm; trong production chỉ dùng với endpoint và log đã được bảo vệ.

### 14.2. Kiểm tra RDS ở tầng Java

Một network rule cho TCP 3306 có thể Allow nhưng ứng dụng vẫn thất bại vì mật khẩu, quyền database, hostname hoặc JDBC timeout. Spring Boot nên có connection timeout hợp lý và health readiness được kiểm soát.

~~~yaml
spring:
  datasource:
    hikari:
      maximum-pool-size: 12
      connection-timeout: 1500
      validation-timeout: 1000

management:
  endpoint:
    health:
      probes:
        enabled: true
  endpoints:
    web:
      exposure:
        include: health,info
~~~

Đây là cấu hình Spring Boot minh họa, **không phải cấu hình Cloud Firewall**. Không mở actuator health/metrics ra Internet thiếu kiểm soát. Không đặt database password vào YAML bài học.

### 14.3. Kiểm tra API downstream bằng HttpClient Java 17

Ví dụ Java 17 sau dùng `java.net.http.HttpClient` để đo HTTP status và latency. `HttpClient` ở Java 17 **không triển khai AutoCloseable**, vì vậy tạo client dùng lại và không đặt trong `try-with-resources`:

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public final class OutboundProbe {
    public static void main(String[] args) throws Exception {
        // Chỉ tới hostname sandbox đã được duyệt.
        URI url = URI.create(
            "https://approved-api.example.invalid/health");

        HttpClient http = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(3))
            .followRedirects(HttpClient.Redirect.NEVER)
            .build();

        HttpRequest req = HttpRequest.newBuilder(url)
            .timeout(Duration.ofSeconds(8))
            .GET()
            .build();

        long started = System.nanoTime();
        HttpResponse<Void> resp = http.send(req,
            HttpResponse.BodyHandlers.discarding());

        long elapsedMs = Duration.ofNanos(
            System.nanoTime() - started).toMillis();
        System.out.println("status=" + resp.statusCode()
            + " latencyMs=" + elapsedMs);
    }
}
~~~

**Không test bằng hostname chỉ định từ user/model** vì dễ phát sinh SSRF/scan nhầm. Một lỗi `ConnectException` có thể do DNS, route, SG, CFW, network policy hay server down; không thể kết luận “Cloud Firewall chặn” chỉ từ stack trace.

## 15. Thứ tự điều tra khi kết nối bị chặn

Một chuỗi kiểm tra có thứ tự giúp tránh thay nhầm rule:

~~~mermaid
flowchart TD
    FAIL["Java request timeout / TCP reset / 403"] --> DNS{"DNS đúng host/IP?"}
    DNS -- "Không" --> FIXDNS["Kiểm tra PrivateZone/DNS/Region"]
    DNS -- "Có" --> PATH{"Route và egress path đúng?"}
    PATH -- "Không" --> FIXPATH["VPC route / NAT / CEN / TR"]
    PATH -- "Có" --> PROTECT{"Cloud Firewall bảo vệ asset/path?"}
    PROTECT -- "Không" --> SG["Kiểm tra SG/NACL/NetworkPolicy"]
    PROTECT -- "Có" --> LOG{"CFW traffic / IPS logs?"}
    LOG -- "Drop bởi ACL" --> RULE["Kiểm tra priority/source/dest/port"]
    LOG -- "Drop bởi IPS" --> IPS["Xem threat/virtual patch event"]
    LOG -- "Allow/Monitor" --> SG
    LOG -- "Không có log" --> COVER["Kiểm tra coverage/status/time range"]
    SG --> APP["Đích đang listen? TLS/JDBC/auth đúng?"]
~~~

### 15.1. Một số trường hợp điển hình

| Triệu chứng | Có thể là | Không nên vội làm |
|---|---|---|
| Cloud Firewall không có log | Asset Unprotected, traffic đi đường khác, sai time range/Log Analysis config | Kết luận firewall “bị lỗi” |
| Traffic log Allow nhưng app timeout | SG/NACL, DNS, target không listen, JDBC auth, timeout app | Tăng quyền CFW tùy tiện |
| Traffic log Drop bởi ACL | Source/dest/port hoặc priority sai, terminal Deny quá rộng | Tắt IPS để chữa lỗi ACL |
| Log IPS block nhưng ACL Allow | Threat engine/virtual patch rule đã chặn | Tắt toàn bộ Cloud Firewall |
| NAT policy không có hit | Traffic không đi qua NAT Gateway tương ứng | Cấu hình NAT policy rộng hơn |
| VPC Firewall bật, kết nối dài bị reset | Traffic cutover/route asymmetry/transition | Sửa route table production không có plan |
| HTTPS domain rule không match | Engine Loose/Strict, domain recognition, TLS visibility | Dựa vào Host header luôn được nhận diện |
| TCP port 3306 mở nhưng JDBC 1045 | Sai database credentials/privileges | Mở toàn bộ Internet vào RDS |
| ACK Pod không truy cập RDS | Pod/ENI SG, NetworkPolicy, route, RDS allowlist | Mặc định tất cả lỗi đều do VPC Firewall |

### 15.2. Hiểu hành động trong log

Khi xem Cloud Firewall **Traffic Logs** và **Event Logs**, phân biệt:

- Source/destination IP và port, inbound/outbound, Region, asset, rule ID.
- **Action**: allow/monitor/drop và module quyết định.
- Application identification status, đặc biệt khi dùng domain/HTTPS rule.
- Network bytes, thời gian bắt đầu, session info và hit count khi có.
- Threat severity/signature ở IPS event.
- Thời điểm rule được tạo/đẩy xuống engine.

Một event có action **Allow** từ Cloud Firewall chỉ xác nhận **lớp CFW** không chặn luồng được ghi; không khẳng định kết nối end-to-end thành công. SLS log và Java trace có thể hỗ trợ đối chiếu thời gian/IP/connection 5-tuple, nhưng log ở các sản phẩm có độ trễ, sampling và schema khác nhau.

## 16. Log Audit, Log Analysis và quan sát security events

Theo tài liệu Cloud Firewall 2026, **Log Audit** lưu logs trong khoảng **7 ngày** theo mặc định và cung cấp traffic, IPS/security events, operation logs. Nếu cần lưu lâu, SQL/search mở rộng hoặc export, phải bật **Log Analysis** tích hợp **Alibaba Cloud Simple Log Service (SLS)** và xem phạm vi billable.

| Nhóm log | Dữ liệu hữu ích | Tình huống |
|---|---|---|
| Internet/NAT/VPC Traffic Logs | Source, destination, port, protocol, flow, action, rule ID | Tại sao traffic bị allow/drop |
| IPS Event Logs | Attack category, threat, signature/risk, action | Xác nhận exploit attempt/C2 |
| Operation Logs | Ai tạo/chỉnh/xóa rule, thay đổi setting, thời gian | Audit và rollback thay đổi |
| Log Analysis/SLS | Query/SQL, retention mở rộng, dashboard, export | Forensics và kiểm toán |
| ARMS/Java logs | RequestId, traceId, status, client error | Liên kết triệu chứng ứng dụng với network |

### 16.1. Các loại log_type trong SLS

Tài liệu Log Analysis mô tả một số giá trị `log_type` (khi feature/biên được kích hoạt):

~~~text
internet_log       : Internet firewall IPv4 traffic
ipv6_firewall_log  : Internet firewall IPv6 traffic
nat_firewall_log   : NAT firewall traffic
vpc_firewall_log   : VPC firewall traffic
dns_firewall_log   : DNS firewall traffic
internet_ips_log   : Internet IPS events
vpc_ips_log        : VPC IPS events
~~~

Danh sách trên không có nghĩa tài khoản nào cũng sinh đủ loại log. Tên field khác nhau giữa traffic/event schemas; luôn xem **Data Preview/Log Fields** của Logstore thực trước khi viết SQL hoặc SIEM parser.

Ví dụ câu query **mang tính gợi ý** sau khi đã bật Log Analysis và index field tương ứng:

~~~sql
* | SELECT log_type, count(*) AS events
    GROUP BY log_type
    ORDER BY events DESC
~~~

Để lọc dropped traffic, phải dùng **tên field action/ACL** đúng trong log schema đang nhận; không đoán mọi loại log đều có một field tên `action` giống nhau. Chỉ bật SQL analytics khi dùng loại Logstore/edition hỗ trợ.

### 16.2. Sự khác nhau giữa CFW logs và Java application logs

- CFW nói về **phiên mạng** và rule.
- Java logs nói về **HTTP/JDBC nghiệp vụ** và lỗi SDK.
- ARMS traces cho biết **độ trễ** giữa các đoạn.
- CloudMonitor/RDS metrics cho biết **CPU, throughput, connection saturation**.
- ActionTrail/RAM activity logs giúp xem **thay đổi quyền, network resources** theo tính năng và cấu hình.

Ví dụ một Java HTTP 503 có thể đi kèm CFW Allow và RDS CPU 99% — lúc đó sửa firewall sai hướng. Ngược lại, CFW Drop đúng vì truy cập ngoài allowlist có thể xuất hiện dưới dạng `ConnectException` ở Java; cần xem rule ID để giải thích.

### 16.3. Bảo mật log và retention

IP addresses, domain requests và metadata có thể là dữ liệu nhạy cảm. Không xuất raw logs/tokens/credential vào chat hoặc ticket công khai. Hạn chế IAM/RAM quyền đọc Log Analysis, đặt retention/archival theo policy và xóa bản sao đúng vòng đời. Khi bật TLS inspection, cần kiểm tra nghĩa vụ về dữ liệu của đơn vị vận hành và policy chứng chỉ.

## 17. IPS vận hành: mức chặn, false positive và virtual patching

IPS có thể ngăn các dấu hiệu exploit/bot/C2 trước khi đội ứng dụng vá lỗi, nhưng cần hiểu giới hạn:

1. **Threat intelligence có thể sai hoặc cũ**; false positive có thể chặn đối tác/API hợp lệ.
2. **Monitor mode** phù hợp lúc đánh giá rủi ro, nhưng **không chặn** malicious traffic.
3. **Block Loose/Medium/Strict** khác nhau về độ bao phủ; Strict không luôn phù hợp hệ thống nhạy cảm false positives.
4. **Virtual patching** giảm rủi ro khai thác trong lúc chờ vá, **không thay thế patch hệ điều hành/JDK/Spring Boot**.
5. Với traffic HTTPS mã hóa, khả năng DPI/TLS inspection phụ thuộc biên/mode; không có đảm bảo nhìn thấy toàn bộ nội dung.
6. Threat detection và connection allowlist phục vụ mục đích khác nhau; một IP được Allow ở ACL vẫn có thể bị IPS Block.

Các tình huống cần thử trên sandbox bằng test benign và mẫu được cho phép, không cần phát tán payload khai thác thật:

- CFW ACL chặn một port không được duyệt.
- IPS đánh dấu một flow thử nghiệm được sản phẩm/tài liệu cho phép hoặc xem một event đã xảy ra.
- Chuyển Monitor ↔ Block trên sandbox và kiểm chứng hành động.
- Bật rule exception ở phạm vi nhỏ **khi có bằng chứng false positive**; đặt owner, TTL và audit.
- Xác minh không ảnh hưởng health checks, update service và payment sandbox.

## 18. IAM/RAM, quyền thay đổi policy và môi trường đa tài khoản

Cloud Firewall cần quyền truy xuất thông tin ECS, VPC, SLB, SLS, CEN và các dịch vụ liên quan. Alibaba Cloud dùng **service-linked role** có tên `AliyunServiceRoleForCloudFW`, gắn policy chuyên dụng để dịch vụ vận hành; đây **không phải role cho developer tùy ý assume**.

Quy trình:

1. Người quản trị được ủy quyền kích hoạt Cloud Firewall và cấp service-linked role theo wizard.
2. Gán **RAM role/read-only** cho nhân sự điều tra; chỉ SRE/network-security được chỉnh chính sách theo quy trình change.
3. Tách người đề nghị, người duyệt và automation áp rule khi tính chất công việc yêu cầu.
4. Đối với nhiều Alibaba Cloud accounts, dùng **multi-account management** và Resource Directory/delegated administrator khi edition hỗ trợ.
5. Kiểm tra ủy quyền bổ sung nếu CEN nối tới VPC của account khác; không giả định thêm member account tự hoàn tất mọi cross-account permission.
6. Audit thao tác thay đổi qua Cloud Firewall Operation Logs và cơ chế audit cloud được cấu hình.

**Không** đưa AccessKey có quyền `*:*` vào CI để tạo firewall rules. Khi dùng IaC/automation, ưu tiên RAM role với quyền tối thiểu và pipeline có review/change approval. Một thay đổi deny sai ở biên Internet có thể cắt dịch vụ toàn bộ hệ thống; cần có bảo vệ ngoài việc unit test YAML.

## 19. Ứng dụng Java nên được thiết kế như thế nào khi có firewall?

Cloud Firewall không yêu cầu sửa toàn bộ Spring Boot code, nhưng ứng dụng cần **chịu được mạng bị hạn chế và lỗi tạm thời**.

### 19.1. Timeout rõ ràng

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public final class PartnerClient {
    private final HttpClient http = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(3))
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();

    public int healthStatus() throws Exception {
        URI approved = URI.create(
            "https://partner-test.example.invalid/health");

        HttpRequest req = HttpRequest.newBuilder(approved)
            .timeout(Duration.ofSeconds(8))
            .GET()
            .build();

        return http.send(req,
            HttpResponse.BodyHandlers.discarding()).statusCode();
    }
}
~~~

`partner-test.example.invalid` là placeholder. Sử dụng endpoint/hostname **cố định được duyệt** để tránh SSRF; không dùng URL do người dùng/model trả về cho tool HTTP không qua allowlist. Với Java 17, `HttpClient` không phải kiểu AutoCloseable như các phiên bản mới, nên không viết `try (HttpClient ...)` trong code mẫu.

### 19.2. Retry và circuit breaker

Một rule Deny là thay đổi chính sách, không phải transient network error. Nếu Java liên tục retry 403 policy hoặc timeout đến đích đã bị chặn, hệ thống chỉ tạo thêm tải/chi phí và log nhiễu.

Nên:

- Giới hạn timeout connect/read và **deadline toàn request**.
- Retry hữu hạn với backoff+jitter **chỉ cho lỗi tạm thời được phân loại đúng**.
- Dùng idempotency/đối soát cho thao tác có side effect (gửi tiền, upload OSS, ghi DB).
- Có circuit breaker/bulkhead và rate limiting cho egress API để không tạo storm.
- Ghi `requestId`, `destinationAlias`, `exceptionType`, `elapsedMs`, không log full Authorization headers/signed URLs.
- Phân biệt 403 **HTTP application** với CFW network Drop (thường biểu hiện timeout/reset); CFW không mặc định trả HTTP 403 như một app server.
- Tách readiness/liveness hợp lý để downtime của downstream không gây restart toàn bộ Pod.

### 19.3. Đường quản trị và instrumentation cũng cần Allow

Java API chạy sau ALB và các agents có thể cần:

- Kết nối tới RDS/Redis/Tair private endpoints.
- Gửi logs/traces đến SLS/ARMS.
- Gọi OSS, STS, KMS hoặc endpoints SDK phù hợp.
- Gọi services qua CEN hoặc NAT Gateway.
- Tải container image/JAR dependencies lúc deploy.

Khi triển khai deny-all egress, liệt kê đầy đủ các luồng đó. Nếu mất observability đúng lúc bật firewall, đội vận hành có thể không thấy lỗi và việc rollback khó hơn.

## 20. Quản lý rủi ro khi bật VPC Firewall hoặc thay đổi route

VPC Firewall có thể đòi hỏi điều hướng traffic qua thành phần bảo vệ. Khác với chỉ thêm một inbound rule cho một EIP, thay đổi network path có thể ảnh hưởng nhiều services và kết nối dài.

Trước khi thay:

1. Xuất cấu hình **route tables, transit router attachments, peerings, security groups** và firewall policies liên quan (qua cơ chế quản trị được duyệt).
2. Vẽ nguồn/đích, hướng đi/hướng về, Region, AZ, VPC CIDR; chú ý **asymmetric routes** và overlapping CIDRs.
3. Chọn maintenance window; trao đổi với owner RDS/Java/API/infra.
4. Có canary flow trong VPC sandbox và baseline p95/p99/connection errors.
5. Bật với điều kiện đủ Region/edition/bandwidth/permission; kiểm tra status sau chuyển tiếp.
6. Xác minh cả TCP, UDP/ICMP nếu ứng dụng dùng, và trạng thái long-lived connections.
7. Chỉ mở rộng bảo vệ khi các flows chính đều hoạt động; giữ được khả năng rollback/ticket.

Tài liệu với VPC peering mô tả thao tác enable/disable có thể mất **5–30 phút** tùy route entries và làm một số long-lived connections gián đoạn ngắn. Các topology khác có điều kiện khác nhau. Đừng đặt một SLO “zero downtime” chỉ từ việc wizard cho phép click.

### 20.1. Tránh sửa route ngoài quy trình

Một số VPC Firewall dùng VPC, vSwitch và route tables do dịch vụ tạo/quản lý. Sửa bằng tay các resources đó có thể cắt đường mạng. Khi cần giải quyết sự cố, xem hướng dẫn topology tương ứng hoặc làm việc với Alibaba Cloud Support, **không xóa các ENI/route/security group được quản lý** vì thấy “không thuộc VPC app”.

## 21. Kiểm soát domain, TLS và độ tin cậy của ứng dụng

### 21.1. Domain-based rule có hạn chế

Firewall có thể nhận diện domain nhờ DNS/TLS/application metadata, nhưng không phải lúc nào cũng biết đích FQDN thật. Các trường hợp làm matching khó khăn:

- Client dùng IP trực tiếp, DNS khác hoặc cached DNS.
- HTTPS/TLS, Encrypted ClientHello (ECH) hay traffic không gửi đủ metadata.
- CDN hostname đổi IP thường xuyên.
- HTTP/2 hoặc connection reuse, proxy tunneling.
- Application protocol không được nhận diện hoặc chạy trên port bất thường.

Tài liệu Internet firewall phân biệt **Loose** và **Strict** cho traffic chưa nhận diện. Khi dùng deny theo domain, cần biết không match do rule sai hay do **domain unknown** được engine cho qua. Không coi rule “deny example.com” là bằng chứng tuyệt đối chặn mọi IP có thể phục vụ domain đó.

### 21.2. TLS inspection và quyền riêng tư

TLS inspection có thể cho firewall đọc thêm traffic HTTPS để áp một số chính sách, nhưng tạo ra yêu cầu:

- Chấp thuận chính sách pháp lý/quyền riêng tư trước khi giải mã.
- Phân phối certificate/trust chain đúng với clients.
- Không áp đối với luồng có certificate pinning hay yêu cầu mTLS không được hỗ trợ.
- Đánh giá latency, failure mode và công suất decryption.
- Bảo vệ logs có thể chứa URL hoặc thông tin nhạy cảm.
- Hiểu rõ **biên nào hỗ trợ inspection** và ngoại lệ; không giả định VPC Firewall giải mã TLS.

Trong nhiều trường hợp, chặn egress theo **IP, domain và proxy policy** kết hợp kiến trúc egress cố định đáng tin hơn việc kỳ vọng DPI nhìn thấy tất cả HTTP payload.

## 22. Chi phí và hiệu năng của firewall

Đối với Cloud Firewall, chi phí có thể phụ thuộc edition/billing model, số firewall instances, lượng traffic/bandwidth, policy quota mở rộng, TLS inspection, log analysis/SLS và các chức năng add-on. Ngoài phí trực tiếp:

- Thêm điểm inspection có thể tăng latency hoặc ảnh hưởng throughput khi gần giới hạn.
- Phải chọn năng lực phù hợp với peak và traffic burst, không chỉ average bandwidth.
- Egress qua NAT còn có phí NAT/EIP/data transfer và các dịch vụ liên quan.
- Log Analysis lưu traffic lâu sẽ phát sinh ingest/storage/query costs trong SLS.
- Một rule không hiệu quả có thể tạo request retry từ Java và tăng traffic/chi phí.
- Traffic chuyển vòng/cross-AZ/cross-Region ngoài dự kiến có thể tạo chi phí và latency.

| Thành phần | Kiểm tra trước khi bật | Theo dõi sau khi bật |
|---|---|---|
| Internet Firewall | Assets/Region/IPv4-IPv6/peak bandwidth | Protected assets, drops, latency, 5xx |
| NAT Firewall | NAT gateways, egress routes, SNAT flows | Outbound traffic, unknown domains, drops |
| VPC Firewall | CEN/TR/peering topology, instance count, throughput | East-west sessions, route status, retransmits |
| IPS | Threat engine mode/rules | True positives, false positives, blocked events |
| Log Analysis | Retention, log types, SLS pricing | Daily ingest/storage and query cost |
| Operations | RAM roles, automation ownership | Rule changes, unused rules, audit findings |

**Cost guardrail:** triển khai trong sandbox trước, đặt ngân sách/cảnh báo, đo lượng traffic đại diện, sau đó chọn gói phù hợp. Không giả định PAYG luôn rẻ hoặc subscription luôn rẻ: khối lượng peak và số biên mạng quyết định.

## 23. Bài thực hành: bảo vệ Spring Boot API với Internet, NAT và VPC Firewall

**Bối cảnh học tập:** một ứng dụng Java quản lý đơn hàng chạy trên ECS hoặc ACK; public ALB phục vụ HTTPS, RDS MySQL ở private network; backend gọi payment sandbox qua NAT; một VPC shared services nối qua CEN. Tất cả tạo trong **sandbox account**, có chủ sở hữu và giới hạn chi phí. Đề bài không yêu cầu bật các thay đổi tương ứng trên production.

### Phần A — Inventory và ma trận luồng

1. Vẽ sơ đồ VPC-APP, VPC-DATA, VPC-SHARED, Internet NAT Gateway, public ALB/EIP và đường đi CEN/TR.
2. Liệt kê chính xác source/destination, protocol/port, Region, service owner và nghiệp vụ.
3. Kiểm tra edition Cloud Firewall, Region support, policy/instance quotas và giá theo account.
4. Xác định public asset có được bảo vệ không, NAT Gateway có phải egress path của Pod không, CEN có đi qua VPC Firewall không.
5. Viết allowlist cho HTTPS ingress, DB private, payment sandbox, telemetry và image registry.

### Phần B — Bảo vệ Internet boundary

1. Bật Internet Firewall cho asset sandbox được hỗ trợ.
2. Phát request HTTPS hợp lệ; xem traffic logs và verify protection status.
3. Tạo Monitor rule cho inbound/source chưa rõ, kiểm tra match count.
4. Tạo Allow rule 443 cho phạm vi được phép, Deny các port không có nghiệp vụ tại asset, priority đúng.
5. Test HTTPS success; port không cho phép phải thất bại theo kiểu network.
6. Đối chiếu SG backend: không công khai trực tiếp port 8080 hoặc RDS 3306.

### Phần C — Bảo vệ NAT egress

1. Kiểm tra route từ ECS/ACK private subnet tới Internet NAT Gateway.
2. Bật NAT Firewall trên gateway sandbox tương ứng.
3. Quan sát connections tới payment sandbox, OSS endpoints theo route thực và telemetry.
4. Tạo Monitor rule cho unknown destinations, sau đó allowlist dịch vụ được duyệt.
5. Tạo Deny cho một destination test không cần thiết; kiểm tra traffic log drop và Java timeout/exception.
6. Không dùng real malware/C2 hostname để thử; dùng endpoint sandbox do tổ chức kiểm soát.

### Phần D — VPC Firewall

1. Xác minh topology CEN/TR/peering và VPC Firewall phù hợp edition.
2. Chọn maintenance window sandbox và backup routes/policies.
3. Bật bảo vệ luồng App → Shared VPC, xác minh các flows cần thiết.
4. Cấu hình Allow 443 tới monitoring; Deny SSH không được cấp; giữ port quản trị từ bastion đúng phép.
5. Kiểm tra HTTP/DB service không bị ảnh hưởng, log rule match.
6. Quan sát long-lived connection/route asymmetry và thử rollback đã được duyệt.

### Phần E — Logs, alert và báo cáo

1. Mở Log Audit, tìm traffic log Allow/Monitor/Drop và IPS event nếu có.
2. Kết hợp ARMS Java trace và CloudMonitor RDS/ECS network metrics.
3. Viết alert khi traffic Drop tới payment sandbox tăng bất thường hoặc public port scan tăng mạnh.
4. Kiểm tra RAM policy: developer chỉ read/query, operator mới có quyền chỉnh ACL.
5. Báo cáo trước/sau: protected assets, policy count, blocked attempts, false positive, latency p95/p99, daily traffic volume và ước tính chi phí.
6. Dọn các **rules/tài nguyên test theo ID** và xác minh trạng thái; không xóa log/firewall production.

**Tiêu chí đạt:** người học chỉ ra được traffic nào đi qua từng firewall, giải thích vì sao ACL default-Allow chưa đủ, có allowlist và deny cuối đúng ưu tiên, test kết nối hợp lệ không bị gián đoạn, kết nối cấm bị chặn, có log chứng cứ và rollback/cost plan.

## 24. Ma trận kiểm thử tối thiểu

| ID | Tình huống | Điều cần chứng minh |
|---|---|---|
| T01 | Internet Firewall chưa bật protection cho asset | Rule ACL không tự bảo vệ tài nguyên đó |
| T02 | Firewall bật nhưng không có ACL | Traffic chưa khớp vẫn được Allow theo ACL mặc định |
| T03 | Allow TCP 443 priority cao, Deny ANY priority thấp | HTTPS đúng nguồn hoạt động, port khác bị chặn |
| T04 | Đảo ưu tiên Deny lên trước | Canary test thất bại đúng dự kiến; phát hiện và rollback |
| T05 | Monitor match rule | Traffic vẫn đi qua, có thể phân tích log |
| T06 | Test ngay sau khi tạo rule | Phải đợi propagation/trạng thái active trước khi kết luận |
| T07 | Asset Unprotected | Không thấy traffic logs tương ứng do coverage |
| T08 | CFW Allow nhưng SG Deny | Kết nối vẫn lỗi; điều tra đúng tầng |
| T09 | NAT egress qua gateway đã bảo vệ | Outbound traffic có log và policy match |
| T10 | Egress đi đường khác NAT Gateway đó | NAT Firewall không ghi nhận flow ngoài đường bảo vệ |
| T11 | Domain/IP thay đổi do CDN | Kiểm tra dynamic matching và no accidental drop |
| T12 | IPS Block trên flow ACL Allow | Phân biệt Access Control với IPS event |
| T13 | VPC CEN route asymmetric | Xác minh response path và long-lived connection |
| T14 | Java connect timeout | Không kết luận CFW khi thiếu logs/route evidence |
| T15 | Admin/bastion management flow | Không bị khóa ngoài sau deny-all |
| T16 | Log Audit retention | Có logs 7 ngày mặc định, cần Log Analysis nếu lâu hơn |
| T17 | Không có quyền Cloud Firewall console | RAM user không chỉnh được ACL ngoài quyền |
| T18 | HPA ACK thêm Pods | Các Pods mới vẫn tuân thủ egress architecture và rules |
| T19 | Thêm NAT Gateway hoặc VPC mới | Bảo vệ biên mới không tự suy ra từ biên cũ |
| T20 | Thử rollback rule trên sandbox | Chỉ revert rule mới, không mở rộng toàn bộ quyền |
| T21 | Billing/log ingest tăng do traffic spike | Dashboard/cost alert phát hiện |
| T22 | Multi-account VPC chưa authorize | Không bật được protection hoặc visibility chưa đầy đủ |
| T23 | Health monitor đi qua DNS/STS/SLS | Không bị chặn nhầm bởi policy egress |
| T24 | Rule Deny quá rộng | Được phát hiện trước production rollout |

## 25. Các sai lầm thường gặp

1. **Mua Cloud Firewall rồi tưởng tất cả traffic tự bị chặn mặc định.** ACL không match thì Allow.
2. **Tạo Deny ANY priority cao hơn Allow hợp lệ.** Làm đứt dịch vụ.
3. **Dùng NAT Firewall để bảo vệ kết nối không đi qua NAT Gateway.** Sai vị trí quan sát.
4. **Cho rằng VPC Firewall bảo vệ mọi Pod–Pod/EC2–RDS cùng VPC.** Cần xem traffic path.
5. **Bật VPC Firewall hoặc sửa route CEN không có change window/rollback.** Gây gián đoạn long-lived sessions.
6. **Không kiểm tra Region và edition.** Premium không có VPC Firewall theo bảng edition hiện hành.
7. **Chỉ cấu hình firewall, bỏ qua SG/NACL/NetworkPolicy.** Một lớp Allow không vượt qua Deny ở lớp khác.
8. **Dùng IPS để giải quyết sai ACL.** Hai engine và event logs khác nhau.
9. **Bật IPS Strict mà không đo false positives.** Có thể chặn traffic hợp lệ.
10. **Dựa hoàn toàn vào domain name khi traffic TLS không nhận diện được.** Rule có thể không match.
11. **Chỉ cho phép Internet 443 nhưng quên ứng dụng cần STS/KMS/telemetry/updates.** Làm chức năng gián tiếp hỏng.
12. **Thử tấn công thật hoặc quét port ngoài phạm vi sandbox.** Vi phạm phạm vi kiểm thử.
13. **Bỏ qua log vì “rule đã áp thành công”.** Không có bằng chứng enforcement.
14. **Cho developer quyền quản trị firewall toàn account.** Có thể tự mở biên production.
15. **Không xem billing của instances/traffic/log analysis.** Chi phí vượt dự kiến khi traffic tăng.
16. **Không kiểm tra NAT/IPv6/Region mới khi scale.** Asset mới có thể chưa được bảo vệ.
17. **Thấy Java timeout rồi mở mọi port/IP.** Che nguyên nhân thay vì khắc phục.
18. **Không đặt owner/expiry cho exception rule.** Quyền tạm thời trở thành quyền vĩnh viễn.
19. **Mặc định TLS inspection luôn sẵn có và không có tác dụng phụ.** Có giới hạn công nghệ/chứng chỉ/tuân thủ.
20. **Coi Cloud Firewall thay thế WAF, Anti-DDoS và auth ứng dụng.** Mỗi lớp xử lý rủi ro riêng.

## 26. Checklist trước khi production

- [ ] Đã xác định cloud account, Region, edition, quota và billing mode.
- [ ] Đã vẽ network topology Internet/EIP/ALB/NAT/VPC/CEN/TR/peering/RDS/ACK.
- [ ] Asset/gateway/firewall cần bảo vệ ở trạng thái Protected/Enabled thực tế.
- [ ] Đã phân biệt traffic đi qua firewall với traffic nội bộ không đi qua.
- [ ] Có traffic matrix cho inbound/outbound/east–west, owner và mục đích.
- [ ] Đã kiểm chứng ACL default-Allow, action Monitor/Allow/Deny và thứ tự priority.
- [ ] Mọi Deny phạm vi rộng có allowlist cụ thể đặt trước; có kiểm thử canary.
- [ ] Đường quản trị, health checks, DNS, STS/KMS, OSS, SLS/ARMS và API quan trọng không bị chặn.
- [ ] Security groups, NACL và NetworkPolicy được review cùng CFW policies.
- [ ] IPS mode và mức false-positive risk đã được đánh giá riêng.
- [ ] Đã kiểm tra khả năng domain recognition/TLS visibility và các traffic unknown.
- [ ] Có kế hoạch enable VPC/NAT firewall trong change window, phương án rollback.
- [ ] Đã thử việc allow/deny trên sandbox và đối chiếu Traffic Logs/IPS Events.
- [ ] Có metric theo dõi p95/p99, 5xx, network errors, RDS connections và alert mất telemetry.
- [ ] RAM được phân quyền least privilege; operation logs/audit được lưu theo policy.
- [ ] Đã xác định log retention, bật Log Analysis/SLS khi cần và dự toán chi phí.
- [ ] Có quy trình review rule exceptions, expiry, unused rules và review topology định kỳ.

## 27. Câu hỏi tự kiểm tra

1. North–south traffic khác east–west traffic thế nào?
2. Vì sao ECS không có public IP vẫn có rủi ro kết nối Internet?
3. NAT Firewall có quan sát được kết nối của Pod tới OSS private endpoint không, và tại sao?
4. Bật Internet Firewall mà chưa tạo ACL có tự deny mọi traffic không?
5. Nếu một rule Allow 443 có priority 10 và Deny ANY priority 1 cùng match, điều gì xảy ra?
6. Mode Monitor có chặn request không?
7. Priority nhỏ hơn nghĩa là được xét trước hay sau?
8. Một rule vừa tạo có thể chưa hiệu lực ngay vì yếu tố nào?
9. Internet asset Unprotected ảnh hưởng ra sao tới ACL và traffic logs?
10. Khi CFW Traffic Logs báo Allow nhưng Spring Boot vẫn timeout, cần kiểm tra tiếp những gì?
11. Vì sao VPC Firewall không thay thế toàn bộ SG/NetworkPolicy trong cùng VPC?
12. Với kết nối liên VPC qua CEN/Transit Router, tại sao route asymmetry là rủi ro?
13. Cloud Firewall ACL khác IPS ở mục tiêu và hành động thế nào?
14. IPS Block một request có thể xảy ra dù ACL Allow không?
15. Khi nào cần WAF hoặc Anti-DDoS ngoài Cloud Firewall?
16. Vì sao deny-all egress có thể làm hỏng telemetry, key rotation hoặc payment sandbox?
17. Domain rule trên HTTPS gặp những giới hạn nhận diện nào?
18. Vì sao TLS inspection cần đánh giá privacy và certificate compatibility?
19. Log Audit mặc định và Log Analysis tích hợp SLS khác nhau về retention/chi phí?
20. Quyền IAM của operator Cloud Firewall nên được tách với Java application role thế nào?
21. Số firewall instances tính phí có thể tăng khi thêm Region/NAT Gateway/VPC connections vì sao?
22. Nêu một phương án rollout an toàn từ Monitor sang Deny trên NAT Firewall.
23. Vì sao không thể suy ra error HTTP 403 là do Cloud Firewall Deny?
24. Cần những bằng chứng nào để kết luận “policy chặn chính xác flow dự kiến”?

## 28. Tài liệu tham khảo chính thức

Dưới đây là các nguồn Alibaba Cloud theo phiên bản tài liệu 2026. Tên menu, hỗ trợ chức năng, giá và quota có thể thay đổi theo Region, edition và billing mode.

### Tổng quan và loại firewall

- [Cloud Firewall — What is Cloud Firewall](https://www.alibabacloud.com/help/en/cloud-firewall/cloudfirewall/product-overview/what-is-cloud-firewall) — Internet/NAT/VPC boundaries, ACL/IPS và tích hợp WAF/Anti-DDoS.
- [Cloud Firewall — Feature comparison and edition selection](https://www.alibabacloud.com/help/en/cloud-firewall/cloudfirewall/functions-and-features) — Premium/Enterprise/Ultimate/pay-as-you-go và khả năng VPC Firewall.
- [Cloud Firewall — Supported regions](https://www.alibabacloud.com/help/en/cloud-firewall/cloudfirewall/product-overview/supported-regions) — các biên có khả năng bảo vệ theo Region.
- [Cloud Firewall — Internet firewall](https://www.alibabacloud.com/help/en/cloud-firewall/cloudfirewall/internet-firewall) — public assets, protection status và troubleshooting.
- [Cloud Firewall — NAT Firewall](https://www.alibabacloud.com/help/en/cloud-firewall/cloudfirewall/nat-firewalls) — NAT Gateway egress và chính sách.
- [Cloud Firewall — VPC Firewall overview](https://www.alibabacloud.com/help/en/cloud-firewall/cloudfirewall/overview-of-vpc-firewalls) — CEN/TR, VBR, peering và giới hạn topology.
- [Cloud Firewall — VPC peering protection](https://www.alibabacloud.com/help/en/cloud-firewall/cloudfirewall/configure-a-vpc-firewall-for-vpcs-connected-by-using-an-express-connect-circuit) — enable/disable, route và long-lived connections.

### Access control và intrusion prevention

- [Cloud Firewall — Overview of access control policies](https://www.alibabacloud.com/help/en/cloud-firewall/cloudfirewall/overview-of-access-control-policies) — ACL **default Allow**, match fields, priority và actions.
- [Cloud Firewall — Configure Internet boundary policies](https://www.alibabacloud.com/help/en/cloud-firewall/cloudfirewall/create-inbound-and-outbound-access-control-policies-for-the-internet-firewall) — inbound/outbound, allow/deny/monitor, priority và domain engine.
- [Cloud Firewall — Access control policy examples](https://www.alibabacloud.com/help/en/cloud-firewall/cloudfirewall/use-cases/configure-access-control-policies) — ví dụ cấu hình đúng thứ tự ở Internet/VPC/Internal.
- [Cloud Firewall — IPS configuration](https://www.alibabacloud.com/help/en/cloud-firewall/cloudfirewall/prevention-configuration) — Monitor/Block và mức Loose/Medium/Strict.
- [Cloud Firewall — Intrusion Prevention](https://www.alibabacloud.com/help/en/cloud-firewall/cloudfirewall/intrusion-prevention) — threat detection, TLS inspection và giới hạn.

### Logs, RAM và vận hành

- [Cloud Firewall — Log Audit](https://www.alibabacloud.com/help/en/cloud-firewall/cloudfirewall/log-audit) — Traffic Logs, Event Logs, Operation Logs và retention 7 ngày.
- [Cloud Firewall — Log Analysis overview](https://www.alibabacloud.com/help/en/cloud-firewall/cloudfirewall/overview-of-log-analysis) — SLS integration và retention mở rộng.
- [Cloud Firewall — Log fields](https://www.alibabacloud.com/help/en/cloud-firewall/cloudfirewall/log-fields) — `log_type` theo từng firewall và sự kiện IPS.
- [Cloud Firewall — FAQ about network traffic analysis](https://www.alibabacloud.com/help/en/cloud-firewall/cloudfirewall/faq-about-network-traffic-analysis) — phân biệt CFW allow/drop và security group, lỗi connectivity.
- [Cloud Firewall — Service-linked role authorization](https://www.alibabacloud.com/help/en/cloud-firewall/cloudfirewall/security-and-compliance/authorize-cloud-firewall-to-access-other-cloud-resources) — role `AliyunServiceRoleForCloudFW`.
- [Cloud Firewall — Multi-account management](https://www.alibabacloud.com/help/en/cloud-firewall/cloudfirewall/use-centralized-account-management) — Resource Directory/delegated administrator, policy tập trung.
- [Cloud Firewall — Purchase subscription](https://www.alibabacloud.com/help/en/cloud-firewall/cloudfirewall/purchase-the-cloud-firewall-subscription-edition) — billing model/instances/bandwidth/policy quotas.

**Ghi nhớ:** Cloud Firewall chỉ bảo vệ **lưu lượng thực sự đi qua biên được bật protection**. Quyết định vận hành đúng cần bốn bước: **vẽ topology và inventory → xác định luồng hợp lệ → áp ACL/IPS đúng ưu tiên và đúng điểm → xác minh bằng logs, metrics và bài kiểm thử**. Cloud Firewall là một lớp bảo vệ quan trọng nhưng không thay thế security groups, network policy, WAF, Anti-DDoS, RAM hay xác thực ứng dụng Java.

# Kết hợp DNS và định tuyến cho môi trường hybrid trên Alibaba Cloud

## 1. Bối cảnh, phạm vi và mục tiêu học tập

Một tổ chức triển khai ứng dụng trên **Alibaba Cloud** nhưng vẫn giữ cơ sở dữ liệu cũ, hệ thống ERP, Active Directory hoặc các API nội bộ tại datacenter. Các máy **Elastic Compute Service (ECS)**, container trong **Container Service for Kubernetes (ACK)** và dịch vụ chạy trong **Virtual Private Cloud (VPC)** phải tìm được tên miền dịch vụ on-premises và kết nối tới đúng địa chỉ IP. Chiều ngược lại, máy trong datacenter phải phân giải và truy cập tên miền riêng của hệ thống cloud.

Tình huống thường gặp: lệnh phân giải tên miền trả đúng private IP nhưng ứng dụng vẫn timeout; hoặc kết nối bằng IP được nhưng tên miền không hoạt động. Nguyên nhân nằm ở hai hệ thống có liên quan nhưng được cấu hình độc lập:

- **DNS** trả lời câu hỏi: “Tên dịch vụ này hiện tương ứng với địa chỉ IP nào?”
- **Định tuyến** trả lời câu hỏi: “Gói tin đến địa chỉ IP đó phải đi qua next hop nào, và đường phản hồi có trở về được không?”

Bài này thuộc chương **Kết nối lai và liên vùng** trong mô-đun **CLOUD_PROVIDERS_ALIBABA**. Mục tiêu là thiết kế kết nối an toàn, có thể mở rộng, giám sát được và kiểm soát chi phí khi ứng dụng Alibaba Cloud sử dụng VPC, ECS, OSS, RDS, container, serverless và dịch vụ sự kiện trong một kiến trúc có hạ tầng nội bộ hoặc nhiều region.

Sau bài học, người học có thể:

1. Phân biệt điều khiển DNS và chuyển tiếp IP; giải thích vì sao thành công ở một tầng chưa chứng minh tầng còn lại hoạt động.
2. Lập quy hoạch CIDR, tên miền, DNS authoritative/recursive và đường kết nối giữa VPC và datacenter.
3. Cấu hình **Alibaba Cloud DNS Private DNS (PrivateZone)** với private authoritative zone, **forwarding rule**, **outbound endpoint** và **inbound endpoint**.
4. Mô tả kết nối qua **Cloud Enterprise Network (CEN), Enterprise Edition Transit Router (TR), VPN Gateway, Express Connect/VBR** hoặc phương án private connectivity phù hợp.
5. Kiểm tra tuyến đi và về, route propagation, xung đột CIDR, Security Group, ACL và cổng DNS UDP/TCP 53.
6. Đề xuất cơ chế split-horizon DNS, giới hạn phạm vi zone và tránh vòng lặp forwarder.
7. Chẩn đoán theo lớp: DNS → IP reachability → TCP/TLS → ứng dụng; đánh giá độ trễ, dự phòng, bảo mật và chi phí.

**Phạm vi:** Những cấu hình dưới đây dùng sơ đồ và địa chỉ minh họa. Tên tính năng, quota, quyền và lựa chọn endpoint có thể thay đổi theo region và phiên bản Console/API; luôn kiểm tra tài liệu Alibaba Cloud và mạng thực tế trước khi triển khai production.

## 2. Hai lớp hoạt động phải khớp với nhau

### 2.1. DNS là lớp khám phá dịch vụ

Khi ứng dụng gọi **https://orders.idc.example.com**, trình phân giải DNS trả về một bản ghi A hoặc AAAA, chẳng hạn **172.20.10.20**. Bản ghi có thể được trả từ bộ nhớ đệm, private authoritative zone hoặc DNS server on-premises tùy chính sách truy vấn. DNS không tạo đường kết nối mạng tới IP được trả về.

Các thành phần cần phân biệt:

| Thành phần | Vai trò | Ví dụ hybrid |
|---|---|---|
| DNS client/stub resolver | Gửi truy vấn từ ECS, container hoặc máy on-prem | Ứng dụng chạy trên ECS |
| Recursive resolver | Tìm/forward và cache câu trả lời cho client | DNS mặc định của VPC hoặc corporate resolver |
| Authoritative DNS | Lưu bản ghi chính thức của zone | DNS on-prem quản lý idc.example.com |
| Private authoritative zone | Trả bản ghi riêng trong phạm vi VPC được liên kết | PrivateZone quản lý cloud.example.com |
| Forwarding rule | Chọn DNS đích theo suffix | idc.example.com → DNS on-prem |
| Outbound endpoint | Gửi truy vấn từ Private DNS ra DNS bên ngoài VPC | IP nguồn private cho resolver on-prem |
| Inbound endpoint | Cho resolver on-prem gửi truy vấn tới Private DNS | IP dịch vụ private được cấp trong VPC |

Trên ECS dùng cấu hình mặc định của Alibaba Cloud, DNS nội bộ thường sử dụng **100.100.2.136** và **100.100.2.138**. Khi dùng PrivateZone, thông thường nên giữ DNS mặc định và cấu hình rule/phạm vi ở dịch vụ DNS, thay vì chỉnh mọi ECS sang một máy DNS thủ công. Đối với container và môi trường có custom DNS (ví dụ CoreDNS trong ACK), phải kiểm tra đường truy vấn thực tế vì ứng dụng có thể không gọi trực tiếp hai địa chỉ mặc định.

### 2.2. Định tuyến là lớp truyền dữ liệu

Sau khi có IP **172.20.10.20**, ECS gửi gói TCP đến IP đó. VPC route table, Transit Router, VPN/Express Connect và router on-premises phải đưa gói đi **và đưa phản hồi về**. Security Group, network ACL, firewall, host firewall và dịch vụ đích phải cho phép kết nối.

~~~mermaid
flowchart TD
    A["Ứng dụng: orders.idc.example.com"] --> B["DNS resolver theo suffix và phạm vi"]
    B --> C["Trả A = 172.20.10.20"]
    C --> D["VPC route table: 172.20.0.0/16"]
    D --> E["CEN Transit Router / VPN / Express Connect"]
    E --> F["Router và firewall datacenter"]
    F --> G["API: 172.20.10.20:443"]
    G --> H["Đường phản hồi về 10.30.10.15"]
    H --> I["TCP/TLS và ứng dụng nhận phản hồi"]
~~~

Cần **hai loại reachability** trong cùng một luồng truy cập:

- DNS query từ client hoặc DNS outbound endpoint tới DNS server có thẩm quyền.
- Gói ứng dụng từ client tới IP dịch vụ mà DNS trả về.

Một sơ đồ chỉ thể hiện luồng API nhưng bỏ đường DNS có thể chạy trong phòng lab và lỗi trong production khi cache hết hạn.

### 2.3. Ma trận nhận diện sự cố

| Kết quả kiểm tra | Kết luận ban đầu | Hướng điều tra |
|---|---|---|
| DNS lỗi, kết nối trực tiếp IP thành công | Nhiều khả năng lỗi phân giải | Zone, forward rule, endpoint, cache, cổng DNS |
| DNS đúng IP, kết nối IP timeout | Nhiều khả năng lỗi đường mạng hoặc firewall | Route hai chiều, CEN/VPN, SG/ACL, port |
| DNS và TCP thành công, TLS lỗi | Đường mạng có thể đã thông | SNI, certificate, trust chain, time |
| DNS trả địa chỉ public không mong muốn | Có thể sai view/scope hoặc bypass private resolver | Private zone association, split-horizon, resolver |
| DNS trả private IP cũ | Cache/TTL, nguồn authoritative hoặc đồng bộ bản ghi | Truy vấn từng resolver, kiểm tra thời gian sống |
| Chỉ một chiều kết nối được | Thiếu route/forwarder chiều ngược hoặc firewall | Kiểm tra riêng hai cặp nguồn–đích |

## 3. Kiến trúc ví dụ: Alibaba Cloud và datacenter

Giả sử doanh nghiệp có datacenter tại chỗ và hệ thống ứng dụng cloud trong region **Singapore**. Các CIDR dưới đây là dải private minh họa; phải thay bằng IP plan thực tế, không dùng nếu gây xung đột.

| Thành phần | Giá trị mẫu | Ý nghĩa |
|---|---|---|
| VPC cloud | 10.30.0.0/16 | VPC chạy workload |
| vSwitch ứng dụng | 10.30.10.0/24 | ECS/ACK workload |
| ECS ứng dụng | 10.30.10.15 | Client gọi ERP on-prem |
| vSwitch dùng cho DNS endpoint | 10.30.20.0/24 | Private endpoints, nếu thiết kế cần |
| On-prem network | 172.20.0.0/16 | Mạng datacenter |
| DNS on-prem 1 | 172.20.0.53 | DNS server nội bộ |
| DNS on-prem 2 | 172.20.0.54 | Resolver dự phòng |
| API on-prem | 172.20.10.20:443 | orders.idc.example.com |
| Private DNS cloud zone | cloud.example.com | Do PrivateZone quản lý |
| Private DNS cloud record | api.cloud.example.com → 10.30.10.15 | Tên dịch vụ private |
| Private DNS inbound IP | 10.30.20.53 và 10.30.20.54 | Ví dụ IP do endpoint cấp, chưa phải IP thực |
| DNS outbound source IP | 10.30.20.60 và 10.30.20.61 | Ví dụ IP nguồn endpoint, chưa phải IP thực |
| Kết nối hybrid | VPN/Express Connect + CEN/TR nếu dùng hub | Đường IP hai chiều |

~~~mermaid
flowchart TB
    subgraph CLOUD["Alibaba Cloud, Singapore"]
        APP["ECS 10.30.10.15"]
        RES["VPC private resolver / PrivateZone"]
        OUT["Outbound endpoint\n10.30.20.60/.61"]
        IN["Inbound endpoint\n10.30.20.53/.54"]
        TR["CEN Enterprise Transit Router"]
        DNSZONE["Zone cloud.example.com\napi → 10.30.10.15"]
        APP -->|DNS query| RES
        RES -->|forward idc.example.com| OUT
        IN --> RES
        DNSZONE --> RES
        APP -->|TCP to 172.20.10.20| TR
    end

    subgraph IDC["Datacenter"]
        DNS["Corporate DNS\n172.20.0.53/.54"]
        ERP["ERP API\n172.20.10.20:443"]
        CLIENT["On-prem client"]
        CLIENT --> DNS
    end

    OUT -->|UDP/TCP 53| LINK["VPN / Express Connect / VBR"]
    DNS -->|conditional forward cloud.example.com| LINK
    LINK --> IN
    LINK --> DNS
    TR <--> LINK
    LINK <--> ERP
    CLIENT -->|TCP tới cloud app| LINK
~~~

Đường từ on-prem client đến API cloud phải đi qua kết nối hybrid và **route giữa 172.20.0.0/16 với 10.30.0.0/16**. Mũi tên DNS thể hiện truy vấn và không có nghĩa PrivateZone tự động tạo đường route. Kết nối thực tế có thể dùng một router trung tâm, CEN Transit Router ở hub account, hoặc VPN gắn trực tiếp VPC. Chỉ cần chọn một kiến trúc phù hợp và mô tả đúng đối tượng sở hữu kết nối.

## 4. Thiết kế không gian tên và quyền sở hữu zone

### 4.1. Tách namespace theo hệ thống có thẩm quyền

Một phương án dễ quản lý:

- **idc.example.com**: bản ghi do DNS on-premises quản lý; cloud forward suffix này về DNS on-prem.
- **cloud.example.com**: bản ghi do PrivateZone quản lý; on-prem forward suffix này về inbound endpoint.
- **example.com** (public): bản ghi công khai do hệ thống public authoritative DNS quản lý. Không đặt một private zone cùng tên cả domain chính nếu chưa phân tích ảnh hưởng split-horizon.

| Tên dịch vụ | A record mẫu | Authoritative source | Ai truy vấn? |
|---|---|---|---|
| orders.idc.example.com | 172.20.10.20 | DNS on-prem | ECS cloud và on-prem |
| ldap.idc.example.com | 172.20.10.30 | DNS on-prem | Workload được cấp quyền |
| api.cloud.example.com | 10.30.10.15 | PrivateZone | Workload cloud và on-prem |
| portal.example.com | Địa chỉ public theo DNS | Public DNS | Client Internet |

**Mỗi suffix nên có một nguồn bản ghi chính thức và một chủ sở hữu cập nhật.** Có thể có nhiều resolver và cache, nhưng không nên để hai nhóm sửa zone cùng tên độc lập rồi kỳ vọng mọi truy vấn sẽ nhất quán.

### 4.2. Split-horizon DNS và phạm vi hiệu lực

**Split-horizon DNS** trả lời cùng một tên miền khác nhau theo nguồn truy vấn hoặc view. Ví dụ **api.example.com** có public A record cho khách hàng Internet và private A record **10.30.10.15** cho VPC ứng dụng.

Trong Alibaba Cloud **Private DNS (PrivateZone)**, một private zone cần được liên kết với **đúng VPC trong effective scope** để bản ghi private có hiệu lực đối với resolver của VPC đó. Tạo zone và record chưa đủ. Nếu zone trùng tên public domain, bản ghi private có thể **ghi đè kết quả public trong phạm vi các VPC đã liên kết**, dẫn đến shadowing những host chưa có trong private zone.

Khi cần vừa trả bản ghi private đã khai báo vừa phân giải các subdomain công khai chưa cấu hình, xem tùy chọn **subdomain recursive resolution proxy**. Cần thử các trường hợp có bản ghi, không có bản ghi, CNAME, NXDOMAIN và các forwarding rule chồng lấp. Không mặc định mọi host chưa có record sẽ tự rơi về public DNS trong mọi cấu hình PrivateZone.

### 4.3. CNAME và TTL không thay thế routing

TTL (Time To Live) điều khiển thời gian client/resolver có thể cache bản ghi DNS; nó **không** thay đổi route IP, cập nhật firewall hoặc tự mở quyền. Một CNAME dẫn tới tên khác có thể kích hoạt thêm truy vấn, vì vậy cần đảm bảo tên đích cũng có quyền phân giải và đường mạng.

Khi chuyển dịch vụ từ datacenter sang cloud, giảm TTL trước khi cutover theo kế hoạch, kiểm tra negative caching và ứng dụng sử dụng cache riêng. Không giả định đổi record là toàn bộ kết nối TCP hiện hữu tự chuyển đến IP mới; những phiên đang mở và connection pool có thể tiếp tục dùng đích cũ.

## 5. Kết nối private bằng CEN, VPN Gateway và Express Connect

### 5.1. Chọn loại kết nối

| Phương án | Vai trò chính | Tình huống |
|---|---|---|
| VPN Gateway/IPsec-VPN | Kết nối mã hóa qua đường truyền phù hợp | Triển khai linh hoạt, dự phòng hoặc quy mô vừa |
| Express Connect + VBR | Kết nối chuyên dụng từ datacenter tới Alibaba Cloud | Băng thông ổn định, yêu cầu latency/độ tin cậy cao |
| CEN + Enterprise Edition Transit Router | Tập trung kết nối nhiều VPC, VBR hoặc VPN giữa region | Doanh nghiệp đa account, đa VPC, hybrid |
| CEN inter-region connection | Kết nối transit router ở các region khác nhau | Ứng dụng private liên region |
| VPC peering connection | Kết nối trực tiếp các VPC phù hợp | Số ít VPC, thiết kế đơn giản |

**CEN không tự thay thế VPN hoặc Express Connect đến datacenter.** CEN tạo đường nối và quản trị định tuyến giữa các network instance đã kết nối. Muốn dữ liệu vượt khỏi cloud phải có VPN/VBR hoặc phương tiện kết nối on-prem phù hợp; tuân thủ giới hạn region và sản phẩm.

### 5.2. Route table tại mọi điểm chuyển tiếp

Với ví dụ ở mục 3, tối thiểu cần:

| Vị trí | Destination | Next hop/đích tuyến | Mục đích |
|---|---|---|---|
| VPC route table áp dụng vSwitch app | 172.20.0.0/16 | VPC attachment tới Transit Router hoặc VPN gateway đúng kiến trúc | ECS tới datacenter |
| CEN Transit Router route table | 172.20.0.0/16 | VBR/VPN connection của datacenter | Chuyển về on-prem |
| CEN Transit Router route table | 10.30.0.0/16 | VPC attachment của workload | Chuyển về cloud |
| Router on-prem | 10.30.0.0/16 | VPN tunnel/Express Connect | On-prem trả về ECS/inbound endpoint |
| Route cho DNS outbound IP trong cloud | 172.20.0.53/32 và .54/32 hoặc mạng DNS | Về đúng hybrid connection | Forward query tới on-prem |
| Firewall hai phía | UDP/TCP 53 và port ứng dụng cần thiết | Cho phép đúng nguồn/đích | DNS và ứng dụng hoạt động |

Trong thực tế next hop và phương thức đưa route vào VPC khác nhau theo loại attachment và lựa chọn tự động tạo route. Với Enterprise Transit Router, phải phân biệt **association** (route table nào dùng để quyết định forwarding traffic của attachment) và **propagation** (route nào được học/công bố vào table). Bật một kết nối CEN thành công chưa đủ chứng minh các prefix đã được học vào bảng route và có thể dùng từ mọi vSwitch.

**Longest-prefix match** quyết định tuyến khi nhiều CIDR khớp. Nếu VPC có route 0.0.0.0/0 đi NAT Gateway và route 172.20.0.0/16 đi CEN, traffic tới 172.20.10.20 phải chọn route 172.20.0.0/16. Nếu có route /24 cùng prefix trỏ đi nơi khác, route /24 sẽ được ưu tiên hơn.

Một số tùy chọn tự động thêm route khi gắn VPC vào CEN có thể tạo ba route riêng **10.0.0.0/8**, **172.16.0.0/12**, **192.168.0.0/16** tới Transit Router. Không coi chúng là mặc định luôn phù hợp với doanh nghiệp: route quá rộng có thể chuyển traffic nội bộ ngoài ý muốn. Phải đọc lại VPC route table sau khi bật và dùng prefix cụ thể khi có xung đột.

### 5.3. Đường phản hồi và CIDR chồng lấp

Kiểm tra đường **ECS 10.30.10.15 → on-prem API 172.20.10.20**, sau đó đảo chiều **on-prem API → 10.30.10.15**. Với firewall stateful, phản hồi phiên thường được theo dõi, nhưng router hai phía vẫn phải biết hướng đi và chính sách phải cho phép.

Nếu datacenter và VPC có CIDR trùng, ví dụ cùng sử dụng **10.30.0.0/16**, route thông thường không thể phân biệt chắc chắn hai mạng. Phải thiết kế dải không trùng hoặc dùng giải pháp NAT địa chỉ private, như **VPC NAT Gateway**, với NAT IP, rule, route và DNS được lên kế hoạch đồng bộ. NAT không tự sửa mọi trường hợp chồng IP: DNS có thể phải trả địa chỉ **đã dịch** thay vì IP gốc ở mỗi phía.

## 6. Private DNS (PrivateZone) cho cloud-to-on-prem

Mục tiêu: từ ECS **10.30.10.15**, truy vấn **orders.idc.example.com** và nhận **172.20.10.20** thông qua DNS datacenter.

### 6.1. Các thành phần

1. DNS on-prem **172.20.0.53/.54** là nguồn có thẩm quyền cho zone **idc.example.com** hoặc có thể truy vấn authoritative DNS tương ứng.
2. PrivateZone **Forwarding Management** tạo **outbound endpoint** trong VPC với IP nguồn private được cấp và khả dụng.
3. Tạo **forwarding rule** cho suffix **idc.example.com**, trỏ tới hai DNS on-prem.
4. Gắn rule vào đúng VPC (effective scope) mà ECS sử dụng.
5. Đảm bảo VPC → on-prem DNS có route, firewall cho phép **UDP/TCP 53** từ endpoint outbound IP và có đường phản hồi.

~~~mermaid
sequenceDiagram
    participant ECS as ECS/APP
    participant RES as Private DNS resolver
    participant OUT as Outbound endpoint
    participant IDC as DNS on-prem
    ECS->>RES: A orders.idc.example.com
    RES->>OUT: Match forward rule idc.example.com
    OUT->>IDC: DNS query UDP/TCP 53
    IDC-->>OUT: A 172.20.10.20
    OUT-->>RES: DNS answer
    RES-->>ECS: A 172.20.10.20
    Note over ECS,IDC: DNS xong; ứng dụng cần route riêng tới 172.20.10.20
~~~

Các địa chỉ outbound endpoint là **địa chỉ nguồn của truy vấn gửi ra**, không phải địa chỉ ECS. Vì vậy, nếu firewall datacenter chỉ whitelist source **10.30.10.15** mà không cho **10.30.20.60/.61**, forwarding có thể timeout dù ECS kết nối trực tiếp API bằng IP thành công.

### 6.2. Các bước cấu hình trên Console

1. Mở **Alibaba Cloud DNS → Private DNS (PrivateZone)** và kích hoạt các tính năng có trả phí khi cần.
2. Trong **Forwarding Management**, tạo outbound endpoint tại region/VPC/vSwitch hỗ trợ, cấu hình IP nguồn hoặc sử dụng IP hệ thống cấp theo hướng dẫn.
3. Đợi endpoint ở trạng thái hoạt động; ghi lại toàn bộ địa chỉ nguồn.
4. Thêm forwarding rule cho zone **idc.example.com**, khai báo upstream DNS **172.20.0.53** và **172.20.0.54** (cổng DNS theo khả năng cấu hình).
5. Chọn **Effective Scope** gắn rule vào VPC chứa ECS ứng dụng; kiểm tra khi account khác/region khác cũng phải phân giải.
6. Trên datacenter firewall, chỉ cho endpoint source IP đến các DNS server qua UDP/TCP 53; cấu hình IP return route.
7. Từ ECS, truy vấn tên và kiểm tra trả lời, sau đó kiểm tra kết nối TCP tới IP đích.

Không tạo một private authoritative zone **idc.example.com** trống cùng lúc rồi giả định forwarding rule luôn được ưu tiên. **Private authoritative zone có thể được xử lý trước forwarding rule**; nếu zone che suffix, request có thể nhận NXDOMAIN hoặc trả record sai. Phải xác định chính xác thứ tự lookup và lựa chọn recursive proxy theo tài liệu phiên bản đang dùng.
## 7. Inbound endpoint cho on-prem-to-cloud DNS

Chiều ngược lại: máy ở datacenter cần phân giải **api.cloud.example.com** thành **10.30.10.15**. Máy on-prem sử dụng DNS nội bộ **172.20.0.53/.54**, rồi DNS nội bộ forward suffix **cloud.example.com** về **Private DNS inbound endpoint** trong cloud.

### 7.1. Tại sao cần inbound endpoint?

PrivateZone có DNS nội bộ mặc định **100.100.2.136/100.100.2.138** phục vụ client bên trong Alibaba Cloud. Với client ngoài VPC, nên tạo **custom inbound endpoint** có private service IP thuộc một vSwitch được chọn và định tuyến tới được qua VPN/Express Connect. Không mặc định router/datacenter có thể truy cập hai địa chỉ DNS hệ thống như một endpoint private thông thường.

Trong tài liệu sản phẩm, inbound endpoint cho client **ngoài VPC** có phạm vi phục vụ gắn với **inbound VPC**. Zone và forwarding rule cần đúng **effective scope của inbound VPC**. Khi một VPC khác đang chứa zone/record, phải thiết kế liên kết zone hoặc kiến trúc DNS cho phù hợp, thay vì giả định truy vấn đến inbound IP của VPC-A sẽ luôn kế thừa cấu hình chỉ gắn với VPC-B.

### 7.2. Luồng phân giải

~~~mermaid
sequenceDiagram
    participant APP as Client on-prem
    participant DNS as DNS datacenter
    participant IN as Private DNS inbound
    participant ZONE as PrivateZone cloud.example.com
    APP->>DNS: A api.cloud.example.com
    DNS->>IN: Conditional forward cloud.example.com
    IN->>ZONE: Kiểm tra zone trong effective scope
    ZONE-->>IN: A 10.30.10.15
    IN-->>DNS: DNS response
    DNS-->>APP: A 10.30.10.15
    Note over APP,ZONE: Kết nối HTTPS sau đó đi theo tuyến on-prem tới VPC
~~~

Đường DNS sẽ không hoạt động nếu router on-prem không có route tới service IP của inbound endpoint hoặc Security Group của endpoint chặn nguồn **172.20.0.53/.54** qua **UDP/TCP 53**.

### 7.3. Cấu hình theo trình tự

1. Tạo private authoritative zone **cloud.example.com** trong Private DNS, thêm bản ghi **api A 10.30.10.15**; chọn TTL phù hợp.
2. Chọn **Effective Scope** gắn zone với VPC chứa inbound endpoint và các VPC cần dùng trực tiếp, đúng điều kiện tính năng.
3. Chọn **Inbound Endpoint → Add Inbound Endpoint**, chỉ định inbound VPC, Security Group, các vSwitch/zone và ít nhất hai service IP khả dụng theo khuyến nghị sẵn sàng.
4. Ghi IP thực sự được cấp, chờ endpoint đạt trạng thái hoạt động; kiểm tra không xung đột địa chỉ với ECS.
5. Cấu hình Security Group inbound endpoint cho phép **UDP/TCP 53** từ đúng DNS server hoặc CIDR resolver on-prem; hạn chế nguồn không cần thiết.
6. Kiểm tra route từ datacenter **172.20.0.53/.54 → 10.30.20.53/.54** và tuyến phản hồi.
7. Trên DNS datacenter, tạo **conditional forwarder** cho suffix **cloud.example.com** trỏ đến hai inbound service IP.
8. Truy vấn từ máy on-prem bằng resolver mặc định, rồi truy vấn trực tiếp từng inbound IP khi cần cô lập lỗi.

Ví dụ trên **BIND** tại datacenter, chỉ là khung cấu hình trong môi trường có quyền quản lý DNS:

~~~conf
zone "cloud.example.com" {
    type forward;
    forward only;
    forwarders {
        10.30.20.53;
        10.30.20.54;
    };
};
~~~

Lưu ý: hai IP ở trên chỉ minh họa; dùng IP thực do inbound endpoint cung cấp. Chính sách ACL của BIND, DNS view, recursion và quyền reload configuration phải được kiểm soát riêng. Khi dùng **forward only**, DNS nội bộ sẽ không tự dùng public recursion cho suffix này nếu các forwarder không trả lời; đó là hành vi hữu ích để tránh lộ private name nhưng cần dự phòng endpoint và cảnh báo.

Với Windows Server DNS, có thể cấu hình **Conditional Forwarders** cho suffix tương ứng, nhập các IP inbound và chọn chính sách đồng bộ cấu hình nếu dùng Active Directory. Không đặt inbound endpoint thành resolver mặc định cho mọi tên miền của datacenter khi chỉ cần forward một suffix.

### 7.4. Hạn chế vòng lặp forwarding

Một vòng lặp phổ biến:

- Alibaba Private DNS forward **cloud.example.com** ra DNS on-prem.
- DNS on-prem lại forward **cloud.example.com** về inbound endpoint.

Nếu cả hai bên không có record authoritative phù hợp, truy vấn có thể lặp đến khi timeout/SERVFAIL. Hãy giữ **idc.example.com** do on-prem sở hữu, **cloud.example.com** do PrivateZone sở hữu, rồi chỉ forward **sang phía chủ sở hữu**. Với các suffix chồng lấp, cần xem thứ tự lookup/forwarding và chính sách phân cấp zone trước khi thiết lập.

## 8. DNS kết hợp kết nối liên region, đa VPC và đa account

### 8.1. CEN kết nối mạng; PrivateZone quyết định phạm vi phân giải

Giả sử doanh nghiệp mở thêm VPC-B tại **Japan (Tokyo)**, dùng private CIDR **10.40.0.0/16**, trong khi VPC-A ở Singapore là **10.30.0.0/16**.

~~~mermaid
flowchart LR
    IDC["Datacenter 172.20.0.0/16"]
    TRS["Transit Router Singapore"]
    TRA["Transit Router Tokyo"]
    VPCA["VPC-A Singapore\n10.30.0.0/16"]
    VPCB["VPC-B Tokyo\n10.40.0.0/16"]
    DNS["Private DNS zones\ncloud.example.com, idc.example.com"]
    IDC <-->|VPN / Express Connect| TRS
    TRS <--> VPCA
    TRS <-->|CEN inter-region connection| TRA
    TRA <--> VPCB
    VPCA -. "scope / forwarding" .-> DNS
    VPCB -. "scope / forwarding" .-> DNS
~~~

CEN có **một Transit Router theo region trong mỗi CEN instance** và có **inter-region connection** nối các TR khác region. Thiết lập CEN route/propagation để VPC-B đến được on-prem không đồng nghĩa ứng dụng VPC-B sẽ tự phân giải **idc.example.com**. Phải kiểm tra:

- **DNS client path:** VPC-B dùng resolver nào? Có forward rule gắn VPC-B hoặc endpoint resolver trung gian reachable không?
- **Zone effective scope:** Private zone **cloud.example.com** có được liên kết với VPC-B không?
- **Network path:** Route của VPC-B đến on-prem DNS, inbound/outbound endpoint và API có tồn tại cả chiều đi và về không?
- **Region constraints:** PrivateZone, endpoint, cross-region VPC associations và forwarding có hỗ trợ tại region được chọn không?
- **Chi phí và độ trễ:** DNS đi vòng qua region khác có thể làm tăng latency, phụ thuộc liên vùng và phí. Cần theo dõi và đặt cache/forwarder gần workload khi thiết kế hợp lý.

### 8.2. Tập trung zone nhiều account

Nếu các ứng dụng thuộc nhiều Alibaba Cloud account, có thể dùng **cross-account VPC association** của PrivateZone theo phạm vi và điều kiện được hỗ trợ. Tính năng này giúp một zone quản lý tập trung có hiệu lực trong VPC của account khác mà không cần tạo bản sao zone cho từng account.

Điểm cần kiểm tra khi áp dụng: tài khoản cùng site China/International theo ràng buộc dịch vụ, xác minh account liên kết, độ trễ đồng bộ danh sách VPC, quyền sửa zone, chi phí do account sở hữu zone và trách nhiệm vận hành. Tránh triển khai mỗi account một zone cùng tên nhưng khác record rồi để DNS phụ thuộc ngẫu nhiên vào resolver.

Khi dùng CEN để nối nhiều mạng, định nghĩa **một bản đồ DNS scope** song song với **một bản đồ route**. Không đủ nếu chỉ nhìn thấy peering/TR connection trạng thái Connected.

### 8.3. Mẫu cấu trúc cho hai region

| Đối tượng | Singapore | Tokyo |
|---|---|---|
| VPC | 10.30.0.0/16 | 10.40.0.0/16 |
| Ứng dụng | api-sg.cloud.example.com | api-jp.cloud.example.com |
| Phạm vi zone | Có VPC-A | Có VPC-B nếu liên kết thành công |
| Đường tới IDC | TR Singapore → VPN/VBR | TR Tokyo → inter-region → TR Singapore → VPN/VBR |
| Private DNS cho IDC | Forward rule hoặc resolver hub phù hợp | Forward rule/endpoint khả dụng cho VPC-B |
| Điều kiện sẵn sàng | Route DNS + dữ liệu + return path | Route liên vùng + DNS + return path |
| Chi phí | DNS endpoint + local connectivity | DNS và inter-region transfer/bandwidth |

Nếu cần **chuyển traffic khi Singapore gặp sự cố**, DNS đổi bản ghi từ IP Singapore sang IP Tokyo chỉ là một phần. Dịch vụ Tokyo phải sẵn sàng, route và firewall tới database hoặc nguồn dữ liệu phải hoạt động, dữ liệu phải được nhân bản theo RPO, và cơ chế failover phải xử lý cache/TTL cũng như kết nối còn sống. Không mặc định một record round-robin hoặc TTL thấp tạo thành disaster recovery.

## 9. Thứ tự phân giải, zone chồng lấp và các bẫy thiết kế

### 9.1. Hiểu thứ tự xử lý

Private DNS có các thành phần **private authoritative zone, cache, forward zone và public recursion**. Tài liệu chính thức mô tả thứ tự lookup phụ thuộc zone, cache và tùy chọn **recursive resolution proxy for subdomains**. Khi một host đã có bản ghi trong private authoritative zone có hiệu lực, kết quả private được trả trước cho client thuộc scope. Khi host không có record, có thể gặp NXDOMAIN hoặc tiếp tục qua cache/forward/public recursion tùy cấu hình.

Ví dụ:

| Tên | Tình huống | Kỳ vọng cần xác minh |
|---|---|---|
| api.cloud.example.com | Có record PrivateZone và VPC được associate | Trả 10.30.10.15 |
| other.cloud.example.com | Không có private record | Kiểm tra proxy/forward rule; không đoán tự fallback |
| orders.idc.example.com | Forward rule tới on-prem | Trả 172.20.10.20 khi upstream reachable |
| www.example.com | Public DNS | Trả public record nếu không có private zone che khuất |
| cname.cloud.example.com | CNAME tới orders.idc.example.com | Client cần phân giải thêm qua forward rule |

Một private zone trùng tên miền public có thể tạo hiện tượng **shadowing**. Trước khi associate **example.com** thay vì chỉ **cloud.example.com**, hãy lập danh sách toàn bộ host công khai và private đang dùng. Có thể ưu tiên tách subdomain rõ ràng thay vì dùng wildcard đè toàn bộ domain chính.

### 9.2. DNS forward loop và recursive proxy sai

| Sai cấu hình | Kết quả có thể gặp | Phòng ngừa |
|---|---|---|
| Cloud forward cloud.example.com đến on-prem, on-prem forward ngược | SERVFAIL/timeout và tăng truy vấn | Xác định authoritative owner, chỉ forward một hướng |
| Forward rule suffix quá rộng | Truy vấn dịch vụ khác bị gửi sang on-prem | Dùng suffix cụ thể và thử trước |
| Private zone trống che public domain | NXDOMAIN hoặc kết quả không mong đợi | Tạo record trước effective scope, thử recursive proxy |
| Outbound forward tới inbound cùng VPC không hợp lệ | Vòng lặp/cấu hình bị từ chối | Kiểm tra endpoint IP và rule không trỏ về chính nó |
| Hai vùng độc lập cùng duy trì record cho một tên | Kết quả không nhất quán | Định nghĩa system of record và quy trình cập nhật |
| TTL quá dài trước cutover | Client dùng IP cũ lâu hơn dự kiến | Hạ TTL trước thay đổi, theo dõi cache |

### 9.3. IPv4/IPv6 và địa chỉ trả về

Nếu DNS có cả **A** và **AAAA** record nhưng kết nối hybrid chỉ định tuyến IPv4, ứng dụng có thể ưu tiên IPv6 và timeout. Phải đánh giá IPv6 connectivity, DNS behavior và cấu hình client. Không thêm AAAA record chỉ để đủ loại record nếu IPv6 chưa có route và chính sách bảo mật tương ứng.

Đối với workload hybrid chạy qua NAT private, record trả về cho mỗi mạng có thể cần là **IP sau dịch**; IP thật bên kia không nhất thiết có thể route được. Hãy lưu rõ bảng ánh xạ tên → IP trong từng view và cập nhật khi NAT rule thay đổi.

## 10. Quy trình triển khai theo thứ tự phụ thuộc

Một triển khai có thể chia thành các giai đoạn sau:

~~~mermaid
flowchart TD
    A["1. Khảo sát IP plan, domain, ownership"] --> B["2. Cấp kết nối VPN/Express Connect/CEN"]
    B --> C["3. Thiết lập route hai chiều"]
    C --> D["4. Kiểm thử IP và firewall DNS 53"]
    D --> E["5. Tạo private zone, inbound/outbound endpoint"]
    E --> F["6. Gắn effective scope và conditional forward rule"]
    F --> G["7. Kiểm thử DNS hai chiều"]
    G --> H["8. Kiểm thử TCP/TLS/ứng dụng với hostname"]
    H --> I["9. Bật monitoring, audit, backup cấu hình"]
    I --> J["10. Chuyển traffic theo kế hoạch"]
~~~

**Bước 1 — Khảo sát:** ghi đầy đủ VPC CIDR, on-prem CIDR, DNS server IP, zone authoritative, đường connection và account/region. Kiểm tra dải IP không chồng, và list nguồn/đích hợp lệ cho firewall.

**Bước 2 — Kết nối:** chuẩn bị VPN/Express Connect, VBR và CEN/TR khi dùng; chờ trạng thái thực sự hoạt động và xác nhận link/tunnel. Với nhiều region, tạo inter-region connection và kiểm tra bandwidth/route.

**Bước 3 — Route:** cấu hình VPC route table tương ứng vSwitch, TR association/propagation, route trên on-prem router và firewall, kiểm thử cả chiều đi và về. Không tạo default route 0.0.0.0/0 tới datacenter nếu chỉ muốn lưu lượng private.

**Bước 4 — DNS path:** cho phép **UDP/TCP 53** giữa outbound endpoint source IP và DNS on-prem, giữa DNS on-prem và inbound service IP. Kiểm tra nguồn IP thực tế sau NAT/firewall. Nếu cần DNS qua TCP do phản hồi lớn hoặc có dấu hiệu TC (truncated), không được chặn TCP 53.

**Bước 5 — Private DNS:** tạo private zone/record, forward rules, endpoints với ít nhất hai IP ở các zone khi hỗ trợ, áp dụng effective scope và bảo đảm quyền quản trị RAM.

**Bước 6 — Đánh giá thay đổi:** không chuyển resolver/default DNS hàng loạt cùng lúc. Kiểm thử một ECS và một DNS client on-prem, sau đó mới nhân rộng.

**Bước 7 — Hoàn tất:** cập nhật runbook, bảng mapping domain/route/owner, lưu bằng chứng truy vấn, chỉ số query và chi phí.

## 11. Thực hành kiểm thử end-to-end

### 11.1. Kiểm tra cloud-to-on-prem từ ECS

Từ một ECS thuộc VPC được gắn forwarding rule:

~~~bash
# Kiểm tra resolver mặc định của máy (Linux):
cat /etc/resolv.conf

# Hỏi Private DNS mặc định của Alibaba Cloud:
dig @100.100.2.136 orders.idc.example.com A +time=2 +tries=1

# Kiểm tra qua resolver thứ hai:
dig @100.100.2.138 orders.idc.example.com A +time=2 +tries=1

# Thử kết nối DNS upstream trực tiếp, khi mạng và ACL cho phép:
dig @172.20.0.53 orders.idc.example.com A +time=2 +tries=1

# Kiểm tra TCP DNS khi UDP có sự cố hoặc phản hồi lớn:
dig +tcp @100.100.2.136 orders.idc.example.com A +time=2 +tries=1
~~~

Kỳ vọng: trả về **172.20.10.20** qua Private DNS khi forward rule, effective scope và upstream hoạt động. Kết quả truy vấn trực tiếp DNS on-prem giúp khoanh vùng DNS; nếu truy vấn trực tiếp cũng timeout, cần xem đường đến DNS server trước khi chỉnh PrivateZone.

Kiểm tra HTTPS bằng hostname:

~~~bash
# Đường ứng dụng bình thường:
curl -v --connect-timeout 5 --max-time 15 https://orders.idc.example.com/health

# Bỏ qua DNS lookup của tên này nhưng giữ Host/SNI để tách lỗi DNS:
curl -v --connect-timeout 5 --max-time 15 \
  --resolve orders.idc.example.com:443:172.20.10.20 \
  https://orders.idc.example.com/health
~~~

Nếu lệnh thứ hai thành công nhưng lệnh thứ nhất lỗi, hãy tập trung vào DNS. Nếu cả hai đều timeout, xem route/firewall hoặc service. Nếu TCP kết nối nhưng TLS báo chứng chỉ sai, phải sửa tên/certificate/trust, không thay route để “chữa” lỗi TLS.

**Lưu ý về lệnh ip route:** Trên ECS Linux, **ip route get 172.20.10.20** phản ánh định tuyến trong hệ điều hành đến gateway của VPC, không thay thế việc kiểm tra **route table do Alibaba Cloud quản lý**. Route VPC/TR vẫn phải xem trên Console/API, nhất là khi cùng một VPC có nhiều custom route table.

### 11.2. Kiểm tra on-prem-to-cloud

Trên máy thử on-prem có công cụ dig:

~~~bash
# Truy vấn DNS corporate; forwarder phải dẫn về Private DNS:
dig @172.20.0.53 api.cloud.example.com A +time=2 +tries=1

# Truy vấn trực tiếp inbound endpoint thật đã cấp:
dig @10.30.20.53 api.cloud.example.com A +time=2 +tries=1

# Kiểm thử DNS qua TCP:
dig +tcp @10.30.20.54 api.cloud.example.com A +time=2 +tries=1
~~~

Trên Windows PowerShell, có thể dùng:

~~~powershell
Resolve-DnsName api.cloud.example.com -Type A -Server 172.20.0.53
Resolve-DnsName api.cloud.example.com -Type A -Server 10.30.20.53
Test-NetConnection 10.30.10.15 -Port 443
~~~

Kỳ vọng bản ghi **10.30.10.15** ở hai cách phân giải và dịch vụ TCP/HTTPS reachable khi route, firewall và ứng dụng sẵn sàng. Các IP inbound trong lệnh trên chỉ mang tính minh họa.

### 11.3. Lập bảng bằng chứng

| Kiểm thử | Công cụ/nguồn | Kỳ vọng |
|---|---|---|
| Forward cloud → on-prem | dig từ ECS | A record 172.20.10.20 |
| DNS upstream trực tiếp | dig tới 172.20.0.53 | A record giống nguồn authoritative |
| Forward on-prem → cloud | dig từ datacenter | A record 10.30.10.15 |
| Inbound endpoint trực tiếp | dig tới service IP | Trả record PrivateZone |
| Route VPC | VPC Route Tables | Prefix IDC đi đúng connection |
| Route CEN/TR | CEN Transit Router | Có prefix IDC và VPC, đúng association |
| Route IDC | Router/VPN/VBR | Prefix VPC trở về cloud |
| Ứng dụng | curl hoặc client nghiệp vụ | TLS và health check thành công |
| Kiểm toán/chi phí | Private DNS/CEN/billing | Có metric, owner, dự toán |

Ghi nhận **thời gian thử, nguồn, DNS server được hỏi, query type, record TTL, IP trả về, route ID, application status**. Thử từ đúng VPC/vSwitch và mạng on-prem thật; một lệnh dig trên laptop Internet không chứng minh private zone đang hoạt động.

## 12. Xử lý sự cố theo từng lớp

| Triệu chứng | Nguyên nhân cần kiểm tra | Hướng xử lý |
|---|---|---|
| ECS nhận NXDOMAIN cho orders.idc.example.com | Private authoritative zone che suffix, sai forward rule/scope | Xem lookup order, zone association, recursive proxy và rule |
| ECS dig timeout chỉ với suffix IDC | Outbound endpoint không hoạt động, DNS server hoặc port 53 bị chặn | Kiểm tra endpoint status, route/ACL, DNS on-prem |
| ECS dig trả IP đúng nhưng curl timeout | Route tới 172.20.0.0/16 thiếu hoặc return path/firewall sai | Kiểm tra VPC route, TR, VPN, router IDC, SG |
| On-prem không phân giải cloud.example.com | Conditional forwarder sai IP, inbound endpoint chưa ready | Đọc cấu hình DNS on-prem, inbound status/SG |
| On-prem dig trực tiếp inbound thành công, dig corporate thất bại | Cấu hình forwarder/view/cache của DNS corporate | Xem named.conf, Windows DNS Conditional Forwarder |
| On-prem trả public IP thay vì private | Query đi public resolver hoặc zone không đúng scope | Bảo đảm truy vấn corporate DNS và forwarding tới inbound |
| VPC-B Tokyo phân giải lỗi còn VPC-A Singapore thành công | Zone effective scope hoặc forward rule chưa gắn VPC-B | Xác minh association theo region/account |
| Sau mở CEN có route nhưng tunnel thông mà ứng dụng lỗi | Prefix overlap, route conflict, TR association/propagation | Đọc route thực tế từng bảng, sửa theo ownership |
| Truy vấn lúc được lúc không | Upstream DNS không đồng nhất hoặc một endpoint lỗi | Test từng upstream/inbound/outbound IP, HA và firewall |
| DNS được A record cũ | Cache, TTL dài, negative caching hoặc record chưa đồng bộ | Hỏi authoritative và resolver riêng, kiểm tra TTL |
| DNS trả AAAA nhưng IPv6 không đi được | Chưa có IPv6 route hoặc firewall | Sửa kết nối IPv6 hoặc đánh giá record/client |
| Phân giải SERVFAIL lặp lại | DNS forwarding loop hoặc upstream lỗi | Dò đồ thị suffix/forwarder, chặn chu trình |

Lộ trình chẩn đoán nên là:

1. **Tách phần DNS:** tên miền, loại A/AAAA/CNAME, server nào trả lời, status NXDOMAIN/SERVFAIL/timeout.
2. **Tách DNS endpoint network:** upstream IP, source IP của endpoint, UDP/TCP 53, đường return.
3. **Tách application network:** IP dịch vụ, CIDR đích, VPC route table, TR association/propagation, VPN/VBR, Security Group và firewall.
4. **Tách ứng dụng:** TCP handshake, TLS hostname/SNI, authentication, log và health.
5. **So sánh chiều ngược:** truy vấn từ on-prem và route từ on-prem tới cloud, tránh chỉ thử một chiều.
6. **Sửa một biến mỗi lần**, ghi lại trước/sau và theo dõi cảnh báo; giữ rollback plan cho route và DNS production.
## 13. Sẵn sàng cao, độ trễ và phục hồi

### 13.1. Tách dự phòng DNS khỏi dự phòng network

Một hybrid service phụ thuộc ít nhất ba đường:

1. **Phân giải DNS**: private resolver, inbound/outbound endpoint và authoritative DNS luôn reachable.
2. **Truyền IP**: VPN/Express Connect, Transit Router, route và firewall hoạt động hai chiều.
3. **Ứng dụng và dữ liệu**: service đích, cơ sở dữ liệu, authentication và các phụ thuộc chạy ổn định.

Có hai DNS server on-prem nhưng chỉ một đường Express Connect không đủ để tránh sự cố khi mất circuit. Ngược lại, có hai VPN tunnel mà chỉ có một DNS server cũng không đảm bảo ứng dụng tìm ra đích khi DNS thất bại.

| Thành phần | Biện pháp dự phòng | Điều cần kiểm thử |
|---|---|---|
| DNS on-prem | Ít nhất hai resolver/authoritative server khi có thể | Tắt từng DNS server, kiểm tra DNS query |
| Private DNS outbound | Nhiều endpoint source IP/zone theo tính năng hỗ trợ | Mất một endpoint vẫn phân giải được |
| Private DNS inbound | Ít nhất hai service IP trên các zone khi được hỗ trợ | On-prem conditional forwarder còn trả lời |
| VPN | Dual tunnel hoặc hai kết nối theo sản phẩm | Kiểm tra failover và BGP/static route |
| Express Connect | Đường độc lập, thiết bị/địa điểm khác khi cần | Cắt một đường vật lý có kiểm soát |
| CEN/TR route | Route association/propagation và policy rõ ràng | Không tạo route conflict khi failover |
| Ứng dụng | Backend đa zone/region, health check | TLS, đăng nhập và giao dịch sau cutover |
| Dữ liệu | Backup/replication theo RPO | Có thể đọc/ghi và khôi phục dữ liệu |

Một số VPN IPsec mới sử dụng **dual tunnel** mặc định; dù vậy phải xác nhận gateway, region, BGP/static route và thiết bị on-prem đều hỗ trợ chế độ dự phòng dự kiến.

### 13.2. DNS TTL và route convergence là hai đồng hồ khác nhau

Khi endpoint A lỗi, có thể cần:

- Thời gian nhận diện health check và cập nhật bản ghi DNS.
- TTL còn lưu trong cache resolver/ứng dụng.
- Thời gian thay đổi hoặc hội tụ route VPN/BGP/CEN.
- Thời gian thiết lập kết nối TCP/TLS và khôi phục phiên ứng dụng.
- Thời gian database đạt trạng thái có thể đọc/ghi.

**TTL thấp không buộc BGP hội tụ nhanh**; route đã phục hồi không xóa record DNS sai trong cache. Giải pháp failover cần đo end-to-end và xác định RTO/RPO mục tiêu.

Tăng/giảm TTL còn ảnh hưởng lưu lượng DNS, khối lượng truy vấn và chi phí forward/inbound. Không giảm xuống mức cực thấp khi chưa biết giới hạn QPS, cache của client và khả năng đáp ứng của DNS upstream.

### 13.3. Tránh phụ thuộc quá xa region

Nếu ứng dụng Tokyo phải hỏi DNS Singapore qua inter-region connection cho mọi tên, kết nối DNS có thể bị ảnh hưởng khi region Singapore hoặc đường liên vùng gặp sự cố. Hãy đánh giá thiết kế forwarding theo region, scope phù hợp và cache/resolver độc lập trong giới hạn chức năng. Không đặt một DNS endpoint tập trung thành điểm lỗi duy nhất nếu SLA yêu cầu đa vùng.

## 14. Bảo mật và tuân thủ cho DNS hybrid

### 14.1. Kiểm soát danh tính và quyền

Các loại thao tác cần phân quyền riêng:

| Vai trò | Quyền được giao | Tránh cấp |
|---|---|---|
| DNS administrator | Quản lý private zone, record, forwarding và endpoint trong phạm vi | Quản lý toàn bộ VPC/account không cần thiết |
| Network administrator | VPN/VBR/CEN, route table, firewall | Sửa record ứng dụng không thuộc trách nhiệm |
| Application owner | Đề nghị tên/IP, xác nhận health và thời điểm cutover | Quyền sửa toàn bộ zone shared |
| Security auditor | Đọc log/trạng thái và kiểm tra thay đổi | Xóa audit, cập nhật route hoặc DNS |
| FinOps | Xem hóa đơn Private DNS, CEN, VPN, Express Connect | Truy cập nội dung bí mật của ứng dụng |

Dùng **RAM least privilege**, phân tách quyền quản trị DNS/route và áp dụng ticket/review cho thay đổi production. Các dịch vụ như CEN, VPC và Private DNS có thao tác ở account khác nhau; nếu dùng multi-account phải làm rõ owner của zone, connection và chi phí.

### 14.2. Giới hạn luồng DNS

Chỉ cho phép **UDP và TCP 53** giữa:

- Outbound endpoint source IP của Alibaba Cloud và DNS server on-prem được phép.
- Corporate DNS resolver và private inbound service IP.
- Client trong mỗi mạng tới DNS resolver được tổ chức chỉ định.

Không mở inbound DNS endpoint ra Internet public; đây là endpoint **private** dùng trong phạm vi kết nối và policy của doanh nghiệp. Không tạo **open recursive resolver** cho mọi nguồn vì có thể bị lợi dụng và làm rò rỉ tên nội bộ.

Ngoài firewall mạng, cần kiểm tra recursion ACL và view của DNS on-prem. Một DNS server có thể trả lời record nội bộ đúng cho subnet datacenter nhưng trả **REFUSED** hoặc một view khác cho địa chỉ của outbound endpoint. Điều này lý giải trường hợp truy vấn từ server datacenter thành công, nhưng forward từ cloud thất bại.

### 14.3. Bảo vệ thông tin trong DNS và dữ liệu liên vùng

Tên host có thể để lộ cấu trúc hệ thống, môi trường hoặc dữ liệu nghiệp vụ nếu đặt tên chứa thông tin nhạy cảm. Query log có thể lưu source, tên host và thời gian truy vấn; hạn chế quyền xem, thiết lập retention và xử lý dữ liệu theo chính sách.

VPN/IPsec hỗ trợ bảo mật lưu lượng qua đường truyền theo cấu hình; Express Connect tạo đường kết nối chuyên dụng nhưng **không nên mặc định coi mọi gói trên đó đều được mã hóa end-to-end**. Dùng TLS/mTLS và cơ chế mã hóa ứng dụng khi cần, nhất là kết nối giữa các tổ chức hoặc vùng pháp lý khác nhau.

Nếu CEN inter-region hoặc VPN đi qua ranh giới quốc gia/vùng dữ liệu, kiểm tra yêu cầu tuân thủ và điều kiện hỗ trợ kết nối trước khi thiết kế. DNS trả địa chỉ khác region có thể khiến ứng dụng chuyển dữ liệu ngoài phạm vi dự kiến dù host vẫn mang tên quen thuộc.

## 15. Quan sát, kiểm toán và kiểm soát chi phí

### 15.1. Chỉ số cần thu thập

| Nguồn | Tín hiệu cần xem | Ý nghĩa |
|---|---|---|
| Private DNS Traffic Analysis | QPS, query latency, cache hit, status response, source VPC/domain | Phát hiện DNS lỗi, truy vấn bất thường |
| Private DNS forwarding | Lưu lượng được chuyển qua outbound endpoint, lỗi forward | Phát hiện upstream on-prem mất kết nối |
| Inbound endpoint | Trạng thái endpoint, query từ on-prem, nguồn truy vấn | Phát hiện lỗi phía cloud resolver |
| CEN/TR/VPN/VBR | Route, tunnel/link status, throughput và latency | Xác định sự cố đường truyền |
| Firewall/SG | Log từ chối UDP/TCP 53, TCP ứng dụng | Xác định chặn sai nguồn/đích |
| ECS/ACK | DNS lookup latency, TCP connect, TLS handshake, 5xx, timeout | Đo tác động thực tế |
| ActionTrail và log vận hành | Ai sửa zone, forwarder, route và khi nào | Điều tra thay đổi bất ngờ |
| Billing/Cost Analysis | DNS endpoint/query, inter-region và mạng | Đối soát phí theo owner |

**Traffic Analysis** của Private DNS cần được bật/cấu hình để có log truy vấn đầy đủ theo nhu cầu. Không giả định log truy vấn tự lưu vĩnh viễn khi chưa bật và chưa có chính sách retention. Cảnh báo chỉ hữu ích khi có owner và runbook xử lý.

### 15.2. Những hạng mục có thể tính phí

Private DNS (PrivateZone) có các hạng mục pay-as-you-go như **Authoritative Zone, Cache, Forward Zone, Inbound Endpoint và Traffic Analysis** tùy tính năng đang sử dụng. Một số chi phí phụ thuộc **số IP endpoint đang tồn tại theo giờ**, **lượng query được forward/nhận** và **số log được phân tích**; không chỉ phụ thuộc số record DNS.

CEN, inter-region connection, VPN Gateway, Express Connect, VBR, lưu lượng liên vùng và hệ thống log/giám sát có mô hình phí khác nhau. Để dự toán cần lấy **region, chiều dữ liệu, băng thông cam kết, lượng query, số endpoint IP, số VPC, tần suất failover và retention log**.

Công thức định tính:

\[
C_{\text{hybrid}} =
C_{\text{Private DNS zone}} +
C_{\text{forward/inbound endpoint}} +
C_{\text{DNS queries/logs}} +
C_{\text{VPN/Express/CEN}} +
C_{\text{traffic/observability}}
\]

Công thức là phân loại chi phí, **không phải bảng giá**. Không cộng trùng khoản được sản phẩm gom vào cùng hạng mục, và đối chiếu Billing tại thời điểm triển khai. Một thử nghiệm chỉ có vài query vẫn có thể phát sinh phí endpoint IP khi endpoint còn được cấp phát.

### 15.3. Vòng đời tài nguyên

Khi bỏ một ứng dụng:

1. Xác minh tên miền và IP không còn được ứng dụng hoặc đối tác khác sử dụng.
2. Giảm dần traffic, chuyển client và xử lý TTL/connection pool.
3. Xóa record/forward rule đã hết dùng; không xóa toàn bộ private zone chung nếu còn workload phụ thuộc.
4. Thu hồi inbound/outbound endpoint IP không còn dùng để tránh phí tồn tại.
5. Gỡ route/CEN attachment hoặc VPN/VBR chỉ khi xác nhận không còn kết nối khác cần.
6. Đối soát Billing và lưu audit/troubleshooting evidence theo chính sách.

**Không xóa outbound endpoint trước khi kiểm tra những forwarding rule còn dùng nó**. Trong tổ chức đa account, cần sự đồng thuận của owner zone, owner network và owner application.

## 16. Mẫu cấu hình quản trị để tự động hóa

Một kho hạ tầng có thể mô tả cấu trúc DNS và route bằng dữ liệu **khai báo nội bộ**. Mẫu sau là **schema minh họa**, không phải JSON/YAML API trực tiếp của Alibaba Cloud:

~~~yaml
apiVersion: platform.example/v1
kind: HybridNameAndRoutePlan
metadata:
  environment: staging
  owner: team-platform
  changeTicket: CHG-2026-091
spec:
  cloud:
    region: ap-southeast-1
    vpcCidr: 10.30.0.0/16
    workloadVswitch: 10.30.10.0/24
    dnsEndpointVswitch: 10.30.20.0/24
    dnsClient: 10.30.10.15
  onPremises:
    network: 172.20.0.0/16
    dnsServers:
      - 172.20.0.53
      - 172.20.0.54
  connectivity:
    type: cen-with-vpn-or-vbr
    vpcRoutes:
      - destination: 172.20.0.0/16
        nextHop: approved-transit-router-attachment
    returnRoutes:
      - destination: 10.30.0.0/16
        nextHop: approved-hybrid-link
  dns:
    cloudOwnedZone:
      name: cloud.example.com
      effectiveVpc: workload-vpc
      records:
        - name: api.cloud.example.com
          type: A
          value: 10.30.10.15
          ttl: 300
    forwardingToIdc:
      suffix: idc.example.com
      upstreamDns:
        - 172.20.0.53
        - 172.20.0.54
      outboundSourceIps:
        - 10.30.20.60
        - 10.30.20.61
    forwardingToCloud:
      suffix: cloud.example.com
      inboundServiceIps:
        - 10.30.20.53
        - 10.30.20.54
  security:
    allowedDnsProtocol:
      - udp/53
      - tcp/53
    allowedDnsSources: corporate-and-endpoint-ip-only
  checks:
    - dns-cloud-to-idc
    - dns-idc-to-cloud
    - route-and-return-path
    - app-tls-health
~~~

Trong hệ thống triển khai thực tế, địa chỉ endpoint phải được cấp/đọc lại từ Alibaba Cloud hoặc chọn IP hợp lệ trong vSwitch; không nên sao chép các IP minh họa rồi kỳ vọng chúng tự tồn tại. Dữ liệu cần được kiểm tra trước khi chuyển thành Terraform/API calls.

Quy trình kiểm tra tự động có thể thực hiện:

~~~text
validate_unique_cidrs_and_authoritative_zone_owners()
verify_vpc_accounts_regions_and_endpoint_supported_regions()
verify_cen_vpn_vbr_attachments_and_both_direction_routes()
verify_dns_zone_scope_and_forwarder_suffixes()
reject_dns_forwarding_loops()
verify_udp_tcp_53_firewall_rules_for_real_endpoint_ips()
plan_and_review_infrastructure_changes()
apply_through_approved_role()
wait_until_endpoints_and_connections_are_ready()
query_dns_from_both_networks()
test_application_by_hostname_and_ip()
record_resource_ids_cost_owner_and_validation_evidence()
~~~

Với CEN/TR, phải đọc lại route table sau apply vì **route learning** và **propagation** có điều kiện riêng; không kết luận thành công chỉ từ việc attachment đã được tạo. Mỗi thay đổi DNS/route production nên có **rollback plan** bằng các record/route cũ, thời điểm chuyển traffic và khả năng khôi phục cấu hình.

## 17. Bài thực hành: nối một dịch vụ datacenter với VPC

**Bối cảnh:** ứng dụng **shop-api** đang chạy ECS tại **10.30.10.15**, cần truy cập API đặt hàng on-prem **orders.idc.example.com → 172.20.10.20:443**. On-prem cần gọi lại **api.cloud.example.com → 10.30.10.15:443**. Các mạng được nối bằng VPN hoặc Express Connect và CEN phù hợp.

Bài tập có thể làm trên sơ đồ giả lập hoặc sandbox được cấp quyền. Nếu tạo tài nguyên thật, kiểm tra quota, region và phí trước khi bắt đầu.

### Nhiệm vụ A — Thiết kế hai đường đi

1. Lập sơ đồ chi tiết DNS query/response từ ECS tới DNS on-prem và từ client on-prem tới PrivateZone.
2. Lập route table cho VPC, Transit Router và on-prem để hai dải **10.30.0.0/16** và **172.20.0.0/16** trao đổi hai chiều.
3. Chỉ rõ IP nguồn của DNS outbound endpoint và IP đích của DNS inbound endpoint; viết hai rule firewall **UDP/TCP 53**.
4. Chỉ rõ record nào do on-prem quản lý và record nào do PrivateZone quản lý, tránh có hai nguồn authoritative cho cùng tên.

### Nhiệm vụ B — Cấu hình và xác minh

1. Xác minh VPN/VBR/CEN/TR đang hoạt động và các prefix được forward/learn đúng.
2. Tạo private zone **cloud.example.com**, record **api** và effective scope đúng VPC.
3. Cấu hình outbound endpoint và forward rule cho **idc.example.com**.
4. Cấu hình inbound endpoint và conditional forwarder trên DNS on-prem cho **cloud.example.com**.
5. Chạy bộ lệnh dig/curl ở mục 11 từ **đúng nguồn mạng**; ghi response DNS, status TCP/TLS và thời gian truy vấn.

### Nhiệm vụ C — Gây lỗi có kiểm soát và sửa

Trên sandbox hoặc mô phỏng, lần lượt lựa chọn **một** tình huống:

- Gỡ effective scope của private zone khỏi VPC thử nghiệm.
- Bỏ route **172.20.0.0/16** trong VPC test.
- Chặn UDP/TCP 53 chỉ từ outbound endpoint test đến DNS on-prem.
- Thay một IP inbound endpoint giả định bằng IP không tồn tại trong conditional forwarder.
- Cấu hình hai suffix forwarder trỏ qua lại để phân tích vòng lặp trên giấy, không làm trên production.

Với mỗi tình huống, ghi **triệu chứng DNS, triệu chứng TCP, vị trí kiểm tra, cách sửa và phép thử xác nhận**. Sau đó khôi phục cấu hình ban đầu, kiểm tra lại cả hai chiều.

### Nhiệm vụ D — Mở rộng liên region

Thêm một VPC ở Tokyo có CIDR **10.40.0.0/16** và một ECS. Mô tả:

1. CEN inter-region connection và route để Tokyo tới DNS/API datacenter.
2. Phạm vi PrivateZone/forward rule đối với VPC Tokyo.
3. Những lỗi có thể xảy ra nếu chỉ thêm CEN mà quên effective scope DNS.
4. Mức thay đổi latency, phí và rủi ro khi truy vấn DNS đi qua Singapore.

**Tiêu chí hoàn thành:** người học giải thích được tách biệt DNS và routing, lập đủ đường đi/về, kiểm thử hai chiều bằng hostname và IP, nhận diện zone shadowing/forwarding loop, mô tả được chính sách bảo mật và cách đo chi phí.

## 18. Câu hỏi tự đánh giá

1. Vì sao dig trả đúng private IP nhưng curl vẫn timeout?
2. Điểm khác biệt giữa authoritative DNS, recursive DNS và conditional forwarding là gì?
3. Vì sao cần tạo outbound endpoint để Private DNS gửi query tới DNS on-prem?
4. Khi datacenter muốn hỏi PrivateZone, vì sao custom inbound endpoint thuận tiện hơn việc hard-code DNS system-assigned 100.100.2.136/138?
5. Effective scope của private zone/forwarding rule ảnh hưởng thế nào đến ECS ở VPC-B?
6. DNS on-prem có thể truy cập inbound IP nhưng trả public record. Hai nguyên nhân DNS nào cần kiểm tra?
7. Một rule cloud forward cloud.example.com đến IDC và rule IDC forward suffix đó về cloud gây ra vấn đề gì?
8. Trong CEN/TR, association khác propagation như thế nào?
9. Vì sao route 172.20.0.0/16 được ưu tiên hơn 0.0.0.0/0?
10. Tại sao phải có route return từ datacenter về VPC ngay cả khi ECS chủ động gọi API?
11. Nếu hai VPC và on-prem có CIDR chồng nhau, việc sửa private zone record có đủ để kết nối không?
12. TTL 60 giây có bảo đảm failover dịch vụ hoàn tất trong 60 giây không?
13. Khi DNS query timeout, làm sao phân biệt outbound endpoint bị chặn với service API on-prem hỏng?
14. Những phí nào có thể phát sinh khi bật PrivateZone forwarding và inbound endpoint?
15. Vì sao Security Group cho DNS phải xét **IP nguồn của endpoint** thay vì chỉ xét IP ECS?
16. Khi chuyển ứng dụng sang region Tokyo, phải kiểm tra những phần DNS và route nào?

**Gợi ý đáp án ngắn:** (1) DNS không tạo route/firewall; (2) authoritative sở hữu record, recursive hỏi/nhớ kết quả, forward chuyển query theo suffix; (3) endpoint tạo nguồn truy vấn đến upstream on-prem; (4) IP custom được route và kiểm soát cụ thể qua hybrid connection; (5) chỉ VPC trong scope mới nhận rule/record theo điều kiện; (6) query bypass forwarder hoặc zone/scope không khớp; (7) loop và SERVFAIL/timeout; (8) association chọn bảng route xử lý traffic, propagation học/quảng bá route; (9) longest-prefix match; (10) trả lời phải về đúng mạng nguồn; (11) cần IP plan/NAT và route nhất quán; (12) còn cache, health detection, hội tụ route và trạng thái ứng dụng; (13) truy vấn DNS trực tiếp, log/endpoint status và thử kết nối IP API riêng; (14) zone, endpoint IP theo giờ, query, traffic analysis và đường mạng; (15) endpoint là phía gửi DNS request; (16) zone scope, forwarding, inbound/outbound reachability, inter-region routes, firewall, latency và dữ liệu.

## 19. Tài liệu chính thức của Alibaba Cloud

Các trang dưới đây là nguồn tham khảo để đối chiếu tính năng, API, quota, region, bảng giá và cách cấu hình hiện hành:

- [Private DNS — Enable cross-environment DNS resolution for hybrid clouds](https://www.alibabacloud.com/help/en/dns/pvtz-implementation-of-on-cloud-off-cloud-domain-name-resolution-exchange-based-on-intranet-dns-resolution): hướng dẫn DNS hai chiều giữa cloud và datacenter.
- [Private DNS — Forwarding Management](https://www.alibabacloud.com/help/en/dns/pvtz-forwarding-management): outbound endpoint, forwarding rule và effective scope.
- [Private DNS — Inbound endpoints](https://www.alibabacloud.com/help/en/dns/pvtz-inbound-endpoint): inbound service IP, VPC phạm vi, firewall UDP/TCP 53 và trạng thái endpoint.
- [Private DNS — Set domain name scope](https://www.alibabacloud.com/help/en/dns/pvtz-effective-scope-settings): liên kết zone/record/forwarding với VPC.
- [Private DNS — Recursive resolution proxy for subdomains](https://www.alibabacloud.com/help/en/dns/pvtz-subdomain-name-recursive-resolution-proxy): thứ tự phân giải, record chưa có và public recursion.
- [Private DNS — Associate VPCs across accounts](https://www.alibabacloud.com/help/en/dns/pvtz-cross-account-vpc-association): mở rộng vùng hiệu lực zone nhiều account và các ràng buộc.
- [Private DNS — Billing](https://www.alibabacloud.com/help/en/dns/pvtz-product-billing): phí authoritative zone, forwarding, inbound IP, query và traffic analysis.
- [Private DNS — Manage traffic analysis](https://www.alibabacloud.com/help/en/dns/yw-turn-on-off-flow-analysis): giám sát truy vấn DNS.
- [CEN — What is Cloud Enterprise Network?](https://www.alibabacloud.com/help/en/cen/product-overview/what-is-cen): mô hình CEN, TR theo region và inter-region connection.
- [CEN — How transit routers work](https://www.alibabacloud.com/help/en/cen/product-overview/how-transit-routers-work): route table, longest-prefix match và route conflict.
- [CEN — Route learning](https://www.alibabacloud.com/help/en/cen/user-guide/route-learning): propagation, route table association và các trường hợp xung đột.
- [VPC — Route tables](https://www.alibabacloud.com/help/en/vpc/vpc-route-table/): hệ thống route, custom route và kết nối CEN.
- [CEN — Create a VPN connection](https://www.alibabacloud.com/help/en/cen/user-guide/attach-an-ipsec-vpn-connection-to-a-transit-router): VPN attachment với Enterprise Transit Router và dự phòng.
- [Private DNS — Cross-account/private zone resolution FAQ](https://www.alibabacloud.com/help/en/dns/pvtz-faq/): phạm vi dịch vụ, DNS mặc định và các giới hạn.

Một thiết kế hybrid DNS tốt cần **đúng tên miền, đúng record, đúng phạm vi resolver**, cùng **đường IP hai chiều và chính sách bảo mật**. Khi cả hai lớp được quản lý và kiểm thử cùng nhau, ứng dụng Alibaba Cloud có thể truy cập dịch vụ on-premises hoặc liên region bằng tên miền ổn định, có khả năng quan sát, dự phòng và dự toán chi phí.

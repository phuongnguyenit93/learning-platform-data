# VPC endpoint và truy cập dịch vụ qua PrivateLink trên Alibaba Cloud

## 1. Bối cảnh: vì sao cần điểm truy cập dịch vụ riêng tư?

Trong một hệ thống Alibaba Cloud, máy chủ ECS hoặc ứng dụng Spring Boot chạy trên ACK thường cần gọi dịch vụ khác: API nội bộ, OSS, dịch vụ xử lý sự kiện hoặc dịch vụ của đối tác. Nếu ứng dụng đi qua endpoint công cộng, nhóm vận hành cần xét đường ra Internet, NAT/EIP, chính sách tường lửa, xác thực, mã hóa và mức phơi lộ tài nguyên.

**PrivateLink** của Alibaba Cloud cho phép **service consumer** (bên sử dụng dịch vụ) truy cập **endpoint service** (dịch vụ được chia sẻ) thông qua **VPC endpoint** trên mạng riêng. Với **interface endpoint**, người dùng nhìn thấy một điểm vào có địa chỉ IP riêng ngay trong VPC của mình; lưu lượng đến điểm vào được PrivateLink chuyển tiếp tới dịch vụ đích. Nhờ vậy, bên cung cấp có thể mở một API cho những VPC/tài khoản được chỉ định mà không cần cung cấp IP công cộng cho API đó.

Bài học thuộc chương **Nền tảng mạng VPC** của module **CLOUD_PROVIDERS_ALIBABA**. Nội dung kết nối trực tiếp với thiết kế hạ tầng an toàn và có khả năng mở rộng trên Alibaba Cloud: VPC, vSwitch, ECS, OSS, RAM, load balancer, container, serverless, khả năng quan sát và kiểm soát chi phí.

Sau bài học, người học có thể:

1. Phân biệt **VPC endpoint, endpoint service và service resource**.
2. Giải thích luồng lưu lượng giữa VPC consumer và VPC provider, kể cả khác tài khoản.
3. Biết khi nào dùng **interface endpoint**, khi nào cân nhắc gateway endpoint, peering, CEN hoặc NAT.
4. Thiết kế DNS, security group, whitelist, xác thực ứng dụng và tính sẵn sàng đa zone.
5. Tạo một mô hình thực hành, kiểm tra bằng DNS/HTTPS, chẩn đoán lỗi và ước lượng chi phí PrivateLink.

> Lưu ý về phạm vi: Các ví dụ mô tả cơ chế kiến trúc; tên nút console, danh sách dịch vụ hỗ trợ, region/zone, hạn mức và biểu phí phải được kiểm tra ở tài khoản/region triển khai. Tài liệu Alibaba Cloud cập nhật năm 2026 đã hỗ trợ một số kết nối PrivateLink **liên vùng**, nhưng điều này không có nghĩa mọi endpoint service và mọi cặp region đều hỗ trợ.

## 2. Các khái niệm cần nắm

### 2.1. VPC và điểm vào dịch vụ

**Virtual Private Cloud (VPC)** là mạng ảo do khách hàng cấu hình trong Alibaba Cloud. Trong VPC có thể bố trí vSwitch, route table, security group và các tài nguyên như ECS, load balancer hoặc cơ sở dữ liệu. Mặc định, những VPC riêng biệt không tự có quyền trao đổi mạng với nhau.

**VPC endpoint** là một đối tượng điểm truy cập từ VPC consumer tới một dịch vụ đích. Với loại **interface endpoint** của PrivateLink, hệ thống tạo **Elastic Network Interface (ENI)** trong các vSwitch/zone được chọn và gán IP thuộc dải địa chỉ riêng của VPC consumer. Ứng dụng gọi DNS/IP của endpoint thay vì phải định tuyến trực tiếp tới các máy chủ trong VPC provider.

**Endpoint service** là đối tượng do bên cung cấp tạo để công bố một dịch vụ có thể được truy cập qua PrivateLink. Đối với dịch vụ do khách hàng tự vận hành, endpoint service thường liên kết đến **service resource** là load balancer được hỗ trợ.

### 2.2. Các thành phần và trách nhiệm

| Thành phần | Thuộc bên nào? | Nhiệm vụ chính |
| --- | --- | --- |
| Service provider | Bên cung cấp API/dịch vụ | Vận hành backend, load balancer, endpoint service, quy tắc chia sẻ |
| Service consumer | Bên gọi API/dịch vụ | Tạo endpoint trong VPC, cấu hình security group, DNS và client |
| Endpoint service | Provider | Công bố dịch vụ, tên dịch vụ, service resource, allowlist và cơ chế duyệt kết nối |
| Service resource | Provider | NLB, ALB hoặc CLB chuyển tiếp đến backend tương ứng; trường hợp GWLB phục vụ thiết bị mạng |
| Interface endpoint | Consumer | Tạo ENI/IP riêng trong vSwitch được chọn; làm điểm vào dịch vụ |
| Endpoint connection | Kết nối giữa hai bên | Thể hiện yêu cầu kết nối, phê duyệt và trạng thái hoạt động |
| Endpoint DNS | Consumer sử dụng | Tên miền để ứng dụng tìm điểm vào; có thể là tên chung hoặc theo zone |
| RAM / endpoint security group / ACL | Theo phạm vi mỗi bên | Kiểm soát ai được tạo đối tượng và lưu lượng nào đi qua |
| Ứng dụng và cơ chế xác thực | Cả hai bên | TLS, token, quyền nghiệp vụ, chống lạm dụng, audit |

**Điểm cốt lõi:** PrivateLink cung cấp **đường truy cập đến dịch vụ được công bố**. Nó không tự biến hai VPC thành một mạng chung có thể kết nối tùy ý tới mọi IP và mọi cổng.

### 2.3. Mối quan hệ trực quan

~~~mermaid
flowchart LR
  subgraph CA["Tài khoản A - Consumer"]
    subgraph VA["VPC Consumer"]
      APP["Spring Boot trên ECS / ACK"]
      EP["Interface endpoint<br/>ENI + IP riêng"]
      APP -->|"HTTPS / TCP"| EP
    end
  end
  subgraph PB["Tài khoản B - Provider"]
    ES["Endpoint service<br/>allowlist + duyệt kết nối"]
    subgraph VP["VPC Provider"]
      LB["NLB / ALB / CLB"]
      S1["API instance 1"]
      S2["API instance 2"]
      LB --> S1
      LB --> S2
    end
    ES --> LB
  end
  EP -->|"PrivateLink: kết nối dịch vụ riêng tư"| ES
~~~

Hai bên có thể thuộc **cùng một tài khoản hoặc hai tài khoản khác nhau**. Với kết nối khác tài khoản, provider phải cho phép consumer sử dụng endpoint service; chỉ biết tên endpoint service chưa đủ để tạo kết nối được chấp nhận.

## 3. Phân biệt những loại endpoint dễ nhầm

Alibaba Cloud có các cách truy cập dịch vụ riêng tư khác nhau. Trong chương này, trọng tâm là **interface endpoint dùng PrivateLink**, nhưng cần hiểu các trường hợp liên quan.

| Loại | Cơ chế | Trường hợp tiêu biểu | Lưu ý |
| --- | --- | --- | --- |
| **Interface endpoint (PrivateLink)** | ENI/IP riêng trong VPC consumer; yêu cầu được chuyển tới endpoint service | API nội bộ, dịch vụ Alibaba Cloud được hỗ trợ, SaaS của đối tác | Có kết nối và các lớp bảo mật, tính phí PrivateLink |
| **Gateway endpoint** | Điểm vào logic gắn với định tuyến/prefix dịch vụ trong VPC | Truy cập OSS khi sản phẩm hỗ trợ | **Không dựa trên PrivateLink**; phạm vi dịch vụ và chính sách khác |
| **Gateway Load Balancer endpoint (GWLBe)** | Kết nối endpoint service sử dụng GWLB, có thể làm next hop trong route table | Dẫn lưu lượng qua thiết bị bảo mật/kiểm tra gói | Thiết kế chuyên dụng cho network appliance, không thay giao diện API thông thường |
| **Reverse endpoint** | Cho phép dịch vụ Alibaba Cloud được ủy quyền truy cập tài nguyên nhất định trong VPC người dùng | Tích hợp được sản phẩm Alibaba Cloud hỗ trợ | Chiều khởi tạo khác interface endpoint thông thường |

Theo tài liệu Alibaba Cloud cập nhật năm 2026, **gateway endpoint** hiện phục vụ OSS và có cấu hình dựa trên endpoint policy; **interface endpoint** hỗ trợ nhiều dịch vụ hơn và có security group, network ACL cùng các khả năng mạng khác. Không được gọi gateway endpoint là một interface endpoint PrivateLink.

### 3.1. So sánh PrivateLink với VPC peering, CEN và NAT

| Giải pháp | Đối tượng kết nối | Điều thường phải cấu hình | Phù hợp khi |
| --- | --- | --- | --- |
| PrivateLink interface endpoint | **Một dịch vụ** hoặc nhóm dịch vụ được công bố dưới endpoint service | Endpoint service, service whitelist, endpoint, security group, DNS, xác thực | Chia sẻ API cho VPC/đối tác theo phạm vi hẹp |
| VPC peering | Mạng của hai VPC | Peering, route hai chiều, firewall, CIDR không chồng lấn | Nhiều luồng cần truy cập trực tiếp giữa các mạng |
| Cloud Enterprise Network (CEN) | Nhiều VPC/mạng theo cấu trúc kết nối | Thành phần kết nối và định tuyến phù hợp | Kiến trúc nhiều VPC/hybrid với nhu cầu định tuyến rộng |
| NAT Gateway/EIP | Đường ra hoặc vào theo cấu hình NAT/Internet | NAT rule, route, EIP, security policy | Cần truy cập Internet hay dịch vụ công cộng |
| PrivateLink + VPN/Express Connect | On-premises tới endpoint trong VPC đã có kết nối mạng | Kết nối on-prem → VPC endpoint, DNS, endpoint bảo mật | Máy tại trung tâm dữ liệu cần sử dụng dịch vụ qua một điểm vào riêng |

**Khác biệt quan trọng:** với interface endpoint, ứng dụng consumer kết nối đến **IP riêng của ENI trong VPC của chính mình**. Điều này giảm nhu cầu định tuyến trực tiếp đến toàn bộ mạng provider và có thể giải quyết bài toán chồng lấn CIDR khi chia sẻ dịch vụ. Tuy nhiên, nếu từ on-premises hoặc một VPC khác cần đi tới VPC chứa endpoint, đường mạng trung gian vẫn phải được thiết kế và định tuyến hợp lệ.

## 4. Luồng truy cập dịch vụ qua PrivateLink

### 4.1. Từng bước xử lý một request

Giả sử một ứng dụng Spring Boot trong VPC A gọi API học viên do VPC B cung cấp.

1. **Provider** triển khai API trên ECS/ACK sau một load balancer được PrivateLink hỗ trợ.
2. Provider tạo **endpoint service**, thêm load balancer làm service resource, cấu hình danh sách tài khoản consumer được phép và lựa chọn có yêu cầu phê duyệt thủ công không.
3. **Consumer** tạo interface endpoint trong VPC A, chọn tên endpoint service, zone/vSwitch và security group.
4. Provider duyệt yêu cầu kết nối nếu dịch vụ yêu cầu duyệt. Endpoint và endpoint connection chuyển sang trạng thái hoạt động phù hợp.
5. Ứng dụng consumer tra cứu **DNS của endpoint** để nhận IP của ENI trong VPC A.
6. Client mở phiên TCP/TLS tới endpoint; PrivateLink chuyển lưu lượng tới service resource trong VPC B.
7. Load balancer chọn backend khỏe; ứng dụng provider xác thực request và thực thi nghiệp vụ.
8. Phản hồi đi trở lại consumer qua kết nối đã thiết lập.

~~~mermaid
sequenceDiagram
  participant Client as Spring Boot - Consumer VPC
  participant DNS as DNS resolver
  participant EP as Interface endpoint / ENI
  participant PL as PrivateLink
  participant LB as Provider Load Balancer
  participant API as Backend API
  Client->>DNS: Phân giải endpoint domain
  DNS-->>Client: IP riêng của ENI
  Client->>EP: Kết nối TCP/TLS
  EP->>PL: Chuyển lưu lượng theo endpoint service
  PL->>LB: Kết nối tới service resource
  LB->>API: Chuyển request tới backend
  API-->>LB: HTTP response
  LB-->>PL: Response
  PL-->>EP: Response
  EP-->>Client: Response
~~~

**DNS trả về IP riêng không tự bảo đảm request thành công.** Endpoint connection, security group, NACL, cổng listener, health check, TLS và quyền truy cập nghiệp vụ đều phải hợp lệ.

### 4.2. Giới hạn vùng và tính sẵn sàng

Ở triển khai **cùng region**, endpoint và endpoint service nằm trong cùng vùng hỗ trợ, nhưng tài nguyên của hai bên ở các VPC khác nhau. Bên provider cần có backend và service resource khả dụng tại những zone được công bố; consumer chọn vSwitch ở các zone tương thích.

Từ năm **2026**, PrivateLink có khả năng kết nối **cross-region** cho những dịch vụ/cặp region hỗ trợ. Provider có thể công bố các region consumer được phép kết nối; consumer bật lựa chọn cross-region khi tạo endpoint. Đối với dịch vụ Alibaba Cloud, danh sách sản phẩm chấp nhận cross-region còn có giới hạn. Nếu không bật hoặc không được hỗ trợ, phải triển khai theo cùng region hoặc chọn mạng kết nối khác.

Để tăng tính sẵn sàng, nên:

- Cấu hình service resource/backend hoạt động ở **ít nhất hai availability zone** khi sản phẩm và nhu cầu cho phép.
- Tạo endpoint tại **nhiều zone**, với vSwitch đủ IP trống cho ENI.
- Ưu tiên sử dụng **endpoint domain name chung** khi cần cơ chế chuyển đổi zone; tên miền riêng của một zone có thể buộc client vào zone đó.
- Đặt health check có ý nghĩa trên load balancer và ứng dụng; kiểm thử khi một backend hoặc zone bị lỗi.
- Đặt timeout/retry có giới hạn và circuit breaker nếu workload là API quan trọng; bảo đảm idempotency với các thao tác ghi.

Không mặc định PrivateLink có thể loại bỏ lỗi ứng dụng hoặc mất dịch vụ khi toàn bộ backend/database của provider bị gián đoạn.

## 5. Thiết lập PrivateLink để chia sẻ API tự quản lý

### 5.1. Kiến trúc bài thực hành

Nhóm đào tạo vận hành API xử lý bài học tại **VPC Provider**. Nhóm phát triển khác cần gọi API từ **VPC Consumer** mà không mở public IP cho backend.

Các giá trị sau là **ví dụ minh họa**, không phải cấu hình thật của tài khoản:

| Thành phần | Giá trị minh họa | Vai trò |
| --- | --- | --- |
| VPC Provider | 10.20.0.0/16 | Chứa API nội bộ |
| Provider vSwitch zone A/B | 10.20.1.0/24, 10.20.2.0/24 | Chạy backend và load balancer |
| Spring Boot API | HTTPS trên 443 qua ALB/NLB phù hợp | Xử lý yêu cầu học viên |
| Endpoint service | Tên do PrivateLink cấp | Công bố API |
| VPC Consumer | 10.30.0.0/16 | Chứa dịch vụ gọi API |
| Consumer vSwitch zone A/B | 10.30.1.0/24, 10.30.2.0/24 | Chứa ENI endpoint và workload |
| Interface endpoint | Tên và ID do hệ thống cấp | Điểm vào riêng tư trong VPC consumer |
| Client | ECS/ACK Spring Boot | Gọi API qua HTTPS |

Với PrivateLink thông thường không cần cấp route truy cập trực tiếp đến dải CIDR 10.20.0.0/16 trong VPC consumer. Lưu lượng đi tới ENI có IP thuộc VPC consumer rồi qua PrivateLink. Các dải trên được chọn **không chồng lấn để dễ thực hành**, không phải khẳng định mọi kết nối PrivateLink bắt buộc hai VPC phải có CIDR khác nhau.

### 5.2. Phần A: chuẩn bị phía service provider

**Bước 1 — Xây dựng API.** Triển khai Spring Boot API trên ECS/ACK trong private vSwitch. Tạo endpoint kiểm tra sức khỏe và một API thử nghiệm chỉ trả dữ liệu giả, ví dụ GET /api/v1/lessons/demo. API cần xác thực ở tầng ứng dụng khi sử dụng thật.

**Bước 2 — Tạo load balancer.** Chọn NLB/ALB/CLB có tính năng tương thích với PrivateLink tại region và cấu hình dự kiến. Với API HTTP/HTTPS và nhu cầu route theo host/path, ALB có thể phù hợp; với TCP hoặc yêu cầu tầng truyền tải, cân nhắc NLB. Đưa backend vào server group, cấu hình listener, chứng chỉ/TLS và health check.

**Bước 3 — Tạo endpoint service.** Trong PrivateLink console, chọn tạo **Endpoint Service**, liên kết load balancer vừa chuẩn bị. Nhận **service name** được cấp, ghi nhận người sở hữu, region, zone và các cổng dịch vụ.

**Bước 4 — Giới hạn consumer.** Thêm **Alibaba Cloud account UID** cần sử dụng dịch vụ vào **service whitelist**. Đối với kết nối qua tài khoản khác, cấu hình này xác định ai có thể tìm và khởi tạo yêu cầu đến endpoint service. Nên bật **phê duyệt kết nối thủ công** nếu có yêu cầu kiểm soát người tiêu thụ.

**Bước 5 — Rà soát bảo mật backend.** Chỉ để listener phục vụ luồng cần thiết, giới hạn quyền truy cập backend, giữ RAM ở mức tối thiểu, cấu hình HTTPS và xác thực API. Whitelist của PrivateLink **không thay thế** việc xác minh quyền nghiệp vụ của người gọi.

### 5.3. Phần B: tạo interface endpoint ở consumer

**Bước 1 — Kích hoạt PrivateLink** nếu tài khoản chưa mở sản phẩm; kiểm tra region/zone và quota.

**Bước 2 — Chuẩn bị VPC và vSwitch.** Tạo hoặc chọn VPC consumer; chọn ít nhất một vSwitch, tốt nhất hai zone nếu kiến trúc yêu cầu HA, có IP trống để tạo ENI.

**Bước 3 — Chuẩn bị security group.** Tạo security group dùng cho endpoint. Chỉ cho nguồn là subnet hoặc tập workload cần sử dụng API truy cập tới cổng đã công bố, ví dụ TCP 443. Kiểm tra cả outbound rule của workload và các ACL.

**Bước 4 — Tạo Interface Endpoint.** Chọn loại dịch vụ khác (dịch vụ tự tạo/đối tác, tên trường tùy console), nhập **endpoint service name** của provider, xác minh service name, chọn VPC/vSwitch/zone/security group và tạo endpoint.

**Bước 5 — Chờ chấp thuận.** Nếu provider không bật auto-accept, yêu cầu kết nối phải được người quản trị provider duyệt. Kiểm tra các trạng thái **Available** cho endpoint và **Connected** cho endpoint connection theo hiển thị của dịch vụ.

**Bước 6 — Ghi nhận DNS.** Sao chép endpoint domain name do hệ thống cung cấp; cấu hình ứng dụng gọi tên miền phù hợp. Nếu API yêu cầu Host header/SNI hoặc TLS certificate gắn với FQDN riêng, thiết kế DNS/TLS tương ứng (phần 7), tránh tắt kiểm tra chứng chỉ.

**Bước 7 — Kiểm thử.** Từ ECS nằm trong VPC consumer, kiểm tra DNS, khả năng kết nối tới endpoint, HTTP response, phân quyền API và giám sát lưu lượng.

### 5.4. Luồng thiết lập hai bên

~~~mermaid
flowchart TD
  P1["Provider: API chạy khỏe"] --> P2["Tạo NLB / ALB / CLB phù hợp"]
  P2 --> P3["Tạo endpoint service + whitelist"]
  P3 --> C1["Consumer: VPC, vSwitch, security group"]
  C1 --> C2["Tạo interface endpoint bằng service name"]
  C2 --> D{"Cần duyệt kết nối?"}
  D -->|"Có"| P4["Provider chấp thuận"]
  D -->|"Không"| C3["Xác nhận kết nối"]
  P4 --> C3
  C3 --> T["Kiểm tra DNS + TCP/TLS + API"]
  T --> O["Theo dõi CloudMonitor, log, chi phí"]
~~~

## 6. Kết nối từ VPC tới dịch vụ Alibaba Cloud

PrivateLink còn cho phép consumer truy cập những **Alibaba Cloud services đã tích hợp PrivateLink**, thay vì chỉ truy cập dịch vụ tự tạo. Bên sử dụng tạo interface endpoint với loại **Alibaba Cloud Service**, chọn dịch vụ xuất hiện trong danh sách được hỗ trợ tại region, sau đó cấu hình mạng và quyền truy cập phù hợp.

Ví dụ **Object Storage Service (OSS)** có dịch vụ PrivateLink cho các region được hỗ trợ. Tên dịch vụ trong tài liệu có dạng:

~~~text
com.aliyuncs.privatelink.{RegionId}.oss
~~~

Trong đó **RegionId** là định danh region thực tế; đây là mẫu tên tham khảo, không phải địa chỉ URL trực tiếp để gọi OSS. Consumer phải tạo endpoint, sử dụng **endpoint domain name** do hệ thống cung cấp và cấu hình SDK/HTTP request theo hướng dẫn của OSS cho loại endpoint đó.

### 6.1. Ví dụ: Spring Boot đọc tài liệu từ OSS bằng đường riêng tư

~~~mermaid
flowchart LR
    subgraph VPC["VPC ứng dụng học tập"]
      APP["Spring Boot / ECS"]
      VPCE["Interface endpoint cho OSS"]
      APP -->|"OSS SDK, HTTPS"| VPCE
    end
    VPCE -->|"PrivateLink"| OSS["Alibaba Cloud OSS"]
    RAM["RAM role / Access policy"] -. "Ủy quyền thao tác" .-> OSS
    SG["Security group, ACL"] -. "Giới hạn nguồn mạng" .-> VPCE
~~~

Để triển khai:

1. Tạo VPC và vSwitch nơi ứng dụng chạy; bảo đảm OSS PrivateLink có trong danh sách sản phẩm hỗ trợ của region.
2. Tạo interface endpoint cho OSS với security group và zone phù hợp.
3. Sử dụng RAM role/credential provider của ứng dụng với quyền đọc bucket/prefix đúng nhu cầu, ví dụ quyền đọc object tại thư mục tài liệu bài giảng.
4. Nếu sản phẩm hỗ trợ **custom endpoint policy**, giới hạn thêm principal, Action, Resource của request qua endpoint; đồng thời kiểm tra **OSS bucket policy** và các lớp quản lý quyền khác.
5. Cấu hình OSS SDK sử dụng endpoint tương ứng; kiểm tra **định dạng Host, ký request, bucket và TLS** theo tài liệu SDK/version.
6. Kiểm thử truy cập object được phép, object ngoài prefix, hành động xóa và khả năng hoạt động khi endpoint zone không sẵn sàng.

**Điểm phân biệt:** có thể không cần NAT Gateway cho một số luồng truy cập OSS qua PrivateLink nếu toàn bộ request ứng dụng đi qua endpoint riêng đã cấu hình. Nhưng các dependency khác như cập nhật OS, gọi API ngoài cloud hoặc kéo image từ registry có thể vẫn cần đường ra mạng theo thiết kế riêng. Không kết luận “VPC không cần Internet” chỉ vì một dịch vụ đã có endpoint.

### 6.2. Endpoint policy có thay thế RAM/bucket policy không?

**Không.** Endpoint policy là một lớp giới hạn những request qua điểm vào khi dịch vụ hỗ trợ; RAM policy quy định quyền của danh tính; bucket/resource policy áp dụng ở phía tài nguyên. Bên gọi phải thỏa mãn các lớp kiểm soát liên quan.

Theo tài liệu Alibaba Cloud cập nhật **tháng 6–10/2026**:

- Các Alibaba Cloud services hỗ trợ **interface endpoint** có **default endpoint policy**.
- Khả năng gắn **custom endpoint policy** cho interface endpoint được tài liệu ghi nhận ở **OSS** và **PAI - AI WorkSpace**; không nên mặc định mọi dịch vụ đều cho tùy chỉnh.
- Với **endpoint service do người dùng hoặc đối tác tạo**, custom endpoint policy kiểu này không phải cơ chế được hỗ trợ; cần dùng whitelist, duyệt kết nối, security group và xác thực ở backend.

Cấu trúc JSON policy khi sản phẩm hỗ trợ phải theo đúng Action/Resource của dịch vụ. Không sao chép policy OSS sang một dịch vụ khác mà chưa kiểm tra quyền được nhận diện.

## 7. Thiết kế DNS, TLS và truy cập từ mạng khác

### 7.1. Tên miền của endpoint

Khi interface endpoint được tạo, Alibaba Cloud cung cấp tên miền cấp endpoint và trong những trường hợp phù hợp có thêm tên miền theo zone. Định dạng minh họa từ tài liệu:

~~~text
{endpoint-id}.{endpoint-service-id}.{service-region}.privatelink.aliyuncs.com
~~~

Tên miền endpoint được phân giải thành IP của các ENI tại VPC consumer. Các bản ghi tên miền endpoint có thể được phân giải bởi resolver ngoài VPC, nhưng **phân giải được IP riêng không đồng nghĩa có tuyến mạng tới IP đó**.

Nếu hệ thống cung cấp cấu hình **custom service domain name**, việc ánh xạ tên riêng đến endpoint có phạm vi và điều kiện cụ thể. Cơ chế PrivateZone có thể chỉ có hiệu lực trong VPC chứa endpoint; client ở VPC/on-premises khác cần kết nối và cấu hình DNS tương ứng. Không tự ý tạo bản ghi chồng lấn tên dịch vụ nếu chưa kiểm chứng phạm vi DNS và điều kiện hỗ trợ của endpoint.

### 7.2. TLS, Host header và SNI

Một API HTTPS thường xác thực **hostname** bằng TLS certificate. Khi client đổi từ api.service.example sang endpoint domain name được tạo tự động, chứng chỉ của backend có thể không khớp hostname mà client sử dụng. Với ALB/NLB/CLB và cấu hình TLS khác nhau, cần quyết định:

- TLS kết thúc tại load balancer hay được chuyển tới backend?
- Tên miền nào là **địa chỉ API ổn định** mà client sử dụng?
- Ai quản lý certificate phù hợp với hostname đó?
- DNS riêng trong consumer VPC có trả IP của endpoint như thiết kế hay không?
- Có cần giữ nguyên **Host header và TLS SNI** cho route nhiều domain không?

**Không sửa lỗi TLS bằng cách tắt certificate verification trong SDK hay dùng tham số bỏ kiểm tra chứng chỉ.** Nếu cần thử tạm một tên miền nội bộ, cấu hình DNS và certificate tương ứng hoặc dùng công cụ kiểm thử giữ đúng Host/SNI.

### 7.3. Truy cập từ on-premises hoặc VPC thứ ba

Giả sử doanh nghiệp đã nối trung tâm dữ liệu với VPC Consumer bằng VPN Gateway hoặc Express Connect. Hệ thống tại chỗ có thể dùng endpoint trong VPC nếu:

1. Có route mạng hợp lệ từ on-premises tới IP riêng của ENI endpoint và đường phản hồi.
2. Security group/NACL cho phép nguồn và cổng cần thiết.
3. DNS ở phía on-premises phân giải đúng endpoint hostname; với custom domain có thể phải cấu hình forwarding/PrivateZone.
4. Kết nối hybrid có đủ băng thông, dự phòng và chính sách truy cập.
5. Ứng dụng vẫn xác thực và kiểm tra certificate như khi gọi từ ECS.

PrivateLink **không tự thiết lập** VPN/Express Connect cho mạng on-premises. Đây là hai lớp kết nối bổ sung nhau: mạng hybrid đưa lưu lượng đến điểm vào ở VPC; PrivateLink đưa lưu lượng từ điểm vào tới service resource.

## 8. Bảo mật theo nhiều lớp

### 8.1. Các lớp kiểm soát và giới hạn

| Lớp kiểm soát | Quản lý ở đâu? | Chặn điều gì? |
| --- | --- | --- |
| RAM cho PrivateLink | Tài khoản consumer/provider | Ai được tạo/xóa endpoint, endpoint service, sửa whitelist và kết nối |
| Service whitelist | Provider endpoint service | Tài khoản nào được phép yêu cầu truy cập dịch vụ |
| Connection acceptance | Provider endpoint service | Endpoint connection nào được chấp thuận |
| Endpoint security group | Consumer | Nguồn/cổng lưu lượng nào được tiếp cận ENI endpoint |
| Network ACL | vSwitch/VPC liên quan | Phạm vi lưu lượng đến/đi ở cấp subnet theo cơ chế được hỗ trợ |
| Endpoint policy (nếu dịch vụ hỗ trợ) | Consumer | Principal/action/resource nào được sử dụng qua endpoint |
| Backend security | Provider load balancer và backend | Listener, network policy, bảo vệ ứng dụng |
| TLS và authentication | Ứng dụng producer/consumer | Mã hóa, xác minh server và danh tính client |
| Authorization nghiệp vụ | API Spring Boot | Client nào được đọc/sửa dữ liệu cụ thể |

**Một lớp cho phép không làm các lớp còn lại tự động cho phép.** Thí dụ provider cho tài khoản consumer vào whitelist, nhưng nếu endpoint security group chặn TCP 443 thì client không kết nối được. Nếu mọi lớp mạng đều thông, backend vẫn cần xác minh bearer token hoặc một cơ chế ứng dụng tương đương.

### 8.2. Quy tắc bảo mật thực tế

- Tạo **security group riêng cho endpoint** khi cần quản trị độc lập và kiểm toán; chỉ cho nguồn workload/subnet đã xác định đến đúng port.
- Kiểm tra **egress của nguồn** và **ingress của endpoint**, cùng với NACL và các policy khác. Tránh quy tắc mở rộng mọi nguồn/cổng mà không có lý do.
- Với endpoint service khác tài khoản, dùng allowlist giới hạn **account UID**, duyệt kết nối khi phù hợp và ghi nhận ai phê duyệt.
- Sử dụng **HTTPS/TLS hoặc mTLS** theo yêu cầu bảo mật. PrivateLink sử dụng mạng riêng nhưng không phải lời hứa rằng dữ liệu luôn được mã hóa đầu cuối.
- Giữ ứng dụng backend yêu cầu **xác thực/ủy quyền nghiệp vụ**; không coi địa chỉ IP riêng là bằng chứng người gọi đáng tin cậy.
- Không phát RAM AccessKey dài hạn trong mã nguồn Spring Boot. Với ECS, ACK hoặc runtime phù hợp, đánh giá RAM role và credentials tạm thời.
- Giới hạn quyền người có thể thay đổi endpoint, endpoint service, load balancer và DNS vì những thao tác này có thể thay đổi đường đi hoặc phạm vi truy cập.
- Bật audit và cảnh báo cho việc thay đổi whitelist, trạng thái connection, security group, resource backend.

### 8.3. Mô hình Zero Trust ở tầng API

PrivateLink giải quyết **đường kết nối mạng**, không xác định người học nào được xem tài liệu nào. Với API khóa học:

~~~text
Spring Boot client
  -> endpoint PrivateLink (mạng riêng)
  -> provider load balancer (TLS / listener)
  -> Spring Boot API (JWT/OIDC hoặc cơ chế xác thực tương ứng)
  -> kiểm tra quyền tài nguyên: courseId, tenantId, owner
  -> trả dữ liệu trong phạm vi được phép
~~~

Một sinh viên đã truy cập được endpoint mạng vẫn phải được backend từ chối nếu cố đọc điểm thi của người khác. Tenant isolation, rate limiting, audit request và kiểm tra quyền nghiệp vụ vẫn phải thực hiện ở ứng dụng.

## 9. Quan sát, độ tin cậy và chi phí

### 9.1. Những gì cần theo dõi

**Ở phía consumer:**

- Trạng thái endpoint, trạng thái endpoint connection, số ENI và các zone.
- Kết quả DNS, tỷ lệ timeout, lỗi TCP reset, lỗi TLS, lỗi HTTP từ backend.
- Lưu lượng qua endpoint, băng thông, thời gian phản hồi p50/p95/p99 của client.
- Các thay đổi security group, route mạng nguồn, DNS và quyền RAM.

**Ở phía provider:**

- Trạng thái endpoint service, danh sách consumer và yêu cầu kết nối chưa duyệt.
- Load balancer listener, backend health check, số connection, lỗi 4xx/5xx.
- Độ trễ ứng dụng, CPU/memory ECS/ACK, thread pool và database connection.
- Thay đổi quyền truy cập và khả năng chịu tải khi nhiều consumer cùng gọi.

**CloudMonitor** có thể cung cấp metric/cảnh báo cho endpoint, endpoint zone/ENI và endpoint service; các dịch vụ log và flow log được hỗ trợ có thể giúp truy vết đường mạng. Cần đối chiếu tên metric/quota tại region cụ thể trước khi cấu hình alert.

### 9.2. Thiết kế đa zone và các điểm lỗi

Một endpoint có thể phân bố ở nhiều zone, nhưng toàn tuyến còn phụ thuộc:

1. ENI/endpoint ở consumer.
2. Hạ tầng PrivateLink và endpoint connection.
3. Service resource/load balancer của provider.
4. Backend API, database, cache và các dependency của provider.
5. DNS resolver và kết nối từ client tới endpoint.

Chỉ tạo endpoint ở hai zone **chưa đủ** nếu backend API chỉ chạy một instance một zone hoặc database không có phương án HA. Nên thử chuyển tải khi một zone của consumer hoặc provider mất khả dụng, theo dõi DNS cache và cách client tái kết nối.

### 9.3. Cách tính chi phí

PrivateLink có thể tính phí **endpoint instance theo số zone và thời gian**, cùng **lưu lượng dữ liệu** qua endpoint. Kết nối cross-region có thể phát sinh phí truyền dữ liệu liên vùng; với endpoint service tự tạo, cấu hình bên chi trả có thể được chọn khi tạo service và không dễ thay đổi sau đó.

Mô hình chi phí khái niệm:

~~~text
PrivateLink estimate
  = (endpoint zones x billed hours x instance rate)
  + (bidirectional data GB x transfer rate)
  + cross-region transfer charges (if applicable)
  + load balancer / backend / logging / other network charges
~~~

Đây là **công thức quản trị sơ bộ**, không phải hóa đơn hay báo giá. Dữ liệu upload và download đều cần xét theo cách tính lưu lượng song hướng; giá thực tế và loại phí khác biệt theo region, sản phẩm và cập nhật dịch vụ.

Khi chọn **PrivateLink so với NAT/peering/CEN**, hãy ước tính tổng chi phí: số endpoint, số zone, số consumer, lưu lượng hai chiều, phí load balancer, cross-region, kết nối hybrid, ghi log và chi phí vận hành. PrivateLink giảm độ phức tạp mạng ở bài toán chia sẻ dịch vụ, nhưng không mặc nhiên rẻ nhất với mọi lưu lượng.

## 10. Thực hành kiểm thử và xử lý sự cố

### 10.1. Chuẩn bị công cụ kiểm thử

Trên ECS trong VPC consumer, khi đã nhận được **endpoint domain name** thực tế từ console, có thể kiểm tra:

~~~bash
# Thay bằng tên endpoint thực tế đã tạo, không chứa access token/secret.
EP_HOST="vpce-example.service-example.region.privatelink.aliyuncs.com"

# 1. Kiểm tra tên miền được phân giải.
nslookup "$EP_HOST"

# 2. Kiểm tra cổng TCP mở được từ mạng nguồn.
# Ví dụ dùng bash với /dev/tcp; tùy shell có hỗ trợ hay không.
timeout 5 bash -c 'cat < /dev/null > /dev/tcp/"$1"/443' _ "$EP_HOST"

# 3. Kiểm tra HTTPS khi hostname và chứng chỉ đã được cấu hình tương thích.
curl --fail --silent --show-error --connect-timeout 3 --max-time 10 \
  "https://$EP_HOST/health"
~~~

**Đây là lệnh minh họa.** EP_HOST không phải endpoint thật. Nếu hostname/certificate của provider khác với tên endpoint tự sinh, bước 3 có thể trả lỗi TLS dù mạng thông; phải kiểm thử bằng FQDN được thiết kế đúng với TLS/SNI thay vì bỏ kiểm tra chứng chỉ. Lệnh timeout và thử cổng phụ thuộc công cụ cài sẵn trên máy.

Một kiểm tra thành công nên bao gồm **kết quả HTTP và danh tính dịch vụ**, không chỉ TCP 443 có thể mở. Với API dùng authentication, cần thử thêm trường hợp có token hợp lệ và trường hợp không có/không đủ quyền.

### 10.2. Ma trận kiểm thử có thể tái sử dụng

| Bài kiểm tra | Cách thực hiện | Kết quả mong đợi |
| --- | --- | --- |
| Endpoint tồn tại | Xem PrivateLink console/API | Trạng thái endpoint khả dụng |
| Connection được duyệt | Xem provider/consumer | Trạng thái connected/được chấp nhận |
| DNS đúng | Phân giải endpoint FQDN từ ECS consumer | Nhận địa chỉ IP riêng của ENI theo zone |
| Truy cập hợp lệ | HTTPS tới API bằng credential ứng dụng hợp lệ | Thành công theo nghiệp vụ |
| Nguồn không được phép | Gọi từ nguồn ngoài security group/ACL được cấp | Bị chặn theo chính sách mạng |
| Không có quyền nghiệp vụ | Gọi tài nguyên khác tenant với token hợp lệ | 403 hoặc hành vi từ chối tương ứng |
| Phục hồi đa zone | Ngắt một backend/zone trong môi trường kiểm thử | Đáp ứng mục tiêu thời gian khôi phục đã định |
| Cổng sai | Gọi cổng không được listener/SG cho phép | Không kết nối được |
| Giám sát | Xem metric/cảnh báo khi tạo tải | Metric và cảnh báo hiển thị theo thiết kế |
| Chi phí | Tổng hợp giờ endpoint zone và GB truyền | Có ước tính, cảnh báo ngân sách |

**Lưu ý:** Test từ nguồn bị cấm phải thực hiện trong mạng thử nghiệm do nhóm kiểm soát. Không dùng dịch vụ sản xuất để thử làm gián đoạn lưu lượng ngoài phạm vi được phép.

### 10.3. Bảng chẩn đoán lỗi theo tầng

| Triệu chứng | Nguyên nhân có thể | Hướng điều tra |
| --- | --- | --- |
| Không tạo được endpoint | Chưa bật PrivateLink, thiếu quota, không hỗ trợ region/zone | Kiểm tra khả năng sản phẩm và quyền RAM |
| Không tìm thấy endpoint service | Tên service sai, consumer UID chưa vào whitelist | Xem service name và danh sách cho phép |
| Connection không Connected | Provider chưa duyệt, từ chối, tài nguyên dịch vụ không sẵn sàng hoặc vấn đề tài khoản/phí | Kiểm tra trạng thái ở cả hai phía |
| DNS không phân giải | Client dùng tên sai, resolver không phù hợp, custom DNS chưa cấu hình | So sánh tên do console cấp, thử resolver trong VPC |
| DNS ra IP riêng nhưng TCP timeout | SG/NACL chặn, sai port, listener/backend không khỏe, đường tới endpoint bị lỗi | Kiểm tra ENI, source egress, endpoint ingress, load balancer |
| HTTPS báo chứng chỉ không hợp lệ | Host/SNI không khớp certificate | Sửa DNS/TLS, không tắt xác minh |
| HTTP 401/403 | Token ứng dụng thiếu/hết hạn, quyền nghiệp vụ bị từ chối, chính sách cloud áp dụng | Xem log xác thực, principal, Action và Resource |
| HTTP 502/503/504 | Backend không khỏe, target group/listener sai, timeout upstream | Kiểm tra load balancer và log API |
| Truy cập được từ ECS nhưng không được từ on-premises | Chưa có route/VPN/DNS forwarding/SG cho nguồn on-premises | Xem kết nối hybrid riêng |
| Tăng chi phí bất ngờ | Quá nhiều endpoint/zone, lưu lượng tăng, cross-region, backend phụ trợ | Kiểm tra billable items và lưu lượng song hướng |

### 10.4. Nguyên tắc chẩn đoán theo thứ tự

Khi một request thất bại, đi từ lớp dễ xác minh nhất:

1. Kiểm tra **endpoint service và endpoint connection** (tồn tại, được phép, đã kết nối).
2. Kiểm tra **DNS** (hostname, resolver và IP riêng).
3. Kiểm tra **network reachability** (nguồn, SG, NACL, cổng, LB và route nếu đến từ môi trường khác).
4. Kiểm tra **TLS/SNI** (hostname và certificate).
5. Kiểm tra **HTTP/gRPC/application protocol** (Host header, path, token, quyền nghiệp vụ).
6. Kiểm tra **backend** và dependency (health, database, logs, timeout).
7. Đo **latency/throughput** và trạng thái chuyển zone khi đã xác định được request chạy đúng.

Không xử lý lỗi bằng cách mở 0.0.0.0/0 cho mọi cổng hoặc tạm tắt TLS trên môi trường production. Thay đổi bảo mật phải gắn với một giả thuyết, phạm vi kiểm thử và bước thu hẹp sau khi xác minh.

## 11. Các quyết định kiến trúc quan trọng

### 11.1. Khi nào nên chọn PrivateLink?

**Tình huống A — Chia sẻ API giữa các tài khoản.** Một nhóm vận hành dịch vụ “course-catalog” trong tài khoản nền tảng; nhiều tài khoản ứng dụng cần gọi API nhưng không được thấy toàn bộ mạng provider. Chọn **interface endpoint + endpoint service**, mỗi consumer sử dụng một endpoint được quản lý và chịu kiểm soát truy cập riêng.

**Tình huống B — ECS/ACK gọi OSS.** Ứng dụng cần đọc object mà không muốn định tuyến lưu lượng qua Internet. Kiểm tra **OSS interface endpoint qua PrivateLink** và **OSS gateway endpoint** để chọn theo yêu cầu bảo mật, tính tương thích mạng, endpoint policy và chi phí. Đây là hai cơ chế khác nhau.

**Tình huống C — Hệ thống cũ tại trụ sở gọi API dịch vụ cloud.** Doanh nghiệp đã có VPN/Express Connect đến một VPC. Tạo interface endpoint ở VPC này, thiết kế route và DNS từ on-premises tới endpoint, bảo vệ API bằng TLS và authentication.

**Tình huống D — Nhiều ứng dụng cần giao tiếp hai chiều toàn mạng.** Nếu yêu cầu là định tuyến tới nhiều địa chỉ/mạng trong cả hai VPC, **VPC peering/CEN** có thể hợp lý hơn PrivateLink vì PrivateLink phục vụ mô hình truy cập dịch vụ cụ thể.

### 11.2. Những sai lầm phổ biến

**“PrivateLink là VPN giữa hai VPC.”** Sai: interface endpoint cung cấp điểm vào dịch vụ, không tự cung cấp định tuyến IP tổng quát hai chiều.

**“Dùng IP riêng nghĩa là dữ liệu đã mã hóa.”** Sai: đường riêng giảm phơi lộ Internet, nhưng vẫn cần thiết kế TLS/mTLS và bảo vệ khóa.

**“Provider đã whitelist tài khoản nên mọi ứng dụng trong consumer VPC đều được phép gọi API.”** Sai: còn security group, connection acceptance, chính sách liên quan và quyền nghiệp vụ của API.

**“DNS có IP riêng chứng minh kết nối khỏe.”** Sai: phải kiểm tra TCP/TLS/API và backend health.

**“VPC endpoint nào cũng tạo theo cùng một cách.”** Sai: interface, gateway, reverse và GWLBe có cơ chế và phạm vi sản phẩm khác nhau.

**“PrivateLink chỉ hoạt động cùng region.”** Không còn chính xác cho mọi trường hợp từ khi Alibaba Cloud triển khai khả năng cross-region năm 2026; phạm vi hỗ trợ cần kiểm tra theo sản phẩm, region và điều kiện tài khoản.

**“PrivateLink không có phí truyền dữ liệu.”** Sai: có thể phát sinh phí endpoint instance và data transfer, cùng chi phí liên vùng hoặc dịch vụ liên quan.

**“Endpoint nhiều zone thì ứng dụng chắc chắn HA.”** Sai: còn backend, LB, DNS cache, database và các dependency khác.

## 12. Bài tập thiết kế tổng hợp

### 12.1. Đề bài

Bạn là kỹ sư cloud phụ trách nền tảng học tập trên Alibaba Cloud:

- Backend Spring Boot **lesson-api** chạy trong VPC của nhóm nền tảng, không mở public listener phục vụ các ứng dụng nội bộ.
- Hai nhóm khác nhau sử dụng ứng dụng trong VPC của họ, một nhóm thuộc **tài khoản Alibaba Cloud khác**.
- Các ứng dụng cần gọi HTTPS GET /api/v1/lessons/{id}.
- Nhóm audit yêu cầu ghi nhận ai được cấp kết nối, log truy cập và khả năng chặn một consumer mà không ảnh hưởng người khác.
- Mục tiêu vận hành là giảm gián đoạn khi một availability zone bị lỗi và theo dõi chi phí mạng.

### 12.2. Kiến trúc đề xuất

| Yêu cầu | Thành phần/cách xử lý |
| --- | --- |
| Chỉ công bố lesson-api | Endpoint service liên kết LB của lesson-api |
| Mỗi consumer có điểm truy cập riêng | Tạo một interface endpoint trong mỗi VPC consumer |
| Quản lý kết nối khác tài khoản | Service whitelist theo account UID và cơ chế duyệt kết nối |
| Giới hạn nguồn gọi | Endpoint security group và ACL có phạm vi tối thiểu |
| Không cấp quyền dữ liệu chỉ vì có mạng | Xác thực token/mTLS nếu phù hợp và phân quyền theo học viên/tenant |
| Bảo vệ tính sẵn sàng | Backend, LB và endpoint triển khai nhiều zone theo khả năng |
| Theo dõi truy cập và chi phí | CloudMonitor, application log/audit, nhãn tài nguyên và báo cáo phí |
| Thu hồi một consumer | Ngắt endpoint connection/quyền được cấp, kiểm soát SG và credential ứng dụng liên quan |

### 12.3. Yêu cầu thực hiện

1. Vẽ sơ đồ producer/consumer, endpoint service, endpoint ENI, LB và backend.
2. Ghi lại các giả định về region, zone, loại LB, cổng, TLS, DNS và các principal được cấp phép.
3. Lập bảng security group: nguồn nào được vào TCP 443 của endpoint?
4. Mô tả từng bước cấp kết nối và từng bước **thu hồi** một consumer.
5. Đề xuất ít nhất bốn kiểm thử: API hợp lệ, nguồn mạng không được phép, quyền ứng dụng bị từ chối, lỗi một zone.
6. Nêu cách theo dõi dữ liệu truyền qua endpoint, trạng thái connection và lỗi backend.
7. So sánh vì sao PrivateLink phù hợp hơn hoặc kém phù hợp hơn VPC peering trong yêu cầu này.

**Gợi ý giải:** Vì chỉ cần công bố một API, dùng endpoint service giới hạn ở lesson-api sẽ tránh cấp quyền kết nối cả mạng của provider. Consumer có endpoint và security group riêng; provider kiểm soát whitelist và phê duyệt. Khi thu hồi, ngắt kết nối/thu hồi quyền mạng, đồng thời vô hiệu hóa credential của consumer ở tầng API nếu cần. Kiểm thử cần chứng minh lớp mạng và lớp ứng dụng đều áp dụng đúng.

## 13. Checklist và câu hỏi tự đánh giá

### 13.1. Checklist đưa PrivateLink vào vận hành

- [ ] Đã xác định use case và chọn đúng loại endpoint (interface, gateway, GWLBe hoặc reverse).
- [ ] Đã kiểm tra region/zone, dịch vụ hỗ trợ, quota, giới hạn cross-region.
- [ ] Backend của provider có LB/listener/health check phù hợp với loại endpoint service.
- [ ] Service whitelist chỉ chứa consumer thực sự được phép, có cơ chế duyệt khi cần.
- [ ] Endpoint consumer dùng vSwitch, IP ENI và security group đã kiểm chứng.
- [ ] DNS, FQDN, TLS certificate, SNI và Host header thống nhất.
- [ ] Đã kiểm tra nguồn/cổng được phép và nguồn không được phép.
- [ ] RAM/endpoint policy/bucket policy và phân quyền nghiệp vụ được xem xét theo đúng sản phẩm.
- [ ] Thiết kế HA xét cả consumer endpoint, PrivateLink, provider LB và backend.
- [ ] CloudMonitor/log/audit/cảnh báo và người phụ trách sự cố đã được cấu hình.
- [ ] Dự toán chi phí instance theo zone, dữ liệu song hướng, cross-region và các dịch vụ phụ trợ.
- [ ] Có runbook thu hồi consumer, đổi DNS, rollback cấu hình và gỡ endpoint khi hết nhu cầu.

### 13.2. Câu hỏi ôn tập

1. Phân biệt **endpoint service** và **interface endpoint**: ai tạo và chức năng từng loại?
2. Vì sao PrivateLink có thể chia sẻ một API mà không cần định tuyến toàn bộ hai VPC?
3. Trong kiến trúc khác tài khoản, provider dùng service whitelist và connection acceptance để làm gì?
4. Tại sao interface endpoint vẫn cần security group và ứng dụng backend vẫn cần authentication?
5. Endpoint domain name và zonal domain name khác nhau ở lựa chọn khả dụng ra sao?
6. Vì sao VPC consumer có thể phân giải DNS endpoint nhưng không kết nối được từ on-premises?
7. OSS gateway endpoint và OSS interface endpoint qua PrivateLink khác nhau ở điểm nào?
8. Custom endpoint policy có áp dụng cho mọi dịch vụ do đối tác tự tạo không?
9. PrivateLink có luôn bị giới hạn trong một region không? Cần kiểm tra điều kiện gì?
10. Khi API trả lỗi 503, cần kiểm tra những tầng nào trước khi sửa security group?
11. Chi phí PrivateLink phụ thuộc vào những thành phần nào?
12. Vì sao một endpoint được triển khai hai zone chưa bảo đảm toàn bộ hệ thống chịu lỗi một zone?

**Gợi ý trả lời:** (1) Provider tạo endpoint service; consumer tạo interface endpoint có ENI/IP riêng. (2) Lưu lượng hướng tới điểm vào của một dịch vụ được công bố; không cần mở tuyến mạng tổng quát. (3) Kiểm soát tài khoản được phép yêu cầu và kết nối được chấp thuận. (4) Đường riêng không thay chính sách mạng hoặc quyền nghiệp vụ. (5) Domain chung phù hợp cơ chế chọn zone và failover; tên theo zone nhắm vào zone cụ thể. (6) Thiếu route/DNS forwarding hoặc security group. (7) Gateway endpoint là cơ chế gateway/prefix của OSS và không dựa trên PrivateLink; interface endpoint tạo ENI và có mô hình phí/lọc khác. (8) Không; custom policy có giới hạn dịch vụ được hỗ trợ. (9) Không, nhưng phải kiểm tra cặp region, khả năng endpoint service và loại dịch vụ. (10) Trạng thái connection, DNS, LB listener, backend health và log ứng dụng. (11) Zone x giờ, GB truyền hai chiều, liên vùng và thành phần phụ trợ. (12) LB, ứng dụng, cơ sở dữ liệu hoặc DNS có thể vẫn là điểm lỗi chung.

## 14. Tài liệu tham khảo chính thức

Các khả năng PrivateLink thay đổi theo thời gian; trước khi thiết kế production, hãy kiểm tra tài liệu và danh sách hỗ trợ mới nhất của Alibaba Cloud:

- [What is PrivateLink?](https://www.alibabacloud.com/help/en/privatelink/what-is-a-private-network-connection) — trường hợp sử dụng, chia sẻ dịch vụ giữa VPC/tài khoản và khả năng cross-region.
- [How it works](https://www.alibabacloud.com/help/en/privatelink/working-principle) — interface endpoint, endpoint service, ENI, DNS, trạng thái và high availability.
- [Share your service](https://www.alibabacloud.com/help/en/privatelink/share-your-service/) — quy trình cấu hình phía provider và consumer, whitelist và kết nối.
- [Access Alibaba Cloud services](https://www.alibabacloud.com/help/en/privatelink/create-and-manage-endpoints/) — interface endpoint tới dịch vụ Alibaba Cloud, security group, endpoint policy, DNS.
- [Endpoint policies](https://www.alibabacloud.com/help/en/privatelink/security-and-compliance/endpoint-policy) — phạm vi hỗ trợ policy cho endpoint.
- [Alibaba Cloud services that integrate with PrivateLink](https://www.alibabacloud.com/help/en/privatelink/aliyun-services-that-integrate-with-privatelink) — danh mục dịch vụ khả dụng và các điều kiện riêng.
- [VPC private access to Alibaba Cloud services](https://www.alibabacloud.com/help/en/vpc/vpc-connection-to-cloud-service) — so sánh gateway endpoint và PrivateLink.
- [PrivateLink billing](https://www.alibabacloud.com/help/en/privatelink/private-link-billing-description) — các thành phần tính phí.

Nắm vững **VPC endpoint và PrivateLink** giúp thiết kế các luồng dịch vụ riêng tư, giới hạn đúng bề mặt truy cập, bảo vệ API Spring Boot, kết nối OSS và dịch vụ cloud phù hợp, đồng thời duy trì khả năng quan sát, khả dụng và kiểm soát chi phí trong hệ thống Alibaba Cloud.

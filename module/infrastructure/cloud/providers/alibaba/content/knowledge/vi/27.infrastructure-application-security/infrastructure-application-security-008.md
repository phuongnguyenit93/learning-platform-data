# Thiết kế defense in depth cho đường truy cập ứng dụng trên Alibaba Cloud

## 1. Mục tiêu và bối cảnh

Trong mô-đun **CLOUD_PROVIDERS_ALIBABA**, người học xây dựng và vận hành ứng dụng trên Alibaba Cloud, từ tài khoản, phân quyền, VPC, ECS, OSS, RDS đến container, serverless và tích hợp sự kiện. Chương **Bảo vệ hạ tầng và ứng dụng** đặt trọng tâm vào việc giảm bề mặt tấn công và giới hạn thiệt hại nếu một hàng rào bảo vệ bị vượt qua. Bài **Thiết kế defense in depth cho đường truy cập ứng dụng** hướng dẫn một cách thiết kế tổng thể từ Internet đến nghiệp vụ và dữ liệu.

Sau bài học, người học có thể:

1. Vẽ luồng truy cập ứng dụng và xác định **ranh giới tin cậy** tại từng điểm đi qua.
2. Phân biệt chức năng Anti-DDoS, Web Application Firewall (WAF), Application Load Balancer (ALB), Cloud Firewall, VPC, security group, RAM và kiểm soát bên trong ứng dụng.
3. Chọn mô hình kết nối WAF 3.0 phù hợp: tích hợp **cloud-native với ALB** hoặc định tuyến qua **CNAME**.
4. Bảo vệ cả truy cập từ Internet vào ứng dụng (**ingress**) lẫn kết nối ứng dụng đi ra ngoài (**egress**), luồng đông–tây giữa các dịch vụ và truy cập tới dữ liệu.
5. Thiết kế kiểm soát xác thực, phân quyền, TLS, quản lý bí mật, logging, cảnh báo và cơ chế phản ứng.
6. Viết bảng quy tắc truy cập tối thiểu, kiểm thử hành vi an toàn và giải thích các giới hạn còn lại.

**Bối cảnh xuyên suốt:** cửa hàng trực tuyến có website và API `api.shop.example`, ứng dụng Java Spring Boot chạy trên ECS hoặc ACK, RDS MySQL lưu đơn hàng, OSS lưu tệp, hệ thống gửi sự kiện và tích hợp dịch vụ thanh toán. Người dùng truy cập từ Internet, đối tác có API riêng, quản trị viên cần một kênh vận hành độc lập. Tài liệu tập trung vào luồng HTTP(S) công khai; các nhánh API Gateway, private service và ACK sẽ được chỉ ra khi có khác biệt.

## 2. Defense in depth là gì?

**Defense in depth** (phòng thủ nhiều lớp) nghĩa là thiết kế nhiều biện pháp độc lập nhưng bổ trợ nhau để một lỗi, một cấu hình sai hoặc một lớp bảo vệ bị vượt qua **không tự động dẫn đến xâm nhập toàn hệ thống**. Các lớp cần có mục đích rõ ràng:

- **Ngăn chặn:** từ chối truy cập không hợp lệ tại Internet edge, mạng và ứng dụng.
- **Phát hiện:** ghi nhận sự kiện đáng ngờ, thay đổi cấu hình, xâm nhập và hành vi bất thường.
- **Giới hạn tác động:** tách subnet/tài khoản/quyền truy cập, giới hạn thông tin và đường kết nối mà một thành phần bị chiếm có thể sử dụng.
- **Khôi phục:** phát hiện nhanh, cô lập, xoay vòng credentials, khôi phục dịch vụ và dữ liệu, kiểm tra lại các lớp bảo vệ.

Không lấy số sản phẩm bảo mật đã mua làm thước đo. Nếu mọi lớp cùng dựa trên một giả định sai (ví dụ: *bất kỳ request nào có header X-Forwarded-For đều là request từ WAF*) thì hệ thống vẫn có thể thất thủ.

### 2.1. Những ranh giới tin cậy chính

| Ranh giới | Tài sản cần bảo vệ | Giả định an toàn cần chứng minh |
| --- | --- | --- |
| Internet → điểm công khai | DNS, TLS, tính sẵn sàng của endpoint | Có cơ chế chống tấn công lưu lượng, endpoint chỉ nhận giao thức/port cần thiết |
| Điểm công khai → edge/L7 | Request HTTP, hostname, URL, body | WAF kiểm tra đúng lưu lượng cần bảo vệ, có chính sách chống bypass |
| Edge → ALB / backend | Danh tính nguồn, TLS, forwarded headers | Chỉ tầng đã kiểm soát mới được đưa request tới backend |
| ALB → ECS/pod | Cổng dịch vụ và mạng nội bộ | Backend chỉ mở cổng cần thiết tới nguồn đáng tin cậy |
| API → business logic | Danh tính người gọi, quyền đối tượng | Từng action và đối tượng được xác thực/phân quyền trong ứng dụng |
| App → RDS/OSS/API khác | Tài khoản máy, kết nối và dữ liệu | Workload dùng quyền tối thiểu và đích mạng đúng |
| Vận hành → tài nguyên | Console, SSH, Kubernetes API, secrets | Truy cập quản trị có xác thực mạnh, phân quyền, nhật ký và thu hồi được |

**Câu hỏi cốt lõi ở mỗi ranh giới:** Ai được phép đi qua? Đi bằng giao thức nào? Quy tắc cưỡng chế ở đâu? Chứng cứ nào cho thấy quy tắc đang hoạt động? Lỡ một lớp bị bỏ qua thì lớp tiếp theo có hạn chế được tác động không?

## 3. Mô hình đe dọa cho một đường truy cập

Trước khi chọn dịch vụ Alibaba Cloud, liệt kê tài sản và đường đi của kẻ tấn công. Một bảng đe dọa tối thiểu:

| Kịch bản | Mục tiêu của kẻ tấn công | Lớp giảm thiểu chính | Giới hạn cần hiểu |
| --- | --- | --- | --- |
| DDoS lưu lượng lớn (SYN/UDP flood) | Làm nghẽn kết nối hoặc cạn băng thông | Khả năng Anti-DDoS phù hợp mức rủi ro và gói dịch vụ | WAF HTTP không thay được bảo vệ lưu lượng L3/L4 |
| HTTP flood hoặc bot abuse | Làm cạn tài nguyên ứng dụng, scrape dữ liệu | WAF bot/rate-limit, cơ chế application quota | Rate-limit theo IP có thể ảnh hưởng người dùng sau NAT |
| SQL injection / XSS / path traversal | Khai thác đầu vào không tin cậy | WAF rules + validation/encoding/parameterized query | WAF có false negative và false positive |
| Gọi thẳng vào origin | Bỏ qua WAF, truy cập backend | Đóng đường trực tiếp, security group/allowlist đúng mô hình | Chặn sai nguồn health check có thể gây outage |
| IDOR / broken object authorization | Đọc đơn hàng của người khác | Kiểm tra quyền trên **từng đối tượng** trong business logic | JWT hợp lệ không đồng nghĩa được xem mọi đơn |
| SSRF từ endpoint fetch URL | Truy cập metadata, hệ thống nội bộ | Kiểm tra URL/đích, kiểm soát egress, ECS IMDS hardening | WAF không bảo đảm phát hiện mọi SSRF |
| Lộ secret / token / quyền RAM quá rộng | Truy cập API cloud và dữ liệu | RAM least privilege, Secrets Manager/KMS, rotation, audit | Private subnet không ngăn API call bằng key bị đánh cắp |
| Pod/ECS bị xâm nhập | Di chuyển ngang, truy cập RDS hoặc OSS | SG, NetworkPolicy, phân đoạn VPC, quyền workload tối thiểu | Network isolation không sửa lỗi trong cùng pod |
| Thay đổi rule hoặc cấu hình ngoài quy trình | Mở cổng, tắt WAF, bật endpoint công khai | IaC, Cloud Config, audit action, change review | Audit cần được theo dõi và có người chịu trách nhiệm |

Phân loại theo *khả năng xảy ra × tác động*, đặt ưu tiên cao cho public API xử lý dữ liệu nhạy cảm hoặc giao dịch. Kẻ tấn công có thể đi qua đường bình thường nhưng gửi hành vi nghiệp vụ bất hợp lệ; vì vậy bảo mật của ứng dụng luôn là một lớp bắt buộc.

## 4. Sơ đồ tham chiếu: đường người dùng đến dữ liệu

### 4.1. Mô hình ALB public và WAF 3.0 cloud-native

```mermaid
flowchart TB
  Client["Khách hàng / mobile app"] --> DNS["DNS: api.shop.example"]
  DNS --> Edge["Internet-facing ALB (HTTPS 443)"]
  Edge <-->|"SDK kiểm tra request"| WAF["WAF 3.0 cloud-native"]
  DDoS["Anti-DDoS theo mức cần thiết"] -.-> Edge
  Edge --> API["Spring Boot API trên ECS/ACK<br/>private vSwitch / private IP"]
  API --> RDS[("RDS MySQL<br/>private endpoint")]
  API --> OSS["OSS private bucket<br/>RAM role / endpoint phù hợp"]
  API --> Third["Dịch vụ ngoài / payment API"]
  FW["SG / Network ACL / Cloud Firewall / egress policy"] -. cưỡng chế .-> API
  RAM["RAM + Secrets Manager / KMS"] -. danh tính và secrets .-> API
  O["WAF/ALB access logs, Cloud Firewall logs,<br/>SLS, CloudMonitor/ARMS, ActionTrail"] -. quan sát .-> Edge
  O -. quan sát .-> API
```

**Cần phân biệt:** trong mô hình **WAF 3.0 cloud-native tích hợp ALB**, WAF dùng SDK tích hợp trong ALB để kiểm tra request trước khi ALB chuyển tiếp đến backend. **WAF không phải một gateway HTTP bổ sung nằm trước ALB trên tuyến chuyển tiếp**. Vẽ WAF thành một proxy nhận request trước ALB trong mô hình này sẽ dẫn đến quyết định sai về DNS, certificate hoặc giới hạn truy cập. Tài liệu Alibaba Cloud cập nhật tháng 10/2026 mô tả cơ chế SDK và cảnh báo phiên bản ALB/region có điều kiện áp dụng; xem [Enable WAF protection for an ALB instance](https://www.alibabacloud.com/help/en/waf/web-application-firewall-3-0/access-overview).

Mục tiêu lưu lượng:

```text
Internet: 443/TCP -> ALB public listener
ALB:             -> order-service private-IP:8080 (theo server group)
order-service:   -> RDS private endpoint:3306
order-service:   -> inventory-service private endpoint
order-service:   -> thanh toán bên ngoài theo whitelist đích/port
Cổng SSH, DB, actuator admin: không công khai
```

Thiết kế có thể chạy trên ECS riêng, ECS trong Auto Scaling hoặc ACK dùng ALB Ingress; backend được gắn private IP. *Subnet riêng* không tự đồng nghĩa với không có egress hoặc đã an toàn: phải kiểm tra bảng định tuyến, EIP, SNAT, security group, ACL và endpoint thực tế.

### 4.2. Mô hình WAF CNAME làm điểm vào

Khi không thể dùng cloud-native integration (chẳng hạn asset/region không đáp ứng điều kiện), WAF 3.0 có phương thức **CNAME record**:

```mermaid
flowchart LR
  C[Khách hàng] --> DNS["DNS api.shop.example<br/>CNAME đến WAF"]
  DNS --> WAF["WAF 3.0 proxy"]
  WAF --> Origin["Origin: ALB / web server<br/>public reachability theo tài liệu"]
  Origin --> App["Ứng dụng private"]
  App --> DB[("RDS private")]
```

Ở chế độ CNAME, WAF **nhận và chuyển tiếp** request hợp lệ đến origin. Tài liệu chính thức hướng dẫn cho phép các **WAF back-to-origin CIDR** trên security group/firewall của origin và khuyến nghị origin chỉ nhận traffic từ dải này. Danh sách IP có thể thay đổi, nên phải đồng bộ theo hướng dẫn console, không hard-code dải mẫu cố định. Nếu origin vẫn nhận traffic trực tiếp từ mọi IP Internet, DNS trỏ qua WAF không đủ chống bypass.

**Hai mô hình không hoán đổi cấu hình.** Cloud-native ALB không yêu cầu đổi DNS sang CNAME WAF. CNAME mode cần DNS trỏ tới WAF và một đường back-to-origin hợp lệ. Không cấu hình cả hai mode cho cùng domain/ALB thiếu quy trình chuyển đổi vì có thể gây xung đột định tuyến và mất bảo vệ.

Nguồn: [WAF 3.0 connection methods](https://www.alibabacloud.com/help/en/waf/web-application-firewall-3-0/access-management), [Add a domain to WAF via CNAME](https://www.alibabacloud.com/help/en/waf/web-application-firewall-3-0/add-a-domain-name-to-waf-in-cname-record-mode).

### 4.3. Khi nào đưa CDN / ESA / API Gateway vào tuyến?

- **CDN hoặc ESA** có thể làm điểm truy cập biên để cache, tăng tốc và bổ sung khả năng bảo vệ phù hợp gói dịch vụ. Khi một proxy L7 nằm trước WAF, phải cấu hình nguồn client IP thực theo chain of trust và kiểm tra WAF nhận đúng IP. Không giả định thứ tự CDN → WAF → ALB cho mọi chế độ tích hợp.
- **API Gateway / APIG** phù hợp công bố API với yêu cầu xác thực/quota/route và quản lý vòng đời API; không dùng quota tại gateway để thay thế kiểm tra quyền người dùng và từng đối tượng ở ứng dụng.
- **ALB** phù hợp cân bằng tải HTTP(S), host/path routing, TLS và health check; **NLB** phù hợp TCP/UDP/TCPSSL. Chọn đúng lớp giao thức trước khi suy ra sản phẩm WAF bảo vệ được tất cả traffic.
- **PrivateLink / VPC private endpoint** phù hợp đường kết nối riêng đến dịch vụ được hỗ trợ, giảm nhu cầu mở public ingress cho các dịch vụ chỉ sử dụng nội bộ.

**Nguyên tắc thiết kế:** vẽ tuyến truy cập thực tế trước, rồi đánh dấu kiểm soát. Một sản phẩm nằm trong tài khoản chưa có nghĩa request đang đi qua hoặc được bảo vệ bởi sản phẩm đó.

## 5. Lớp 1 – Tính sẵn sàng ở Internet edge

### 5.1. Anti-DDoS và quản lý điểm công khai

Alibaba Cloud có các lựa chọn bảo vệ DDoS tùy sản phẩm và cấp dịch vụ (ví dụ khả năng cơ bản hoặc các gói Anti-DDoS nâng cao). Cần phân biệt:

- **Volumetric/network DDoS:** bão lưu lượng, SYN/UDP flood, gây nghẽn băng thông và mạng.
- **Application-layer flood:** hàng loạt request HTTP hợp lệ về mặt cú pháp nhưng tốn CPU/DB; cần giới hạn theo URL, hành vi, account và chi phí xử lý nghiệp vụ.
- **Giới hạn ở ứng dụng:** WAF và Anti-DDoS giảm tải tấn công, nhưng queue, circuit breaker, autoscaling có kiểm soát và caching mới giúp hạn chế sập dây chuyền ở lớp nghiệp vụ.

Khi lập kế hoạch, ghi rõ baseline QPS/băng thông, ngưỡng gián đoạn chấp nhận được (RTO/RPO liên quan khả năng phục hồi), điểm nhận cảnh báo và quy trình chuyển hướng/khắc phục. Không khẳng định mọi gói Anti-DDoS bảo vệ mọi kiểu HTTP flood với khả năng giống nhau.

### 5.2. Giảm bề mặt tấn công

Chỉ công khai các endpoint cần truy cập. Không xuất bản SSH `22`, MySQL `3306`, Redis `6379`, Spring Boot Actuator quản trị, Kubernetes API hay bảng quản trị nội bộ để “tiện kiểm tra”.

Tách giao diện quản trị qua VPN, Bastionhost hoặc kênh xác thực mạnh phù hợp; tránh dùng chỉ mỗi giới hạn IP nếu ứng dụng có dữ liệu nhạy cảm. Với ALB, rà soát danh sách listeners, domain và public endpoints; với ECS/ACK, rà soát EIP và các Service type `LoadBalancer` khác ngoài tuyến chủ đạo.

## 6. Lớp 2 – TLS và bảo vệ HTTP ở WAF/ALB

### 6.1. TLS là hàng rào vận chuyển

Ở public listener:

1. Dùng HTTPS 443, certificate hợp lệ cho domain; quản lý chứng chỉ trong Certificate Management Service và theo dõi hạn dùng.
2. Chọn TLS security policy ưu tiên TLS 1.2/1.3 và cipher suite mạnh theo yêu cầu tương thích.
3. Chuyển hướng HTTP 80 sang HTTPS nếu cần phục vụ redirect; không để API chấp nhận downgrade.
4. Đánh giá mTLS đối với API đối tác hoặc kênh nhạy cảm, nếu phiên bản ALB/listener và client hỗ trợ.
5. Quyết định rõ có dùng HTTPS từ ALB đến backend hay không; nếu bật, kiểm tra cơ chế xác thực chứng chỉ/định danh backend của cấu hình thực tế. **TLS client→ALB không tự động mã hóa ALB→backend**.

ALB hỗ trợ TLS security policies và mTLS trên những edition/listener đủ điều kiện; tham khảo [TLS security policy](https://www.alibabacloud.com/help/en/slb/application-load-balancer/tls-security-policies) và [Manage certificates](https://www.alibabacloud.com/help/en/slb/application-load-balancer/manage-certificates).

### 6.2. WAF 3.0 và các nhóm quy tắc

Với website/API HTTP(S), thiết lập theo thứ tự kiểm soát:

| Quy tắc / tín hiệu | Mục đích | Điều cần hiệu chỉnh |
| --- | --- | --- |
| Core protection (SQLi, XSS, request khai thác phổ biến) | Chặn payload nguy hiểm | Theo dõi false positive trên API hợp lệ |
| HTTP flood protection / rate limiting | Giới hạn request quá mức | Đặt rule theo endpoint, method, user/IP hợp lý |
| Bot management | Hạn chế scraping/abuse tự động | Không chặn các client API hợp lệ theo mặc định |
| IP/geolocation access policy | Hạn chế phạm vi công khai | Người dùng di động, VPN và vùng khách hàng |
| Custom rules cho `/admin/*`, `/login`, `/checkout` | Bảo vệ endpoint nhạy cảm | Health checks và webhook bên thứ ba |
| Log/attack analytics | Phân tích hành vi, điều chỉnh rule | Tránh ghi token, PII không cần thiết |

**Ví dụ:** endpoint `POST /orders` có lưu lượng thật trung bình 50 RPS, nhưng 500 RPS từ một nhóm client không rõ nguồn. Bước đầu chọn rate-limit theo hành vi kết hợp danh tính đã xác minh, path và window, bật chế độ giám sát/đếm nếu sản phẩm hỗ trợ, rồi chuyển sang block khi đã đánh giá false positive. Cố định “100 request/IP/phút” mà không nhìn người dùng chung NAT có thể chặn nhầm khách hàng hợp lệ.

WAF là hàng rào L7 bổ sung, không thay được prepared statement, CSP/output encoding, kiểm tra CSRF đúng ngữ cảnh, xác thực, phân quyền và cập nhật thư viện.

### 6.3. Tránh bypass WAF

**Với cloud-native ALB:** xác nhận ALB đã được thêm vào WAF và hiển thị trạng thái bảo vệ, edition phù hợp, đúng region/account. Vì WAF được tích hợp với ALB, request đến listener ALB được kiểm tra trong mô hình này. Tuy nhiên, cần chắc chắn **không tồn tại một public ECS, NLB, Ingress hoặc domain phụ** đi trực tiếp đến cùng ứng dụng mà không qua đường kiểm soát đó.

**Với CNAME:** dùng WAF CNAME cho domain; origin phải chỉ chấp nhận đúng WAF back-to-origin IPs/đường kết nối được cho phép. Theo dõi cập nhật danh sách IP, bảo đảm health check và đường quản trị có cơ chế riêng phù hợp. Đổi DNS nhưng giữ origin public mở cho `0.0.0.0/0` sẽ tạo đường bỏ qua WAF.

**Trong mọi mô hình:** không tin tưởng client header `X-Forwarded-For` vô điều kiện. Kẻ tấn công có thể tự gửi header. Chỉ sử dụng chuỗi proxy được quản lý và đặt cấu hình trusted proxies/real-IP tại lớp nhận kết nối; ứng dụng phải hiểu chính xác proxy nào có quyền ghi đè giá trị. ALB có cấu hình riêng cho `X-Forwarded-Proto`; tài liệu yêu cầu bật thủ công trong các kịch bản cần backend xác định HTTPS gốc. Nếu cấu hình sai dễ có vòng lặp redirect hoặc đánh giá sai scheme.

## 7. Lớp 3 – Phân đoạn mạng và đường vào private backend

### 7.1. VPC, vSwitch, security group, Network ACL

Thiết kế tối thiểu cho hai Availability Zones:

```text
VPC shop-prod (CIDR minh họa: 10.20.0.0/16)
  public edge: internet-facing ALB, 2 zones
  private-app-a: 10.20.10.0/24  [ECS/pods]
  private-app-b: 10.20.11.0/24  [ECS/pods]
  private-db-a:  10.20.20.0/24  [RDS access]
  private-db-b:  10.20.21.0/24  [DB topology tùy dịch vụ]

Internet -> 443 ALB -> app:8080 -> RDS:3306
                    \-> inventory private service
```

CIDR, subnet, cấu hình zone ở đây là **minh họa để thiết kế**, không phải hướng dẫn tự động tạo cấu trúc RDS. RDS là dịch vụ managed; vị trí mạng và khả năng triển khai multi-zone phụ thuộc edition/configuration.

- **Security group (SG):** điều khiển traffic đến/đi của ECS/ENI; chỉ mở backend port từ nguồn ALB hoặc thành phần hợp lệ theo khả năng quy tắc/kiểu resource. Không mở toàn bộ VPC nếu chỉ một service cần truy cập.
- **Network ACL (NACL):** lớp kiểm soát tại vSwitch/subnet; là stateless nên phải xét chiều trả về và ephemeral ports. Dùng để tăng phân đoạn khi nhu cầu rõ ràng, tránh tạo hàng loạt rule khó duy trì.
- **Cloud Firewall:** cung cấp khả năng phân tích/kiểm soát tập trung tại biên Internet/VPC/NAT cho các tuyến có dữ liệu đi qua tương ứng. Không mặc nhiên thấy mọi lưu lượng nội bộ cùng subnet hoặc mọi packet vì đã mua Cloud Firewall.
- **ACK NetworkPolicy:** phân đoạn lưu lượng pod nếu CNI/cluster hỗ trợ và đã bật enforcement; SG ở ENI/instance không thay được mọi yêu cầu giữa các pod.

### 7.2. Ma trận truy cập tối thiểu

| Nguồn | Đích | Port / protocol | Quyết định |
| --- | --- | --- | --- |
| Internet | Public ALB | TCP 443 | **Allow** qua listener và bảo vệ WAF |
| Internet | ECS/pod app private IP | TCP 8080 | **Deny** (không có public route) |
| Internet | RDS/Redis/SSH | 3306/6379/22 | **Deny** |
| ALB backend traffic | API service | TCP 8080 hoặc HTTPS backend port | **Allow** theo nguồn thực tế được ALB sử dụng |
| API service | Inventory private service | Port API nội bộ | **Allow** có xác thực service-to-service |
| API service | RDS MySQL | TCP 3306 | **Allow** theo tài nguyên và account DB giới hạn |
| API service | Payment provider | TCP 443 | **Allow** theo egress policy được cập nhật |
| API service | Internet còn lại | Tất cả | **Deny** theo chính sách, với ngoại lệ bắt buộc đã liệt kê |
| Bastion/VPN admin | Kênh quản trị | Chỉ port quản trị | **Allow** cho principal được cấp quyền |

Đây là **ma trận logic**; khi triển khai cần tách thành SG, NACL, Cloud Firewall, route, NetworkPolicy và database whitelist dựa trên nơi mỗi sản phẩm có thể cưỡng chế. Với ALB, nguồn IP thực tế của backend traffic và cơ chế liên kết security group phụ thuộc kiểu ALB và kiến trúc; hãy dùng cấu hình theo tài liệu, kiểm thử health checks và request hợp lệ. Không sao chép một IP không được xác minh vào SG production.

### 7.3. Vượt qua lớp mạng không đồng nghĩa được phép thực hiện nghiệp vụ

Giả sử attacker chiếm được một pod trong vSwitch ứng dụng. SG có thể vẫn cho pod gọi `inventory-service` hoặc RDS nếu thiết kế quá rộng. Vì vậy cần:

- Dùng service identity hoặc token ngắn hạn có phạm vi, xác thực giữa các dịch vụ (mTLS nơi thích hợp).
- Cấp user DB theo nghiệp vụ (ví dụ user đặt hàng không có quyền `DROP TABLE`).
- Giới hạn namespace/pod/workload và tài nguyên qua policy; giảm quyền hệ điều hành/container.
- Phân tách dữ liệu/tài nguyên nhạy cảm sang mạng/quyền riêng nếu mức rủi ro yêu cầu.

## 8. Lớp 4 – Xác thực, phân quyền và an toàn nghiệp vụ

### 8.1. Authentication và authorization là hai bước khác nhau

**Authentication (AuthN):** ai đang gọi? Ví dụ token OAuth2/OIDC hợp lệ về chữ ký, issuer, audience, expiry.  
**Authorization (AuthZ):** người đó có quyền gọi action này **với đối tượng này** không?

Một JWT hợp lệ của `user-A` không được phép đọc `/orders/123` nếu đơn hàng 123 thuộc `user-B`. WAF không thể tự suy ra ownership của đơn hàng trong DB.

Quy tắc ứng dụng gợi ý:

1. Ưu tiên identity provider đáng tin cậy; xác thực token ở API gateway (nếu dùng) và vẫn kiểm tra tại service khi trust boundary đòi hỏi.
2. Kiểm tra scope/role và quyền đối tượng (tenant ID/owner ID) ở service thực hiện nghiệp vụ.
3. Mặc định từ chối với endpoint chưa gắn chính sách; không dùng frontend ẩn nút làm cơ chế bảo mật.
4. Giới hạn tốc độ theo principal, tenant, API key và endpoint sau xác thực; áp quota hợp đồng ở gateway nếu cần.
5. Chống replay cho nghiệp vụ nhạy cảm bằng nonce/idempotency key, TTL hoặc trạng thái giao dịch phù hợp.
6. Dùng parameterized query, validation và output encoding trong code; WAF không xử lý thay những lỗi logic này.

### 8.2. Ví dụ Spring Boot Resource Server

Phần cấu hình sau minh họa một lớp phòng thủ **bên trong ứng dụng**. Nó giả định đã thêm dependency Spring Security OAuth2 Resource Server, identity provider thật và cấu hình kiểm tra đúng issuer/audience. Giá trị domain bên dưới chỉ là placeholder:

```yaml
# application.yml
spring:
  security:
    oauth2:
      resourceserver:
        jwt:
          issuer-uri: https://identity.example.org/realms/shop
```

```java
package com.example.shop.security;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
@EnableMethodSecurity
class ApiSecurityConfig {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
        http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/public/info").permitAll()
                .anyRequest().authenticated()
            )
            .oauth2ResourceServer(oauth -> oauth.jwt());
        return http.build();
    }
}
```

Ở controller/service, kiểm tra scope rồi tiếp tục kiểm tra chủ sở hữu trong domain:

```java
@PreAuthorize("hasAuthority('SCOPE_orders.read')")
public OrderDto getOrder(String orderId, String principalId) {
    Order order = orderRepository.findById(orderId)
        .orElseThrow(() -> new NotFoundException("Order not found"));

    if (!order.getOwnerId().equals(principalId)) {
        // Không để lộ chi tiết đơn hàng của người dùng khác.
        throw new AccessDeniedException("Not permitted");
    }
    return OrderDto.from(order);
}
```

Đây là **đoạn code khái niệm** cho method-level authorization; `OrderDto`, `orderRepository`, `NotFoundException`, principal extraction và error mapping chưa được định nghĩa, không phải project đầy đủ có thể compile riêng. Trong ứng dụng thật, **lấy principal từ SecurityContext/token đã xác thực**, không nhận `principalId` từ body/query do client tự khai. Phải kiểm tra **audience**, issuer, expiry và signature theo IdP. Thiết kế CSRF phụ thuộc việc API dùng Bearer token trong Authorization header hay session/cookie; không vô hiệu hóa CSRF máy móc cho mọi web app.

## 9. Lớp 5 – Kết nối đi ra, SSRF và phân quyền cloud

### 9.1. Egress cũng là một biên bảo mật

Một API có chức năng “nhập ảnh từ URL” có thể bị lợi dụng để gọi endpoint nội bộ, metadata service hoặc dịch vụ thanh toán. Đường vào an toàn không chặn được request do **server chủ động gửi ra** sau khi nhận input.

Các kiểm soát thực tế:

- Chỉ cho import từ danh sách host/scheme được chấp nhận; phân giải DNS và kiểm tra IP đích cả sau redirect để ngăn DNS rebinding và SSRF.
- Từ chối link-local, loopback, private, metadata IP khi nghiệp vụ không yêu cầu; kiểm tra cả IPv4/IPv6.
- Dùng Cloud Firewall NAT Firewall, egress gateway, route/ACL/NetworkPolicy phù hợp để kiểm soát đường ra theo kiến trúc. NAT Gateway tự nó chủ yếu cung cấp dịch địa chỉ, không tự thay thế chính sách ngăn truy cập độc hại.
- Không đưa credential/cookie/Authorization header nội bộ sang host do client chỉ định.
- Giới hạn timeout, dung lượng phản hồi, redirects và protocol schemes khi HTTP client gọi ra.

Ví dụ luồng tấn công cần chặn:

```mermaid
sequenceDiagram
  participant U as Attacker
  participant A as /import?url=...
  participant M as ECS Metadata service
  participant P as Alibaba Cloud API
  U->>A: URL trỏ về metadata endpoint
  Note over A: Kiểm tra URL/IP, quyền egress, IMDS hardening
  A--xM: Từ chối request ngoài danh sách cho phép
  Note over M,P: Nếu metadata bị lộ và RAM role quá rộng,<br/>credential có thể bị lạm dụng
```

### 9.2. ECS Instance Metadata Service (IMDS) và RAM

Tài liệu ECS khuyến nghị **Security Hardening Mode**, bắt buộc token khi đọc metadata (IMDSv2), nhằm giảm rủi ro SSRF đánh cắp temporary credentials. Với ECS tạo mới, cấu hình metadata access mode phù hợp; với workload hiện hữu, cần kiểm tra SDK/agent/client có dùng IMDSv2 trước khi bật yêu cầu token trên toàn bộ node. ACK có điều kiện phiên bản cluster/component riêng khi chỉ bật hardened mode.

Dùng RAM roles cấp cho ECS/workload thay vì lưu AccessKey dài hạn trong file. Nhưng role vẫn phải **least privilege**: một role chỉ đọc một nhóm object trong OSS không nên có `oss:*` trên mọi bucket, và service tạo đơn không nên có quyền quản lý IAM/RAM.

Nguồn: [ECS metadata security hardening](https://www.alibabacloud.com/help/en/ecs/user-guide/access-instance-metadata-using-hardened-only-mode), [ACK hardened IMDS](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/security-and-compliance/secure-access-to-ecs-instance-metadata).

### 9.3. Dữ liệu, secret và storage

| Tài sản | Biện pháp tối thiểu |
| --- | --- |
| Secret thanh toán và API key | Secrets Manager, mã hóa bằng KMS khi phù hợp, phân quyền đọc và rotation |
| RDS | Private access, hạn chế IP/account DB, TLS theo yêu cầu, backup/PITR và kiểm tra khôi phục |
| OSS | Bucket private, policy/role giới hạn prefix/action; presigned URL ngắn hạn khi có nhu cầu tải trực tiếp |
| Log và trace | Mask token/password/PII, retention tối thiểu, RBAC truy cập, audit truy vấn |
| Backup | Mã hóa, tách quyền, tránh tài khoản ứng dụng có thể xóa toàn bộ backup |
| Container image | Registry private, scan image, kiểm soát base image và signing khi phù hợp |

**Không ghi secret vào sơ đồ, log, biến truy vấn của URL, user-data ECS hoặc repository.** Nếu ứng dụng đã lộ token, chỉ xóa khỏi Git chưa đủ: cần thu hồi/rotate và kiểm tra nhật ký sử dụng.

## 10. Lớp 6 – Quan sát, kiểm toán và phản ứng

Thiết kế defense in depth phải cho biết *mỗi lớp bị chặn bao nhiêu request, có ảnh hưởng nhầm người dùng thật không và khi bị vượt qua thì phát hiện thế nào*.

| Nguồn tín hiệu | Câu hỏi điều tra | Ví dụ kết hợp |
| --- | --- | --- |
| WAF Security Report / logs | Request nào bị chặn, rule gì, nguồn nào? | Một IP gửi hàng nghìn request tới `/login` |
| ALB access log / health checks | HTTP status, request time, target có healthy không? | 5xx tăng sau thay đổi rule hoặc listener |
| Cloud Firewall / NAT Firewall | Có kết nối bất thường ra ngoài hay không? | ECS gọi host không thuộc danh sách payment provider |
| Security Center / Cloud Config | Có lỗ hổng, cấu hình cloud mở rộng, host bất thường không? | SG bị mở `0.0.0.0/0` trên 3306 |
| ActionTrail | Ai/role nào đã thay cấu hình dịch vụ cloud? | API thay đổi ACL/WAF/SG ngoài maintenance window |
| SLS / Application log | Lỗi xác thực, lỗi phân quyền, hành vi nghiệp vụ? | `403` liên tiếp trên nhiều `orderId` |
| ARMS APM / CloudMonitor | Latency, error rate, saturation, availability? | API `/checkout` chậm dù CPU ổn định |

Xác định nhãn chung an toàn như service, environment, region, deployment version, request ID và trace ID để liên kết dữ liệu. Không dùng full access token, email, số thẻ hoặc order payload trong metric labels/log.

### 10.1. Cảnh báo theo chuỗi phòng thủ

Một bộ cảnh báo mẫu (cần hiệu chỉnh theo baseline):

- **WAF block rate** tăng đột biến, nhất là `/login` hoặc `/checkout`: phân biệt bot và false positive.
- **ALB 4xx/5xx** tăng sau rollout rule/ALB listener: xác định mã lỗi từ WAF, ALB hay application.
- **Ứng dụng báo AuthZ denied** tăng trên cùng principal/tenant: kiểm tra hành vi enumeration/IDOR.
- **Cloud Firewall egress deny** tăng: có thay đổi dependency hợp lệ hay cố gắng exfiltration?
- **ActionTrail** ghi thay đổi rule SG mở Internet hoặc tắt WAF: kích hoạt quy trình review ngay.
- **DB access anomaly** từ workload không được mong đợi: kiểm tra role/account và phân đoạn.

Không đánh giá an toàn chỉ bằng “có nhiều request bị WAF block”. Một request bypass nhưng lộ toàn bộ dữ liệu có tác động nghiêm trọng hơn hàng triệu request bị từ chối.

### 10.2. Mẫu runbook khi phát hiện bypass

1. Xác định đường vào thật: domain, public IP, ALB/CLB/NLB, ECS EIP, Service type `LoadBalancer`, port.
2. So sánh log WAF với ALB và backend theo cùng khoảng thời gian; nếu backend nhận request nhưng WAF không có dấu vết, cần kiểm tra đường khác hoặc sự khác biệt do log sampling/retention.
3. Khoanh vùng SG, listener, ACL, WAF onboarding và DNS. Lưu bằng chứng cấu hình trước khi chỉnh.
4. Chặn đường trái phép tại điểm thích hợp, bảo toàn đường health check/quản trị.
5. Kiểm tra application logs, cloud audit và các token/credential đã dùng trong khoảng thời gian nghi ngờ.
6. Xác minh request hợp lệ vẫn hoạt động, rồi bổ sung kiểm tra tự động để tránh tái diễn.

## 11. Triển khai theo trình tự và xác minh từng hàng rào

Trình tự gợi ý cho một ứng dụng public Java trên ECS/ACK:

**Bước 1 – Xác định tài sản.** Liệt kê domain, IP public, source code, backend ports, RDS/OSS, danh tính workload, loại traffic của khách hàng/đối tác và RTO/SLO.

**Bước 2 – Vẽ tuyến truy cập.** Chọn duy nhất mô hình chính: WAF 3.0 cloud-native trên ALB **hoặc** WAF CNAME. Xác định điểm TLS termination, health check và cách xác định real client IP.

**Bước 3 – Cố định mạng.** Đặt app và DB tại private network, thiết kế SG theo ma trận allow-list, hạn chế egress và kiểm tra điều kiện private endpoint. Với ACK, bổ sung NetworkPolicy nếu được hỗ trợ.

**Bước 4 – Bật TLS và định danh.** Cấu hình ALB HTTPS listener/certificate/TLS security policy, OAuth2/OIDC hoặc cơ chế xác thực thích hợp, phân quyền ở API và quyền đối tượng.

**Bước 5 – Kích hoạt WAF và Anti-DDoS.** Onboard ALB hoặc DNS CNAME; thử các rule an toàn trên staging, hiệu chỉnh theo logs; xem xét mức Anti-DDoS theo rủi ro lưu lượng.

**Bước 6 – Thiết lập quyền cloud.** Tách RAM admin/operator/workload, dùng role và Secrets Manager/KMS, đóng public DB, bật IMDS hardening khi workload đã sẵn sàng.

**Bước 7 – Thu telemetry.** Bật access logs, security/audit logs, application metrics và alert; định nghĩa người nhận cảnh báo và thời gian giữ dữ liệu.

**Bước 8 – Kiểm thử có kiểm soát.** Thử request hợp lệ, không có token, sai quyền đối tượng, gọi origin ngoài tuyến, DB trực tiếp, redirect HTTPS, lỗi health check và egress ngoài danh sách.

**Bước 9 – Rollout và rollback.** Cấu hình IaC có review, thay đổi theo từng bước và theo dõi lỗi; với WAF, dự phòng cách tắt rule gây false positive **có kiểm soát** nhưng duy trì bảo vệ còn lại.

### 11.1. Bộ kiểm thử không xâm nhập để chứng minh kiến trúc

Dùng môi trường staging thuộc quyền quản lý, domain giả định `api.shop.example`:

```bash
# 1) HTTPS hợp lệ đến edge (thay domain và endpoint thực tế).
curl -I https://api.shop.example/public/info

# 2) API được bảo vệ phải từ chối không có credential phù hợp.
curl -i https://api.shop.example/orders

# 3) Kiểm tra endpoint ảo để xem cơ chế trả lỗi.
curl -i https://api.shop.example/route-does-not-exist

# 4) Kiểm tra redirect HTTP -> HTTPS nếu kiến trúc có listener HTTP.
curl -I http://api.shop.example/public/info
```

Không dùng script tấn công, tải lớn hoặc dò lỗ hổng trên production để chứng minh hiệu quả WAF. Trên môi trường staging, dùng bộ request kiểm thử theo hướng dẫn chính thức của WAF hoặc testcase ứng dụng đã thống nhất. Chứng minh bằng log/report tương ứng.

Các kết quả mong đợi cần điều chỉnh theo API:

| Kiểm tra | Kỳ vọng | Nếu không đạt, xem xét |
| --- | --- | --- |
| HTTPS hợp lệ | Thành công và certificate đúng domain | DNS, listener, certificate, health check |
| Route cần auth không có token | 401 hoặc hành vi từ chối phù hợp | Spring Security / auth gateway |
| Token hợp lệ nhưng không sở hữu đơn hàng | 403/404 theo chính sách tiết lộ thông tin | Object-level authorization |
| Gọi thẳng private ECS/RDS từ Internet | Không thiết lập được kết nối | EIP, SG, public endpoint, route |
| Đường vào được WAF bảo vệ | Traffic hợp lệ có thể quan sát, testcase rule bị chặn theo cấu hình | WAF onboarding, mode, rule, log |
| API ra ngoài đến host không cho phép | Bị app/policy egress từ chối | SSRF validation, Cloud Firewall/route |
| WAF rule mới bật sai | Có thể rollback rule, ứng dụng phục hồi | Thay đổi có audit, staged rollout |

**Chú ý:** mã 401/403/404 có thể thay đổi theo chính sách ứng dụng. Mã 403 không tự chứng minh WAF đã hoạt động; phải đối chiếu lớp phát sinh phản hồi bằng log/correlation. Với WAF 3.0 tích hợp ALB, Alibaba Cloud dùng status block riêng ở một số testcase chính thức; không cố gắng suy ra trạng thái WAF chỉ từ một request tùy ý.

## 12. Các lỗi thiết kế thường gặp

### 12.1. “Đã bật WAF nên không cần bảo mật ứng dụng”

Sai vì WAF thiếu ngữ cảnh phân quyền nghiệp vụ và không bảo đảm phát hiện mọi payload. Cần AuthN/AuthZ, validation, prepared query, secret protection và cập nhật lỗ hổng trong code.

### 12.2. “DNS trỏ qua WAF nghĩa là không ai tới được origin”

Sai trong chế độ **CNAME** nếu origin còn công khai trực tiếp. Cần allowlist WAF back-to-origin CIDR và theo dõi thay đổi dải IP. Với **cloud-native ALB**, rủi ro tương đương thường nằm ở các origin/port/service bổ sung không qua ALB được bảo vệ.

### 12.3. “Bật TLS ở ALB là mã hóa end-to-end”

Chỉ chắc chắn TLS ở client → ALB. ALB → backend phụ thuộc server group/protocol và cách kiểm tra certificate. Thiết kế bảo vệ trong VPC bằng SG là cần thiết nhưng không phải bằng chứng mã hóa trên đoạn sau ALB.

### 12.4. “Mọi X-Forwarded-For đều là IP thật”

Client có thể tự gửi header giả. Cần tin đúng proxy trong tuyến thực tế; cấu hình nhất quán giữa CDN/ESA (nếu có), WAF, ALB và app. Không dùng IP header chưa kiểm chứng làm yếu tố duy nhất để cấp quyền hoặc bỏ qua xác thực.

### 12.5. “Private subnet bảo đảm không có dữ liệu đi ra ngoài”

Nếu có NAT, proxy, route ra Internet, workload vẫn có egress. Cần kiểm soát destination, DNS, protocol và audit. Cloud Firewall/NAT Firewall chỉ áp chính sách trên traffic thực sự đi qua ranh giới được quản lý.

### 12.6. “Health check pass thì mạng đã an toàn”

Health check chỉ chứng minh target đáp ứng từ nguồn kiểm tra; không chứng minh SG từ chối đường khác, DB private, hoặc AuthZ đúng. Cũng không nên block health check trong lúc đóng chặt SG khiến ALB bỏ toàn bộ backend.

## 13. Bài thực hành: thiết kế và bảo vệ đường vào hệ thống đơn hàng

**Yêu cầu:** thiết kế đường truy cập cho API đơn hàng Java Spring Boot chạy trên Alibaba Cloud với 2 zone, công khai một domain HTTPS và dùng RDS MySQL private. Endpoint ví dụ:

- `GET /public/info`: công khai thông tin không nhạy cảm.
- `POST /orders`: cần scope `orders.write`.
- `GET /orders/{id}`: cần scope `orders.read` và kiểm tra ownership.
- `POST /webhooks/payment`: chỉ nhận request có chữ ký hợp lệ từ đối tác; xác thực payload và chống replay.
- `/actuator/health`: phục vụ health check theo mạng được kiểm soát; không xuất thêm actuator endpoints công khai.

### 13.1. Đầu ra cần nộp

1. **Sơ đồ đường đi:** trình bày chính xác WAF cloud-native ALB hoặc CNAME; chỉ ra nơi TLS kết thúc, đường backend, RDS và egress.
2. **Bảng trust boundaries:** ít nhất 5 ranh giới, xác định nguồn/đích, điều kiện cho phép và cách quan sát.
3. **Ma trận network rules:** cổng nguồn–đích, traffic hợp lệ và traffic bị từ chối.
4. **Kiểm soát ứng dụng:** phương pháp xác thực, scope, kiểm tra ownership và xác minh webhook.
5. **Kịch bản kiểm thử:** ít nhất một request hợp lệ, thiếu token, sai quyền đối tượng, thử truy cập DB trực tiếp từ Internet, thử origin bypass đúng phương thức.
6. **Runbook:** cách nhận ra false positive WAF và một đường vào không được bảo vệ.
7. **Đánh giá chi phí:** liệt kê chi phí ALB, WAF, Anti-DDoS nâng cao (nếu cần), Cloud Firewall, log/telemetry và tác động vận hành.

### 13.2. Ví dụ bảng chính sách đề xuất

| Endpoint / resource | Nguồn hợp lệ | Bắt buộc | Từ chối |
| --- | --- | --- | --- |
| `GET /public/info` | Public qua WAF + ALB | HTTPS, WAF policy, rate limit | Bypass origin |
| `POST /orders` | End user hợp lệ | HTTPS, JWT/OIDC, scope, validation | Anonymous hoặc scope sai |
| `GET /orders/{id}` | Chủ đơn / staff được cấp quyền | Scope + ownership/tenant check | Token hợp lệ nhưng không có quyền đối tượng |
| `POST /webhooks/payment` | Payment provider | HTTPS, verify chữ ký + timestamp/nonce + idempotency | Request chữ ký sai, replay |
| Spring Boot actuator chi tiết | Operator trong kênh riêng | RBAC và network control | Internet public |
| RDS MySQL | Workload API được cho phép | Private endpoint, DB permission, TLS nếu yêu cầu | Direct Internet |
| OSS invoice bucket | Order service role giới hạn | RAM policy/object access policy | Public list/write |

### 13.3. Tiêu chí đánh giá

Bài làm đạt khi trả lời được **ba tình huống độc lập**: (1) DDoS/HTTP flood ở edge không làm lộ DB; (2) WAF bị bypass qua một đường không mong muốn vẫn gặp chặn mạng và bảo vệ ứng dụng; (3) token hợp lệ của người dùng A không truy cập được đơn của người dùng B. Kiểm thử phải có bằng chứng như cấu hình policy, access log hoặc một phép đo kết quả staging; ảnh chụp “WAF đã bật” là chưa đủ.

### 13.4. Câu hỏi tự kiểm tra

1. Tại sao WAF 3.0 cloud-native tích hợp ALB không nên được vẽ như một reverse proxy độc lập trên tuyến chuyển tiếp?
2. Với WAF CNAME, chỉ đổi DNS mà không hạn chế origin IP có thể bị vượt qua như thế nào?
3. Vì sao `X-Forwarded-For` không thể dùng để tự động tin cậy mọi IP được khai báo?
4. IAM/RAM policy và database access policy giải quyết hai loại quyền khác nhau ra sao?
5. Một request có JWT đúng chữ ký nhưng đọc nhầm đơn hàng của người khác vi phạm lớp bảo vệ nào?
6. Lớp nào có thể giảm tác động nếu một ECS đã bị chiếm và cố gọi API cloud ra ngoài?
7. Tại sao phải xác minh ALB health check sau khi siết security group?
8. Làm sao chứng minh WAF chặn request do rule cụ thể mà không nhầm với 403 do ứng dụng trả về?
9. Đâu là dấu hiệu một lớp phòng thủ tồn tại trên sơ đồ nhưng không nằm trên tuyến traffic thật?
10. Nếu chuẩn bị nâng quy mô, cần cân bằng những gì giữa sampling/log retention, chi phí, khả năng điều tra và tuân thủ dữ liệu?

## 14. Hướng dẫn vận hành và bảo trì chính sách

Kiến trúc an toàn cần được duy trì theo thời gian:

- **Quản lý bằng IaC:** kiểm soát thay đổi SG, listeners, WAF policy, firewall, IAM/RAM và DNS bằng review; tách môi trường staging/production.
- **Kiểm tra sai lệch cấu hình:** dùng Cloud Config phù hợp, có rule kiểm tra WAF ALB và public exposure; đánh giá trước khi auto-remediate vì có thể ảnh hưởng availability.
- **Định kỳ thử bypass và khôi phục:** theo phạm vi được cấp phép và ở staging, xác nhận không có public endpoint mới, health check ổn và chính sách egress còn đúng.
- **Kiểm soát chi phí:** nhiều lớp có thể cùng tính phí theo instance, băng thông, request, rule và log volume; xem bảng giá theo region/edition và theo dõi ngân sách.
- **Vận hành sự cố:** có owner, lịch bảo trì, runbook, log correlation, cơ chế tạm giảm tác động và hậu kiểm.
- **Không kỳ vọng một rule duy nhất giải quyết mọi thứ:** WAF false positives cần được chỉnh; AuthZ cần test theo vai trò và đối tượng; firewall cần được kiểm chứng theo chiều vào và ra.

Với WAF-enabled ALB, việc nâng edition có thể phát sinh phí ALB bổ sung; còn WAF tính phí theo mô hình sản phẩm đang dùng. Kiểm tra phí trước khi enable rộng rãi, nhất là môi trường lab có nhiều instance.

## 15. Tài liệu chính thức Alibaba Cloud

Các tài liệu sau dùng để tra điều kiện theo region, edition và phiên bản sản phẩm trước khi triển khai:

1. [WAF 3.0 – Enable WAF protection for an ALB instance](https://www.alibabacloud.com/help/en/waf/web-application-firewall-3-0/access-overview): cơ chế SDK/cloud-native, điều kiện hỗ trợ và lưu ý chi phí.
2. [WAF 3.0 – Connection methods](https://www.alibabacloud.com/help/en/waf/web-application-firewall-3-0/access-management): so sánh cloud-native với CNAME.
3. [WAF 3.0 – Add a domain name in CNAME record mode](https://www.alibabacloud.com/help/en/waf/web-application-firewall-3-0/add-a-domain-name-to-waf-in-cname-record-mode): DNS, back-to-origin CIDRs và chống bypass.
4. [ALB – Enable WAF protection](https://www.alibabacloud.com/help/en/slb/application-load-balancer/enable-waf-protection-for-alb): WAF-enabled edition, điều kiện ALB và headers.
5. [ALB – TLS security policies](https://www.alibabacloud.com/help/en/slb/application-load-balancer/tls-security-policies): lựa chọn TLS versions/cipher suites.
6. [ALB – Manage certificates](https://www.alibabacloud.com/help/en/slb/application-load-balancer/manage-certificates): chứng chỉ HTTPS và mTLS theo edition.
7. [Cloud Firewall – What is Cloud Firewall](https://www.alibabacloud.com/help/en/cloud-firewall/cloudfirewall/product-overview/what-is-cloud-firewall): ranh giới Internet/VPC/NAT và sự khác nhau giữa WAF, CFW, Anti-DDoS.
8. [Cloud Firewall – NAT Firewall](https://www.alibabacloud.com/help/en/cloud-firewall/cloudfirewall/nat-firewalls): kiểm soát egress qua NAT Gateway.
9. [ECS – Security best practices](https://www.alibabacloud.com/help/en/ecs/user-guide/best-security-practices): phân đoạn VPC, security group và lựa chọn lớp bảo vệ.
10. [ECS – Hardened-only instance metadata access](https://www.alibabacloud.com/help/en/ecs/user-guide/access-instance-metadata-using-hardened-only-mode): chống SSRF và thông tin cấu hình IMDSv2.
11. [ACK – Secure access to ECS instance metadata](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/security-and-compliance/secure-access-to-ecs-instance-metadata): điều kiện hardened mode trên node ACK.
12. [Cloud Config – ALB WAF rule](https://www.alibabacloud.com/help/en/cloud-config/latest/enable-web-application-firewall-protection-for-alb-instances): kiểm soát drift cho ALB chưa bật WAF.

**Thông điệp thực hành:** một tuyến ứng dụng an toàn cần **đúng đường đi** (không bypass), **đúng quyền** (tại mạng, workload và nghiệp vụ), **khả năng phát hiện** (logs và cảnh báo) và **khả năng khôi phục**. Từng hàng rào phải được xác minh bằng hành vi thực tế thay vì chỉ nhìn trạng thái bật/tắt trên console.

